import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Phase, Step, View } from '../types'
import { PHASES, checksAlone, makeView, parseBacklog, parseState, shipTarget, stepFor, updateLine } from './sdlc'
import type { IconState } from './desktop'
import { MINI_H, miniSvg, phaseState } from './desktop'

const SHAPE = 'v2' // v2: View has `repo`
const view = atom({ plugin: 'sdlc-stepper', key: 'view' } as const, null, { shape: SHAPE })
const step = atom({ plugin: 'sdlc-stepper', key: 'step' } as const, null, { shape: SHAPE })
// A feature still being defined has no state file yet (sdlc writes it at the end of Define), so the bar would show
// nothing until Define is done. Its only sign is the agent's `Define · …` lines: they make this draft, which the
// feature's own state file replaces as soon as it exists.
const draft = atom({ plugin: 'sdlc-stepper', key: 'draft' } as const, null, { shape: SHAPE })

async function text($: EngineInterface, path: string): Promise<string | null> {
  try {
    const t = await $.fs.read(path)
    return typeof t === 'string' ? t : null
  } catch {
    return null
  }
}

async function entries($: EngineInterface, path: string) {
  try {
    return await $.fs.list(path)
  } catch {
    return []
  }
}

// Folders never holding a repo of the user's: skipped when the session starts above its repos
const SKIP = new Set(['node_modules', 'dist', 'build', 'target', 'vendor', 'coverage'])
const MAX_REPOS = 50

/** The sdlc repos this session works in: its own folder ('') when it is one, else the folders up to two levels
 *  below it with `.sdlc/config.json` (a workbench of several repos and worktrees, as product-rebuild starts in). */
async function findRepos($: EngineInterface): Promise<string[]> {
  if (await $.fs.exists('.sdlc/config.json')) return ['']
  const found: string[] = []
  for (const a of await entries($, '.')) {
    if (a.kind !== 'dir' || a.name.startsWith('.') || SKIP.has(a.name)) continue
    if (await $.fs.exists(`${a.name}/.sdlc/config.json`)) {
      found.push(a.name)
      continue
    }
    for (const b of await entries($, a.name)) {
      if (b.kind !== 'dir' || b.name.startsWith('.') || SKIP.has(b.name)) continue
      if (await $.fs.exists(`${a.name}/${b.name}/.sdlc/config.json`)) found.push(`${a.name}/${b.name}`)
      if (found.length >= MAX_REPOS) return found
    }
  }
  return found
}

// The scaffold's own folders under .sdlc/, never a feature's (hooks/role_guard.py RESERVED, plus the working folder)
const RESERVED = ['state', '.work', 'ci', 'lint', 'capabilities']

/** A feature being defined, before its state file exists (a fresh object each time: a stored view is never shared). */
const draftView = (): View => ({ repo: '', feature: '', phase: 'Define', parts: [], current: null })

/** Where the session is now, after the stepper, the same words on every surface: the phase, then the part (its title
 *  when it has one) and the step when there are any, so it is never bare. */
function statusText(v: View, stepName: string | null | undefined): string {
  const part = v.current ? `${v.current.id}${v.current.title ? ` ${v.current.title}` : ''}` : null
  return [v.phase, part, stepName].filter(Boolean).join(' · ')
}

/** The active feature across those repos, the most recently touched when there are several; null with none. A
 *  feature done at Ship counts only when it is `shown`, the one the bar already showed (usually because this session
 *  is shipping it; in a workbench, another session's ship of the shown feature looks the same). */
async function load($: EngineInterface, repos: string[], shown: View | null): Promise<View | null> {
  const candidates: { repo: string; name: string; state: string; backlog: string; mtime: number }[] = []
  for (const repo of repos) {
    const at = repo ? `${repo}/` : ''
    for (const e of await entries($, `${at}.sdlc/state`)) {
      if (e.kind === 'file' && e.name.endsWith('.md')) {
        const name = e.name.slice(0, -3)
        candidates.push({ repo, name, state: `${at}.sdlc/state/${e.name}`, backlog: `${at}.sdlc/state/${name}/backlog.md`, mtime: e.mtimeMs })
      }
    }
    for (const e of await entries($, `${at}.sdlc`)) {
      if (e.kind === 'dir' && !RESERVED.includes(e.name)) {
        candidates.push({ repo, name: e.name, state: `${at}.sdlc/${e.name}/state.md`, backlog: `${at}.sdlc/${e.name}/backlog.md`, mtime: e.mtimeMs })
      }
    }
  }
  // Newest first, so the first one that applies is the one shown, and the rest are never read
  candidates.sort((x, y) => y.mtime - x.mtime)
  for (const c of candidates) {
    if (passed.get(c.state) === c.mtime) continue
    const s = await text($, c.state)
    const parsed = s ? parseState(c.name, s) : null
    // A shipped feature stays only while it is the one shown and this session shipped it: in a workbench another
    // session's ship of it looks the same on disk, and must not keep it here or hide older active features
    if (!parsed || parsed.shipped && !(shown && shown.repo === c.repo && shown.feature === parsed.feature && shippedHere.has(parsed.feature))) {
      // remembered until it changes: a finished feature isn't read again on every tool call; a file that didn't
      // read or parse isn't, as it may be mid-write and a coarse timestamp can keep its mtime (code review CR-3)
      if (parsed && !shippedHere.has(parsed.feature)) passed.set(c.state, c.mtime)
      continue
    }
    const b = await text($, c.backlog)
    return makeView(c.repo, parsed.feature, parsed.phase, b ? parseBacklog(b) : [], parsed.shipped)
  }
  return null
}

// State files read and found not to apply (finished, unparsable), by path, with the mtime they had then
const passed = new Map<string, number>()

// Found at session start and on each prompt, reused by every tool call between (a reload finds them again)
let repos: string[] | null = null
// The features this session ran ship.py for: only those stay on the bar once their record says done
const shippedHere = new Set<string>()
// Whether a `Define · …` line was said in the turn that is running: a draft survives the turn's end only if so, so a
// start that turns out trivial (no state file, no Define line) leaves no Define band behind
let sawDefine = false

async function refresh($: EngineInterface, rescan = false): Promise<View | null> {
  let next: View | null = null
  try {
    if (rescan || repos === null) repos = await findRepos($)
    next = repos.length ? await load($, repos, await read($, view)) : null
  } catch {
    next = null
  }
  await update($, view, prev => (JSON.stringify(prev) === JSON.stringify(next) ? prev : next))
  if (next) await update($, draft, prev => (prev === null ? prev : null))  // the feature has its state file now
  return next
}

/** The shipped feature on the bar gives way: the bar reads the disk again without it and shows what is active there,
 *  else nothing (the caller then decides whether a feature is being defined). */
async function dropShipped($: EngineInterface): Promise<View | null> {
  await update($, view, () => null)
  return refresh($)
}

/** `/sdlc:start` was submitted: with no feature on disk yet, one is being defined, so the bar shows Define at
 *  once, without waiting for the agent's first line or for the state file. (A start the model makes itself, by loading
 *  sdlc's skill for a request, shows from its first `Define · …` line: a `skill.prompt` hook is sent past by a module
 *  that runs first, and the engine says so in the transcript.) */
async function beginDraft($: EngineInterface): Promise<void> {
  let v = await read($, view)
  if (v?.shipped) v = await dropShipped($)
  if (v) return  // a feature exists: this resumes it
  if (repos === null || repos.length === 0) return
  await update($, draft, draftView)
}

/** When a turn ends: a draft nobody spoke for in it (no `Define · …` line) was a start that went another way. */
async function endTurn($: EngineInterface): Promise<void> {
  if (!sawDefine && await read($, draft)) await update($, draft, () => null)
  sawDefine = false
}

/** Keep the agent's latest update (the line it begins with `<Phase> · `), from what the model just said, as the
 *  bar's words, so the bar says what the transcript says. A tool the bar knows replaces it, being newer. */
async function noteUpdate($: EngineInterface, answer: string): Promise<void> {
  const found = updateLine(answer)
  if (!found) return
  let v = await read($, view)
  // Only the next feature's Define moves the bar off a ship: a Build line while fixing CI is still part of Ship, and a
  // resumed feature shows from its own state file, which `/sdlc:start` or its next write makes the latest
  if (v?.shipped && found.phase === 'Define') v = await dropShipped($)
  if (!v) {
    // No feature on disk: a `Define · …` line in an sdlc repo is one being defined; a line for another phase is not
    if (found.phase === 'Define' && repos !== null && repos.length > 0) {
      sawDefine = true
      await update($, draft, draftView)
      await update($, step, () => ({ phase: 'Define', name: '', line: found.line }))
    } else {
      await update($, draft, prev => (prev === null ? prev : null))
    }
    return
  }
  if (found.phase !== v.phase) return  // a line for another phase isn't this feature's words
  await update($, step, prev => ({ phase: found.phase, name: prev && prev.phase === found.phase ? prev.name : '', line: found.line }))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const out = await next(e)
    await refresh($, true)
    return out
  })

  // `/clear` ends the conversation but not the process, and no session.start follows: a shipped feature
  // belongs to the conversation that shipped it, so it isn't carried into the next one
  on('session.end', async ($, e, next) => {
    try {
      if ((await read($, view))?.shipped) await update($, view, () => null)
    } catch {
      // a stale band is better than a slow exit
    }
    return next(e)
  })

  // The band only reads: a failure here must never hold a prompt or a tool call
  on('prompt.submit', async ($, e, next) => {
    // A feature whose PR merged was shown done through the turn that merged it; the next prompt moves on from it
    if ((await read($, view))?.shipped && (await read($, step))?.name === 'done') {
      await update($, view, () => null)
      await update($, step, () => null)
    }
    await refresh($, true)
    // Starting sdlc shows the stepper at once: Define, from the moment the command is submitted
    if (e.command?.name === 'sdlc:start' || /^\s*\/sdlc:start\b/.test(e.text)) await beginDraft($)
    return next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', async ($, e, next) => {
    const out = await next(e)
    try {
      const shipped = out.deny === undefined && e.tool === 'Bash' ? shipTarget(String((e as { command?: unknown }).command ?? '')) : null
      if (shipped) shippedHere.add(shipped)
      const v = await refresh($)
      if (v && out.deny === undefined) {
        let name = stepFor(v.phase, e.tool, e as unknown as Record<string, unknown>)
        // a merge that failed (a red check, a conflict) leaves the feature at Ship; checks that pass at Ship, run alone
        // so their exit is theirs, leave only the merge the user decides (Ship stays current, without the pulse); a
        // failed run of any other step is still that step
        if (name === 'done' && out.isError) name = 'merge failed'
        else if (name === 'CI' && v.phase === 'Ship' && !out.isError && checksAlone(String((e as { command?: unknown }).command ?? ''))) name = 'CI passed'
        if (name) await update($, step, () => ({ phase: v.phase, name: name as string }) satisfies Step)
      }
    } catch {
      // a stale band is better than a failed tool call
    }
    return out
  }).catch(($, e, next) => next(e))

  // The model's response, step by step: the bar follows the update line in it. It only reads; the stream passes on whole.
  on('turn.step', async function* ($, e, next) {
    const result = yield* next(e)
    try {
      await noteUpdate($, result.answer)
    } catch {
      // a stale bar is better than a failed step
    }
    return result
  })

  on('turn.complete', async ($, e, next) => {
    await refresh($)
    try {
      await endTurn($)
    } catch {
      // a stale band is better than a failed turn
    }
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const v = (await read($, view)) ?? (await read($, draft))
    if (e.props.hasSurvey || !v) return next(e)
    const s = await read($, step)
    const stepName = s && s.phase === v.phase ? s.name : null
    // Shipped and merged: every stage done, nothing current. Checks passed: Ship current, waiting for the merge (no pulse)
    const finished = Boolean(v.shipped) && stepName === 'done'
    const waiting = Boolean(v.shipped) && stepName === 'CI passed'
    const said = s && s.phase === v.phase ? s.line : undefined  // the agent's own latest update, when it has made one

    if (e.surface === 'desktop') {
      // One row drawn straight onto the app's own band: the title SDLC, a mini stepper (the four stages as small
      // icons joined by short lines, one drawing), a dot, where the session is now (phase, part, step), and
      // the feature at the right. Only the current stage's icon pulses.
      const { Box, Text, Svg } = $.ui.resolve(e)
      const mini = miniSvg(v.phase, finished, waiting)
      // After the stepper: the phase, then the part and the step when there are any, so it is never bare
      const here = said ?? statusText(v, stepName)
      return (
        <Box flexDirection="row" alignItems="center" gap={2} paddingX={1}>
          {/* The words take the room left and are cut with an ellipsis when too long; the feature keeps its own */}
          <Box flexDirection="row" alignItems="center" gap="xs" width={0} flexGrow={1}>
            <Text size="caption" weight="semibold">SDLC</Text>
            <Svg source={mini.source} alt={mini.alt} width={mini.width} height={MINI_H} />
            <Text size="caption" dimColor>·</Text>
            <Box width={0} flexGrow={1}>
              <Text size="caption" wrap="truncate-end">{here}</Text>
            </Box>
          </Box>
          {v.feature && (
            <Box flexShrink={0}>
              <Text key="feature" size="caption" dimColor wrap="truncate-start">
                {`${v.repo ? `${v.repo} · ` : ''}${v.feature}`}
              </Text>
            </Box>
          )}
        </Box>
      )
    }

    // The terminal band is one row in a rounded outline (3 rows with it; the engine gives the band only the rows left
    // above the prompt and hides a band that doesn't fit, so with fewer than 3 it is the row alone): the title SDLC, a
    // mini stepper (the four stages as marks joined by short lines, green once passed), then where the session is now (phase, part, step), with
    // the feature at the right. Done and current are both green, told apart by the mark (✓ and ●). Nothing pulses.
    const { Box, Text } = $.ui.resolve(e)
    const at = finished ? PHASES.length : PHASES.indexOf(v.phase)
    const width = e.props.bodyColumns ?? 80
    const narrow = width < 60
    const framed = (e.props.maxRows ?? 3) >= 3
    const mark = (state: IconState) => (state === 'done' ? '✓' : state === 'current' ? '●' : '○')
    const tone = (state: IconState) => (state === 'done' || state === 'current' ? 'success' : 'inactive')

    const mini = PHASES.flatMap((p: Phase, i) => {
      const state = phaseState(i, at)
      const out = [<Text key={p} color={tone(state)}>{mark(state)}</Text>]
      if (i < PHASES.length - 1) out.push(<Text key={`${p}-line`} color={i < at ? 'success' : 'inactive'} dimColor={i >= at}>{'─'}</Text>)
      return out
    })

    // After the stepper: the phase, then the part and the step when there are any, so it is never bare
    const here = said ?? statusText(v, stepName)

    return (
      <Box flexDirection="column" borderStyle={framed ? 'round' : undefined} borderColor="inactive" paddingX={framed ? 1 : 0}>
        <Box flexDirection="row">
          {/* The words take the room left and are cut with an ellipsis when too long; the feature keeps its own */}
          <Box flexDirection="row" width={0} flexGrow={1}>
            <Text bold>{'SDLC '}</Text>
            {mini}
            <Text dimColor>{' · '}</Text>
            <Box width={0} flexGrow={1}>
              <Text wrap="truncate-end">{here}</Text>
            </Box>
          </Box>
          {!narrow && v.feature && (
            <Box paddingLeft={2} flexShrink={0}>
              <Text dimColor wrap="truncate-start">{`${v.repo ? `${v.repo} · ` : ''}${v.feature}`}</Text>
            </Box>
          )}
        </Box>
      </Box>
    )
  })
}
