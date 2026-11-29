import type { On } from 'claude-code'
import { expect, test } from 'claude-code/testing'
import { shipTarget } from '../hooks/sdlc'

const STATE = `# 2026-11-03-m-github-look
Status: active
Process: 3
Track: M
Current: Stage 2 – Build
`
const BACKLOG = `# Backlog

| ID | Slice | FRs | ACs | Deps | Size | Status |
|---|---|---|---|---|---|---|
| B1 | Header bar | — | 1 | — | S | done |
| B2 | Title row | — | 2 | B1 | S | in progress |
| B3 | Issue list | — | 3 | B2 | S | todo |
`

// The marks of the stages and parts on the terminal band, in order: ✓ done, ● current, ○ not started
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const marks = async (ui: any): Promise<string[]> => (await ui.findAll({ type: 'Text', text: /^[✓●○]$/ })).map((t: { text: string }) => t.text)

const BAND = {
  plugin: 'sdlc-stepper',
  component: 'AbovePrompt',
  props: {
    hasSurvey: false,
    isWorking: true,
    maxRows: 10,
    bodyColumns: 100,
    scroll: { offset: 0, bodyRows: 10 },
    view: {},
  },
} as const

function repo(on: On, files: Record<string, string>, mtimes: Record<string, number> = {}, failing?: RegExp) {
  const dirs: Record<string, { name: string; kind: 'file' | 'dir' }[]> = {}
  for (const path of Object.keys(files)) {
    const parts = path.split('/')
    for (let i = 1; i < parts.length; i++) {
      const dir = parts.slice(0, i).join('/')
      const entry = { name: parts[i] as string, kind: (i === parts.length - 1 ? 'file' : 'dir') as 'file' | 'dir' }
      const list = (dirs[dir] ??= [])
      if (!list.some(x => x.name === entry.name)) list.push(entry)
    }
  }
  // The kit resolves a relative path against the plugin's folder: the fake repo is matched by its tail
  // and its folder itself (the session's) is the root, learnt from the mod's first call
  let root = ''
  dirs['.'] = []
  for (const top of new Set(Object.keys(files).map(f => f.split('/')[0] as string))) {
    dirs['.'].push({ name: top, kind: top in files ? 'file' : 'dir' })
  }
  // on Windows the kit's paths use backslashes: matched in one spelling
  const slashes = (path: string) => path.replace(/\\/g, '/')
  const rel = (raw: string) => {
    const path = slashes(raw)
    return path === root || path === '.' ? '.'
      : ([...Object.keys(files), ...Object.keys(dirs)].find(k => path === k || path.endsWith(`/${k}`)) ?? path)
  }
  on('fs.exists', (_, e) => {
    const path = slashes(e.path)
    if (!root && path.endsWith('/.sdlc/config.json')) root = path.slice(0, -'/.sdlc/config.json'.length)
    return { value: rel(e.path) in files || rel(e.path) in dirs }
  })
  on('fs.read', (_, e) => {
    const text = files[rel(e.path)]
    if (text === undefined) throw new Error(`ENOENT ${e.path}`)
    return { value: text }
  })
  on('fs.list', (_, e) => {
    const list = dirs[rel(e.path)]
    if (!list) throw new Error(`ENOENT ${e.path}`)
    // a write changes a file's mtime on a real disk: unless a test sets one, it follows the file's contents
    const stamp = (key: string) => mtimes[key] ?? (key in files ? 1 + [...(files[key] as string)].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 1_000_000, 7) / 1e6 : 1)
    return { value: list.map(x => ({ ...x, size: 0, mtimeMs: stamp(`${rel(e.path)}/${x.name}`), isLink: false })) }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  // the engine beneath: a command matching `failing` exits non-zero (a red check, a conflict)
  on('tool.call', (_, e) =>
    failing && e.tool === 'Bash' && failing.test(String((e as { command?: unknown }).command))
      ? { isError: true, result: 'Exit code 1', text: 'Exit code 1' }
      : { result: {} })
}

// What the engine draws when the plugin draws nothing: a band that stays empty leaves this text alone
function withEngineFallback(on: On) {
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>engine</Text>
  })
}

test('the band names the phase, the part and the step, on every surface that has it', async ($, on) => {
  repo(on, {
    '.sdlc/config.json': '{}',
    '.sdlc/state/2026-11-03-m-github-look.md': STATE,
    '.sdlc/state/2026-11-03-m-github-look/backlog.md': BACKLOG,
  })
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/verify.py" red AC-002' })

  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  // The terminal draws one row in an outline: the title, a mini stepper (a mark per stage, joined by short lines),
  // then where the session is now
  expect(await marks(ui)).toEqual(['✓', '●', '○', '○'])  // Define, Build, Review, Ship
  expect(await ui.findAll({ type: 'Text', text: /^─$/ })).toHaveLength(3)
  expect((await ui.find({ type: 'Text', text: /^SDLC/ }))?.props.bold).toBe(true)  // the title, before the stepper
  expect((await ui.find({ type: 'Text', text: /B2/ }))?.text).toBe('Build · B2 Title row · failing tests')
  expect(await ui.find({ type: 'Text', text: /parts|■|□/ })).toBeUndefined()
  expect((await ui.find({ type: 'Text', text: /B2/ }))?.props.wrap).toBe('truncate-end')  // cut with an ellipsis when too long
  // All of it sits in a rounded outline, and the current stage is green like the done ones (no orange accent)
  expect((await ui.findAll({ type: 'Box' })).some(b => b.props.borderStyle === 'round')).toBe(true)
  expect((await ui.find({ type: 'Text', text: '●' }))?.props.color).toBe('success')
  await ui.unmount()

  // The desktop draws one row: the title, a mini stepper (the four stages as small icons joined by short lines, one
  // drawing), a dot, where the session is now, and the feature at the right
  const card = await $.ui.mount({ ...BAND, surface: 'desktop' })
  const drawings = await card.findAll({ type: 'Svg' })
  expect(drawings).toHaveLength(1)
  const mini = String(drawings[0]?.props.source)
  expect(drawings[0]?.props.alt).toBe('Define: done, Build: in progress, Review: not started, Ship: not started')
  expect(drawings[0]?.props.height).toBe(20)
  expect(mini.match(/<svg x=/g)).toHaveLength(4)  // an icon per stage
  expect(mini.match(/data-line='done'/g)).toHaveLength(1)   // Define to Build: the work is past Define
  expect(mini.match(/data-line='ahead'/g)).toHaveLength(2)  // Build to Review, Review to Ship
  expect(mini.match(/<rect data-line=[^>]*height='1'/g)).toHaveLength(3)  // 1px
  expect(mini).toContain('<path')                           // a done stage holds a check
  // Only the current icon pulses: its ring spreads out and fades
  expect(mini.match(/attributeName='r'/g)).toHaveLength(1)
  expect(mini.match(/<animate/g)).toHaveLength(2)
  expect(mini).not.toContain('fill-opacity=\'0\'>')  // no tint behind anything
  expect([...new Set(mini.match(/#[0-9a-f]{3,6}/gi) ?? [])].sort()).toEqual(['#2DA44E', '#7C828C', '#fff'])
  expect((await card.find({ type: 'Text', text: 'SDLC' }))?.props.weight).toBe('semibold')  // the title, before the stepper
  expect((await card.find({ type: 'Text', text: '·' }))?.text).toBe('·')  // the dot between the stepper and where it is
  expect((await card.find({ type: 'Text', text: /B2/ }))?.text).toBe('Build · B2 Title row · failing tests')
  // The words are cut with an ellipsis when too long, and the feature keeps its place at the right
  expect((await card.find({ type: 'Text', text: /B2/ }))?.props.wrap).toBe('truncate-end')
  expect((await card.find({ type: 'Text', text: /2026-11-03-m-github-look/ }))?.props.wrap).toBe('truncate-start')
  expect(await card.find({ type: 'Text', text: /parts/ })).toBeUndefined()
  expect(await card.find({ type: 'Text', text: /✓|●/ })).toBeUndefined()  // no terminal glyphs on desktop
  await card.unmount()
})

test("the bar shows the agent's latest update line, so it says what the transcript says", async ($, on) => {
  repo(on, {
    '.sdlc/config.json': '{}',
    '.sdlc/state/2026-11-03-m-github-look.md': STATE,
    '.sdlc/state/2026-11-03-m-github-look/backlog.md': BACKLOG,
  })
  // The engine beneath: the model's response to a step, with whatever it said
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  const step = async (answer: string) => {
    said = answer
    for await (const _ of $.turn.step({ turnId: 't1', index: 0, model: 'sonnet', messageCount: 1 })) void _
  }
  const words = async (surface: 'terminal' | 'desktop') => {
    const ui = await $.ui.mount({ ...BAND, surface })
    const text = (await ui.find({ type: 'Text', text: /^Build · / }))?.text
    await ui.unmount()
    return text
  }
  await $.session.start({ cwd: '/repo', surface: 'desktop', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/verify.py" red AC-002' })
  expect(await words('desktop')).toBe('Build · B2 Title row · failing tests')  // what the last tool said

  // The agent says something else: the bar says it too, on both surfaces, and a tool it doesn't know changes nothing
  await step('Looking at it.\n**Build · audit · checking where the theme sweep leaks**\nMore text.')
  expect(await words('desktop')).toBe('Build · audit · checking where the theme sweep leaks')
  expect(await words('terminal')).toBe('Build · audit · checking where the theme sweep leaks')
  await $.tool.call({ tool: 'mcp__browser__page_script', script: 'x' })
  expect(await words('desktop')).toBe('Build · audit · checking where the theme sweep leaks')

  // The last such line of a response wins; text with none leaves it; a line for another phase is not this feature's
  await step('Build · audit · first\nBuild · audit · second')
  expect(await words('desktop')).toBe('Build · audit · second')
  await step('Nothing to report.')
  expect(await words('desktop')).toBe('Build · audit · second')
  await step('Review · B2 · checking')
  expect(await words('desktop')).toBe('Build · audit · second')

  // A tool the bar knows is newer than a line: it names the step again
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/verify.py"' })
  expect(await words('desktop')).toBe('Build · B2 Title row · verify')
})

test('on the terminal the outline goes when the band is given fewer than 3 rows, so it still shows', async ($, on) => {
  repo(on, { '.sdlc/config.json': '{}', '.sdlc/state/f.md': STATE })
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  for (const [maxRows, framed] of [[10, true], [3, true], [2, false], [1, false]] as const) {
    const ui = await $.ui.mount({ ...BAND, props: { ...BAND.props, maxRows }, surface: 'terminal' })
    expect((await ui.findAll({ type: 'Box' })).some(b => b.props.borderStyle === 'round')).toBe(framed)
    expect(await marks(ui)).toEqual(['✓', '●', '○', '○'])  // the stepper is there either way
    await ui.unmount()
  }
})

test("a feature still being defined shows from the agent's own lines, then hands over to its state file", async ($, on) => {
  // sdlc writes a feature's state file at the end of Define, so until then there is nothing on disk to read
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Status: active', 'Status: done'),  // an earlier feature, finished
  }
  repo(on, files)
  withEngineFallback(on)
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  const step = async (answer: string) => {
    said = answer
    for await (const _ of $.turn.step({ turnId: 't1', index: 0, model: 'sonnet', messageCount: 1 })) void _
  }
  const look = async (surface: 'terminal' | 'desktop' = 'terminal') => {
    const ui = await $.ui.mount({ ...BAND, surface })
    const out = { marks: await marks(ui), svgs: (await ui.findAll({ type: 'Svg' })).length, words: (await ui.find({ type: 'Text', text: /^(Define|Build) · / }))?.text, feature: (await ui.find({ type: 'Text', text: /\d{4}-\d\d-\d\d|^f$/ }))?.text }
    await ui.unmount()
    return out
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  expect((await look()).marks).toEqual([])  // no feature, no lines: nothing

  // The agent starts defining one: the band shows Define from its line, with no feature name yet, on both surfaces
  await step('Define · reading · the brief')
  expect(await look()).toMatchObject({ marks: ['●', '○', '○', '○'], words: 'Define · reading · the brief', feature: undefined })
  expect((await look('desktop')).svgs).toBe(1)

  // A line for another phase, with no feature to belong to, is not a feature being defined
  await step('Build · x')
  expect((await look()).marks).toEqual([])
  await step('Define · sizing')
  expect((await look()).words).toBe('Define · sizing')

  // The state file appears (the end of Define): the band is the feature's now, named, and the draft is gone
  files['.sdlc/state/f.md'] = STATE
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(await look()).toMatchObject({ marks: ['✓', '●', '○', '○'], feature: 'f' })

  // The feature ships: no band, and no Define band left over from before
  files['.sdlc/state/f.md'] = STATE.replace('Status: active', 'Status: done')
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect((await look()).marks).toEqual([])
})

// ship.py advances to Stage 4 and sets `Status: done` in the same run, so a feature is never active at Ship
const SHIPPED = STATE.replace('Status: active', 'Status: done').replace('Stage 2 – Build', 'Stage 4 – Ship')

test('the feature this session ships stays on the bar at Ship, though Ship marks it done', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f && git commit -F msg.txt' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr create --fill' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['✓', '✓', '✓', '●'])
  expect((await ui.find({ type: 'Text', text: /^Ship/ }))?.text).toBe('Ship · PR')
  expect((await ui.find({ type: 'Text', text: 'f' }))?.text).toBe('f')
  await ui.unmount()
})

test("the agent's update lines during Ship keep the shipped feature on the bar, a Build line for a CI fix too", async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  const say = async (answer: string) => {
    said = answer
    for await (const _ of $.turn.step({ turnId: 't2', index: 0, model: 'sonnet', messageCount: 1 })) void _
  }
  const look = async () => {
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    const out = { marks: await marks(ui), words: (await ui.find({ type: 'Text', text: /^Ship/ }))?.text, feature: (await ui.find({ type: 'Text', text: /^f$/ }))?.text }
    await ui.unmount()
    return out
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr create --fill' })
  await say('Ship · PR · opened')
  expect(await look()).toEqual({ marks: ['✓', '✓', '✓', '●'], words: 'Ship · PR · opened', feature: 'f' })
  await say('Build · fixing the red CI run')
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect((await look()).marks).toEqual(['✓', '✓', '✓', '●'])
})

test('merging the PR marks the shipped feature done, and the next prompt clears it', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  withEngineFallback(on)
  const look = async () => {
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    const out = { marks: await marks(ui), words: (await ui.find({ type: 'Text', text: /^(Ship|engine)/ }))?.text }
    await ui.unmount()
    return out
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks 8 --watch' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr merge 8 --squash --delete-branch' })
  expect(await look()).toEqual({ marks: ['✓', '✓', '✓', '✓'], words: 'Ship · done' })
  // The agent's closing words after the merge keep it done
  said = 'Ship · merged PR #8'
  for await (const _ of $.turn.step({ turnId: 't2', index: 0, model: 'sonnet', messageCount: 1 })) void _
  expect(await look()).toEqual({ marks: ['✓', '✓', '✓', '✓'], words: 'Ship · merged PR #8' })
  await $.prompt.submit({ text: 'done?' })
  expect(await look()).toEqual({ marks: [], words: 'engine' })
})

test('a merge that failed leaves the feature at Ship', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files, {}, /gh pr merge/)
  withEngineFallback(on)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks 8 --watch' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr merge 8 --squash --delete-branch' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect({ marks: await marks(ui), words: (await ui.find({ type: 'Text', text: /^(Ship|engine)/ }))?.text })
    .toEqual({ marks: ['✓', '✓', '✓', '●'], words: 'Ship · merge failed' })
  await ui.unmount()
})

test('the desktop stepper shows every stage done once the PR is merged', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  await $.session.start({ cwd: '/repo', surface: 'desktop', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr merge --squash' })
  const ui = await $.ui.mount({ ...BAND, surface: 'desktop' })
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const svg = (await ui.find({ type: 'Svg' })) as any
  expect(svg?.props?.alt ?? svg?.alt).toBe('Define: done, Build: done, Review: done, Ship: done')
  await ui.unmount()
})

test('starting the next feature after a ship shows Define, not the shipped one', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  on('prompt.submit', (_, e) => ({ text: e.text }))
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks --watch' })
  await $.prompt.submit({ text: '/sdlc:start add CSV export' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['●', '○', '○', '○'])
  expect(await ui.find({ type: 'Text', text: /^f$/ })).toBeUndefined()
  await ui.unmount()
})

test("the next feature's first Define line replaces the shipped one", async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks --watch' })
  said = 'Define · reading · the brief'
  for await (const _ of $.turn.step({ turnId: 't2', index: 0, model: 'sonnet', messageCount: 1 })) void _
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['●', '○', '○', '○'])
  expect((await ui.find({ type: 'Text', text: /^Define/ }))?.text).toBe('Define · reading · the brief')
  expect(await ui.find({ type: 'Text', text: /^f$/ })).toBeUndefined()
  await ui.unmount()
})

test('resuming an older active feature after a ship shows that feature, not a Define band', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/a.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
    '.sdlc/state/b.md': STATE,  // still in Build, touched before a
  }
  repo(on, files, { '.sdlc/state/a.md': 5 })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/a.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" a' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks --watch' })
  await $.prompt.submit({ text: '/sdlc:start' })
  const look = async () => {
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    const out = { marks: await marks(ui), feature: (await ui.find({ type: 'Text', text: /^[ab]$/ }))?.text }
    await ui.unmount()
    return out
  }
  expect(await look()).toEqual({ marks: ['✓', '●', '○', '○'], feature: 'b' })
  said = 'Build · resuming'
  for await (const _ of $.turn.step({ turnId: 't2', index: 0, model: 'sonnet', messageCount: 1 })) void _
  expect(await look()).toEqual({ marks: ['✓', '●', '○', '○'], feature: 'b' })
})

test('after /clear the shipped feature is not carried into the new conversation', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files)
  on('session.end', (_, e) => ({ sessionId: e.sessionId }))
  withEngineFallback(on)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr create --fill' })
  await $.session.end({ reason: 'clear', sessionId: 's1', resume: { id: 's1' } } as never)
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text' }))?.text).toBe('engine')
  await ui.unmount()
})

test('starting sdlc shows the stepper at once, and a start that goes another way leaves nothing', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Status: active', 'Status: done'),  // an earlier feature, finished
  }
  repo(on, files)
  withEngineFallback(on)
  on('prompt.submit', (_, e) => ({ text: e.text }))
  on('turn.complete', () => ({ text: '' }))
  let said = ''
  on('turn.step', async function* (_, e) {
    return { turnId: e.turnId, index: e.index, answer: said, toolUses: [], stopReason: 'end_turn', usage: null }
  })
  const step = async (answer: string) => {
    said = answer
    for await (const _ of $.turn.step({ turnId: 't1', index: 0, model: 'sonnet', messageCount: 1 })) void _
  }
  const endTurn = () => $.turn.complete({ turnId: 't1', answer: 'done' })
  const look = async () => {
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    const out = { marks: await marks(ui), words: (await ui.find({ type: 'Text', text: /^Define( · .*)?$/ }))?.text }
    await ui.unmount()
    return out
  }
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })

  // An ordinary prompt starts nothing
  await $.prompt.submit({ text: 'what does this do?' })
  await endTurn()
  expect((await look()).marks).toEqual([])

  // /sdlc:start: the stepper is there at once, at Define, before the agent has said anything
  await $.prompt.submit({ text: '/sdlc:start add CSV export' })
  expect(await look()).toEqual({ marks: ['●', '○', '○', '○'], words: 'Define' })

  // A start that goes another way (trivial: no Define line, no state file) leaves nothing when its turn ends
  await endTurn()
  expect((await look()).marks).toEqual([])

  // Defining across turns: the agent's Define lines keep it, and the turn with none lets it go
  await $.prompt.submit({ text: '', command: { name: 'sdlc:start', args: 'fix the login' } })
  await step('Define · reading · the brief')
  await endTurn()
  expect((await look()).words).toBe('Define · reading · the brief')
  await $.prompt.submit({ text: 'ok' })
  await endTurn()
  expect((await look()).marks).toEqual([])

  // With a feature already active, a start only resumes it: its own band, named, and no draft behind it
  files['.sdlc/state/f.md'] = STATE
  await $.prompt.submit({ text: '/sdlc:start' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['✓', '●', '○', '○'])
  expect((await ui.find({ type: 'Text', text: 'f' }))?.text).toBe('f')
  await ui.unmount()
})

// The phase name on the Current: line wins; without it the number is read by the file's Process: marker
for (const [process, stage, phase] of [['3', 'Stage 3', 'Review'], ['3', 'Stage 4', 'Ship'], ['2', 'Stage 5', 'Review'], ['2', 'Stage 4', 'Build']] as const) {
  test(`a Process: ${process} state file at "${stage}" with no name shows ${phase}`, async ($, on) => {
    repo(on, {
      '.sdlc/config.json': '{}',
      '.sdlc/state/f.md': STATE.replace('Process: 3', `Process: ${process}`).replace('Stage 2 – Build', stage),
    })
    await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    const order = ['Define', 'Build', 'Review', 'Ship']
    expect(await marks(ui)).toEqual(order.map((_, i) => (i < order.indexOf(phase) ? '✓' : i === order.indexOf(phase) ? '●' : '○')))
    await ui.unmount()
  })
}

// A feature shipped before this session, one finished, and a state file with no Process: marker: nothing to show
for (const [what, state] of [
  ['a feature shipped before this session', SHIPPED],
  ['a finished feature', STATE.replace('Status: active', 'Status: done')],
  ['an unmarked state file', STATE.replace('Process: 3\n', '')],
] as const) {
  test(`the band stays empty for ${what}`, async ($, on) => {
    repo(on, { '.sdlc/config.json': '{}', '.sdlc/state/f.md': state })
    withEngineFallback(on)
    await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
    await $.tool.call({ tool: 'Bash', command: 'ls' })
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    expect((await ui.find({ type: 'Text' }))?.text).toBe('engine')
    await ui.unmount()
  })
}

test('a step seen in an earlier phase is not shown in the next one', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE,
  }
  repo(on, files)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'git commit -m "feat: B2"' })
  files['.sdlc/state/f.md'] = STATE.replace('Stage 2 – Build', 'Stage 3 – Review')
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['✓', '✓', '●', '○'])  // in Review now
  expect(await ui.find({ type: 'Text', text: /commit/ })).toBeUndefined()
  await ui.unmount()
})


test('a session started above the repos shows the one with the latest active feature', async ($, on) => {
  repo(on, {
    'api/.sdlc/config.json': '{}',
    'api/.sdlc/state/old.md': STATE.replace('Stage 2 – Build', 'Stage 1 – Define'),
    'worktrees/web/.sdlc/config.json': '{}',
    'worktrees/web/.sdlc/state/github-look.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
    'node_modules/x/.sdlc/config.json': '{}',
  }, { 'worktrees/web/.sdlc/state/github-look.md': 5 })
  await $.session.start({ cwd: '/workbench', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['✓', '✓', '●', '○'])
  expect((await ui.find({ type: 'Text', text: /github-look/ }))?.text).toBe('worktrees/web · github-look')
  await ui.unmount()
})

test('checks that pass alone at Ship stop the pulse and say so; red or piped checks leave Ship current', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/f.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
  }
  repo(on, files, {}, /gh pr checks 9/)
  await $.session.start({ cwd: '/repo', surface: 'desktop', isInteractive: true })
  files['.sdlc/state/f.md'] = SHIPPED
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/ship.py" f && git commit -F msg.txt' })
  const look = async (surface: 'terminal' | 'desktop') => {
    const ui = await $.ui.mount({ ...BAND, surface })
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const svg = (await ui.find({ type: 'Svg' })) as any
    const out = surface === 'desktop'
      ? { alt: svg?.props?.alt ?? svg?.alt, pulse: /animate/.test(svg?.props?.source ?? svg?.source ?? '') }
      : { marks: await marks(ui), words: (await ui.find({ type: 'Text', text: /^Ship/ }))?.text }
    await ui.unmount()
    return out
  }
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks 9 --watch' })  // red
  expect(await look('terminal')).toEqual({ marks: ['✓', '✓', '✓', '●'], words: 'Ship · CI' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks 8 --watch 2>&1 | tail -20' })  // piped: exit 0 says nothing
  expect(await look('terminal')).toEqual({ marks: ['✓', '✓', '✓', '●'], words: 'Ship · CI' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks 8 --watch || true' })
  expect(await look('terminal')).toEqual({ marks: ['✓', '✓', '✓', '●'], words: 'Ship · CI' })
  await $.tool.call({ tool: 'Bash', command: 'gh pr checks 8 --watch' })  // green, alone: only the merge is left
  expect(await look('terminal')).toEqual({ marks: ['✓', '✓', '✓', '●'], words: 'Ship · CI passed' })
  expect(await look('desktop')).toEqual({ alt: 'Define: done, Build: done, Review: done, Ship: waiting for merge', pulse: false })
})

test('a feature another session ships gives way to the older active one here', async ($, on) => {
  const files: Record<string, string> = {
    '.sdlc/config.json': '{}',
    '.sdlc/state/a.md': STATE.replace('Stage 2 – Build', 'Stage 3 – Review'),
    '.sdlc/state/b.md': STATE,  // still in Build, touched before a
  }
  repo(on, files, { '.sdlc/state/a.md': 5 })
  await $.session.start({ cwd: '/workbench', surface: 'terminal', isInteractive: true })
  files['.sdlc/state/a.md'] = SHIPPED  // shipped by a parallel session: this one never ran ship.py
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['✓', '●', '○', '○'])
  expect((await ui.find({ type: 'Text', text: /^[ab]$/ }))?.text).toBe('b')
  await ui.unmount()
})

test('shipTarget reads the feature a ship.py call names', async () => {
  expect(shipTarget('python3 "/p/scripts/ship.py" f && git commit -F m')).toBe('f')
  expect(shipTarget('python3 ship.py --root /w 2026-11-22-s-x --note "a b"')).toBe('2026-11-22-s-x')
  expect(shipTarget('python3 ship.py && x')).toBe(null)
  expect(shipTarget('ls')).toBe(null)
  expect(shipTarget('python3 ship.py f --status')).toBe(null)  // a status check ships nothing
})

test('reads only the newest state file that applies, and skips finished ones it already read', async ($, on) => {
  const files: Record<string, string> = { '.sdlc/config.json': '{}' }
  const mtimes: Record<string, number> = {}
  for (let i = 0; i < 30; i++) {
    files[`.sdlc/state/done-${i}.md`] = SHIPPED
    mtimes[`.sdlc/state/done-${i}.md`] = 100 + i
  }
  files['.sdlc/state/live.md'] = STATE
  mtimes['.sdlc/state/live.md'] = 500
  files['.sdlc/state/older-live.md'] = STATE
  mtimes['.sdlc/state/older-live.md'] = 10
  const reads: string[] = []
  const counted = new Proxy(files, {
    get(target, key: string) {
      if (typeof key === 'string' && key.startsWith('.sdlc/state/') && key.endsWith('.md')) reads.push(key)
      return target[key]
    },
  })
  repo(on, counted, mtimes)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  // the newest is active: it alone is read
  expect(new Set(reads)).toEqual(new Set(['.sdlc/state/live.md']))

  // with the newest gone, the 30 finished ones are read once, then skipped while unchanged
  delete files['.sdlc/state/live.md']
  reads.length = 0
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  const first = reads.filter(r => r.includes('done-')).length
  expect(first).toBeLessThanOrEqual(30)
  reads.length = 0
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(reads.filter(r => r.includes('done-'))).toEqual([])
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /older-live/ }))?.text).toContain('older-live')
  await ui.unmount()
})

test('a state file read half-written is read again, even when its mtime stays the same', async ($, on) => {
  // code review CR-3: a coarse timestamp can keep the mtime across the write that finishes the file
  const files: Record<string, string> = { '.sdlc/config.json': '{}', '.sdlc/state/f.md': '# f\nStat' }
  repo(on, files, { '.sdlc/state/f.md': 5 })
  withEngineFallback(on)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  files['.sdlc/state/f.md'] = STATE
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await marks(ui)).toEqual(['✓', '●', '○', '○'])
  await ui.unmount()
})

test('reserved .sdlc folders are never read as features, and both surfaces say the same words', async ($, on) => {
  const read: string[] = []
  const files = new Proxy<Record<string, string>>({
    '.sdlc/config.json': '{}',
    '.sdlc/lint/baseline.json': '{}',
    '.sdlc/capabilities/login.md': '# login',
    '.sdlc/state/2026-11-03-m-github-look.md': STATE,
    '.sdlc/state/2026-11-03-m-github-look/backlog.md': BACKLOG.replace('| B2 | Title row |', '| B2 |  |'),
  }, {
    get: (t, k) => { if (typeof k === 'string') read.push(k); return t[k as string] },
    has: (t, k) => { if (typeof k === 'string') read.push(k); return k in t },  // looked for, before a read
  })
  repo(on, files, { '.sdlc/lint': 9, '.sdlc/capabilities': 9 })  // newest: looked at first, if at all
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'python3 "/p/scripts/verify.py" red AC-002' })
  expect(read.filter(k => /\.sdlc\/(lint|capabilities)\/state\.md$/.test(k))).toEqual([])
  const words: string[] = []
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    words.push(String((await ui.find({ type: 'Text', text: /B2/ }))?.text))
    await ui.unmount()
  }
  expect(words).toEqual(['Build · B2 · failing tests', 'Build · B2 · failing tests'])  // no `B2  ` on either
})
