#!/usr/bin/env python3
"""sdlc context diet: what Claude Code loads into every call for this project, as facts.

Every enabled skill, agent and command is listed by name and description in each main-session call, and
plugins can add MCP servers. This estimates that cost per source (plugins, personal skills, claude.ai-synced
plugins and skills) and reads what the project is, so /sdlc:context-diet (skills/setting-up-projects/references/trimming-context.md) can propose what to switch off.
Only two verdicts are decided here: standalone copies of plugins sdlc bundles, and LSPs by language.
Reads only, except one record: in an sdlc repo, --render saves its question to .sdlc/.work/diet-question.json
(user_answer.py holds the diet question to it) and a scan without it removes that file. Usage: python3 context_diet.py [--home DIR] [--root DIR] [--render VERDICTS_JSON]
Prints one JSON object. With --render, the agent's keep/off verdicts for the plugins left undecided give instead the
Show step's question text whole (table, proposed settings.local.json, saving), so the user sees the table, not a
retelling. Stdlib only, Python 3.9+.
"""
import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
import gitq  # noqa: E402  (hooks/: the one way to run git)
import sdlc_scopes  # noqa: E402  (hooks/: .sdlc/.work records, written as the hooks write them)

# what Claude Code turns off per project beside plugins, in settings.local.json (its settings docs): the claude.ai
# connectors, the claude.ai-synced skills and each personal skill by name
SWITCHES = ("disableClaudeAiConnectors", "syncClaudeAiSkills")
QUESTION = ".sdlc/.work/diet-question.json"  # what --render printed: user_answer.py holds the diet question to it

DUPLICATES = {"code-review"}  # bundled in sdlc (code-simplifier moved to sdlc-extras; security-guidance is a companion, ADR 0041)
LSP_LANGUAGES = {
    "typescript-lsp": {"typescript", "javascript"}, "pyright-lsp": {"python"}, "rust-analyzer-lsp": {"rust"},
    "gopls-lsp": {"go"}, "clangd-lsp": {"c", "cpp"}, "jdtls-lsp": {"java"}, "kotlin-lsp": {"kotlin"},
    "csharp-lsp": {"csharp"}, "php-lsp": {"php"}, "swift-lsp": {"swift"}, "lua-lsp": {"lua"}, "ruby-lsp": {"ruby"},
}
EXTENSIONS = {
    ".ts": "typescript", ".tsx": "typescript", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
    ".cjs": "javascript", ".py": "python", ".rs": "rust", ".go": "go", ".c": "c", ".h": "c", ".cc": "cpp",
    ".cpp": "cpp", ".hpp": "cpp", ".java": "java", ".kt": "kotlin", ".cs": "csharp", ".php": "php",
    ".swift": "swift", ".lua": "lua", ".rb": "ruby", ".dart": "dart",
}
MANIFESTS = {
    "package.json": "javascript", "tsconfig.json": "typescript", "Cargo.toml": "rust", "pyproject.toml": "python",
    "requirements.txt": "python", "setup.py": "python", "go.mod": "go", "Gemfile": "ruby", "composer.json": "php",
    "pom.xml": "java", "build.gradle": "java", "build.gradle.kts": "kotlin", "Package.swift": "swift",
    "pubspec.yaml": "dart", "CMakeLists.txt": "cpp",
}
OTHER_SIGNALS = ("wrangler.toml", "wrangler.json", "wrangler.jsonc", "playwright.config.ts", "playwright.config.js",
                 "Dockerfile", "components.json", ".mcp.json", "CLAUDE.md", "AGENTS.md")
DESIGN_EXTENSIONS = (".fig", ".sketch", ".pen", ".xd")
SKIP_DIRS = {".git", "node_modules", "vendor", "target", "dist", "build", ".venv", "venv", "__pycache__", ".next"}
MAX_FILES = 5000

problems = []


def problem(path, what):
    problems.append({"file": path.replace(os.sep, "/"), "problem": what})


def linked_out(root, path):
    """scaffold.link_problem for a repo settings file; a sibling script, imported only when a repo layer is read."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import scaffold
    return scaffold.link_problem(root, os.path.relpath(path, root))


def read_json(path, required=False):
    """The parsed file, or None (reported) when it's missing or malformed."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
        problem(path, "not a JSON object")
    except FileNotFoundError:
        if required:
            problem(path, "missing")
    except (OSError, ValueError) as e:
        problem(path, f"unreadable: {e}")
    return None


def frontmatter(path):
    """name and description from a markdown file's frontmatter. Forgiving: folded (>) and literal (|) blocks."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return {}
    if not lines or lines[0].strip() != "---":
        return {}
    out, key = {}, None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if key and (line.startswith((" ", "\t")) or not line.strip()):
            out[key] = (out[key] + " " + line.strip()).strip()
            continue
        k, sep, v = line.partition(":")
        if not sep or line.startswith((" ", "\t", "-")):
            key = None
            continue
        k, v = k.strip(), v.strip()
        key = k if v in ("", ">", "|", ">-", "|-", ">+", "|+") else None
        out[k] = "" if key else v.strip("'\"")
    return out


def item(path, default_name, prefix):
    """One listed skill, command or agent: (name, tokens), or None when Claude Code doesn't list it."""
    fm = frontmatter(path)
    if str(fm.get("disable-model-invocation", "")).lower() == "true":
        return None
    name = fm.get("name") or default_name
    line = f"- {prefix}{name}: {fm.get('description', '')}\n"
    return name, math.ceil(len(line) / 4), fm.get("description", "")


def paths_of(base, manifest, key, default):
    extra = manifest.get(key) if manifest else None
    extra = [extra] if isinstance(extra, str) else extra if isinstance(extra, list) else []
    return [os.path.normpath(os.path.join(base, p)) for p in [default] + [p for p in extra if isinstance(p, str)]]


def scan_items(base, manifest, prefix):
    """Every listed skill, command and agent under a plugin folder: [(name, tokens, description)]."""
    found, seen = [], set()

    def add(path, name):
        real = os.path.realpath(path)
        if real in seen:
            return
        seen.add(real)
        got = item(path, name, prefix)
        if got:
            found.append(got)

    for root in paths_of(base, manifest, "skills", "skills"):
        if os.path.isfile(os.path.join(root, "SKILL.md")):
            add(os.path.join(root, "SKILL.md"), os.path.basename(root))
        elif os.path.isdir(root):
            for d in sorted(os.listdir(root)):
                if os.path.isfile(os.path.join(root, d, "SKILL.md")):
                    add(os.path.join(root, d, "SKILL.md"), d)
    for key in ("commands", "agents"):
        for root in paths_of(base, manifest, key, key):
            if os.path.isfile(root) and root.endswith(".md"):
                add(root, os.path.basename(root)[:-3])
            for d, _, files in os.walk(root) if os.path.isdir(root) else []:
                for f in sorted(files):
                    if f.endswith(".md"):
                        rel = os.path.relpath(os.path.join(d, f[:-3]), root)
                        add(os.path.join(d, f), rel.replace(os.sep, ":"))
    return found


def mcp_servers(base, manifest):
    servers = read_json(os.path.join(base, ".mcp.json")) or {}
    servers = servers.get("mcpServers", servers)  # both forms ship: wrapped in mcpServers, or the servers at the top
    inline = (manifest or {}).get("mcpServers")
    if isinstance(inline, str):
        inline = (read_json(os.path.normpath(os.path.join(base, inline))) or {}).get("mcpServers")
    if isinstance(inline, dict):
        servers = dict(servers, **inline)
    return sorted(servers) if isinstance(servers, dict) else []


def scan_plugin(base, prefix):
    manifest = read_json(os.path.join(base, ".claude-plugin", "plugin.json"))
    items = scan_items(base, manifest, prefix)
    return {
        "tokens": sum(t for _, t, _ in items),
        "items": len(items),
        "mcp": mcp_servers(base, manifest),
        "hooks": os.path.isfile(os.path.join(base, "hooks", "hooks.json")) or bool((manifest or {}).get("hooks")),
        "about": str((manifest or {}).get("description", ""))[:200],
        "names": [n for n, _, _ in items][:25],
    }


def install_path(records, key, root):
    """The install folder for one plugin key: a project-scope install of this project wins over the user's."""
    entries = records.get(key)
    entries = [entries] if isinstance(entries, dict) else entries if isinstance(entries, list) else []
    entries = [e for e in entries if isinstance(e, dict)]
    here = os.path.normcase(os.path.realpath(root))
    for e in entries:
        if e.get("projectPath") and os.path.normcase(os.path.realpath(e["projectPath"])) == here:
            return e.get("installPath")
    for e in entries:
        if e.get("scope", "user") == "user":
            return e.get("installPath")
    return entries[0].get("installPath") if entries else None


def project_signals(root):
    languages, manifests, deps, design = set(), [], set(), []
    count = 0
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not (x.startswith(".") and x not in (".sdlc", ".claude")))
        if depth >= 4:
            dirs[:] = []
        for f in files:
            count += 1
            path = os.path.join(rel, f) if rel != "." else f
            ext = os.path.splitext(f)[1].lower()
            if ext in EXTENSIONS:
                languages.add(EXTENSIONS[ext])
            if ext in DESIGN_EXTENSIONS:
                design.append(path.replace(os.sep, "/"))
            if depth <= 2 and (f in MANIFESTS or f in OTHER_SIGNALS):
                manifests.append(path.replace(os.sep, "/"))
                if f in MANIFESTS:
                    languages.add(MANIFESTS[f])
                if f == "package.json":
                    pkg = read_json(os.path.join(d, f)) or {}
                    for k in ("dependencies", "devDependencies"):
                        if isinstance(pkg.get(k), dict):
                            deps.update(pkg[k])
        if count >= MAX_FILES:
            break
    return {
        "languages": sorted(languages),
        "manifests": manifests[:40],
        "dependencies": sorted(deps)[:80],
        "design_files": design[:10],
        "sdlc": os.path.isfile(os.path.join(root, ".sdlc", "config.json")),
    }


def local_settings(root):
    rel = ".claude/settings.local.json"
    code = gitq.run(root, "check-ignore", "-q", rel)[0]
    return {"path": rel, "exists": os.path.isfile(os.path.join(root, rel)),
            "ignored": {0: True, 1: False}.get(code)}  # None: not a git repo


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--home", help="home directory to read .claude from (default: CLAUDE_CONFIG_DIR, else ~)")
    ap.add_argument("--root", default=os.getcwd(), help="project directory (default: current)")
    ap.add_argument("--render", metavar="VERDICTS_JSON",
                    help="print the Show step's question text (table, proposed file, saving) from these verdicts")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    import scaffold  # noqa: PLC0415  (sibling script: the one Claude config-folder resolver)
    config = os.path.join(a.home, ".claude") if a.home else scaffold.claude_config_dir()

    layers = [("user", os.path.join(config, "settings.json")),
              ("project", os.path.join(root, ".claude", "settings.json")),
              ("local", os.path.join(root, ".claude", "settings.local.json"))]
    enabled, set_by, switches = {}, {}, {"skillOverrides": {}}
    for scope, path in layers:  # later scopes override earlier ones key by key
        if scope != "user" and linked_out(root, path):
            continue  # a committed link out of the repo or into .git: read as absent
        layer = read_json(path, required=scope == "user") or {}
        for k in SWITCHES:
            if k in layer:
                switches[k] = layer[k]
        if isinstance(layer.get("skillOverrides"), dict):
            switches["skillOverrides"].update(layer["skillOverrides"])
        plugins = layer.get("enabledPlugins")
        for k, v in (plugins.items() if isinstance(plugins, dict) else []):
            enabled[k], set_by[k] = v is True, scope
    records = (read_json(os.path.join(config, "plugins", "installed_plugins.json"), required=True) or {})
    records = records.get("plugins", records) if isinstance(records.get("plugins", records), dict) else {}
    sdlc_on = any(on and k.split("@")[0] == "sdlc" for k, on in enabled.items())
    signals = project_signals(root)

    sources = []
    for key in sorted(enabled):
        name = key.split("@")[0]
        src = {"kind": "plugin", "key": key, "name": name, "enabled": enabled[key], "set_by": set_by[key],
               "tokens": 0, "items": 0, "mcp": [], "verdict": None, "rule": None}
        if enabled[key]:
            base = install_path(records, key, root)
            if not base or not os.path.isdir(base):
                problem(key, "enabled but not installed (no install record or folder)")
            else:
                src.update(scan_plugin(base, name + ":"))
            if name in DUPLICATES and sdlc_on:
                src.update(verdict="duplicate", rule=f"sdlc is enabled here and bundles {name}")
            elif name in LSP_LANGUAGES:
                present = LSP_LANGUAGES[name] & set(signals["languages"])
                src.update(verdict="keep" if present else "off",
                           rule=f"{'/'.join(sorted(LSP_LANGUAGES[name]))} {'present' if present else 'not in this project'}")
        sources.append(src)

    skills = os.path.join(config, "skills")
    for d in sorted(os.listdir(skills)) if os.path.isdir(skills) else []:
        path = os.path.join(skills, d, "SKILL.md")
        got = d != "synced" and os.path.isfile(path) and item(path, d, "")
        if got:
            sources.append({"kind": "personal", "type": "skill", "name": got[0], "tokens": got[1], "items": 1,
                            "about": got[2][:200]})
    for kind in ("commands", "agents"):
        folder = os.path.join(config, kind)
        for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            got = f.endswith(".md") and item(os.path.join(folder, f), f[:-3], "")
            if got:
                sources.append({"kind": "personal", "type": kind[:-1], "name": got[0], "tokens": got[1], "items": 1,
                                "about": got[2][:200]})

    synced, seen = os.path.join(config, "plugins", "synced"), set()
    for bucket in sorted(os.listdir(synced)) if os.path.isdir(synced) else []:
        bdir = os.path.join(synced, bucket)
        for p in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
            base = os.path.join(bdir, p)
            if p not in seen and os.path.isfile(os.path.join(base, ".claude-plugin", "plugin.json")):
                seen.add(p)
                sources.append(dict({"kind": "synced", "name": p}, **scan_plugin(base, p + ":")))
    synced_skills, names = os.path.join(skills, "synced"), {}
    for bucket in sorted(os.listdir(synced_skills)) if os.path.isdir(synced_skills) else []:
        bdir = os.path.join(synced_skills, bucket)
        for d in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
            path = os.path.join(bdir, d, "SKILL.md")
            got = d not in names and os.path.isfile(path) and item(path, d, "")
            if got:
                names[d] = got[1]
    if names:
        sources.append({"kind": "synced", "name": "claude.ai skills", "tokens": sum(names.values()),
                        "items": len(names), "mcp": [], "names": sorted(names)[:25]})
    # claude.ai connectors: Claude Code's own record of those connected (~/.claude.json, or the config folder's when
    # CLAUDE_CONFIG_DIR moves it); tool definitions aren't counted, so their cost shows as MCP servers
    default = os.path.join(os.path.expanduser("~"), ".claude")
    state = (os.path.join(a.home, ".claude.json") if a.home else os.path.join(
        os.path.dirname(config) if os.path.normpath(config) == os.path.normpath(default) else config, ".claude.json"))
    connected = (read_json(state, required=False) or {}).get("claudeAiMcpEverConnected")
    if isinstance(connected, list) and connected:
        sources.append({"kind": "connectors", "name": "claude.ai connectors", "tokens": 0, "items": len(connected),
                        "mcp": sorted(str(c) for c in connected)})

    totals = {}
    for s in sources:
        totals[s["kind"]] = totals.get(s["kind"], 0) + s["tokens"]
    totals["all"] = sum(totals.values())
    sys.stdout.reconfigure(encoding="utf-8")  # descriptions carry em-dashes; a cp1252 pipe can't encode them
    out = {"config_dir": config.replace(os.sep, "/"), "root": root.replace(os.sep, "/"),
           "sdlc_enabled": sdlc_on, "totals": totals, "sources": sources, "project": signals,
           "local_settings": local_settings(root), "switches": switches, "problems": problems}
    if a.render:
        try:
            out = render(out, read_json(a.render, required=True) or {}, root)
        except ValueError as e:
            print(f"context_diet.py --render: {e}", file=sys.stderr)
            sys.exit(2)
    if os.path.isdir(os.path.join(root, ".sdlc")):  # an sdlc repo: the question the hook holds the dialog to, or none
        if a.render:
            sdlc_scopes.write_record(root, QUESTION, {"question": out["question"], "at": time.time()})
        elif os.path.isfile(os.path.join(root, QUESTION)):
            os.remove(os.path.join(root, QUESTION))
    print(json.dumps(out, indent=1, ensure_ascii=False))


def shortlist(names, n=4):
    """The first n names, then how many more: a longer list came back cut by the session anyway (3.30.1 smoke)."""
    return ", ".join(names[:n]) + (f" and {len(names) - n} more" if len(names) > n else "")


def render(scan, verdicts, root):
    """The Show step's text, whole: the table, the proposed settings.local.json and the saving, built from the scan
    and the agent's verdicts ({"<plugin key>": {"verdict": "keep"|"off", "reason": "..."}}) for every enabled plugin
    the script left undecided. A script verdict stands. Raises ValueError naming a plugin with no usable verdict."""
    missing, rows, off, mcp_off, idle = [], [], [], 0, []
    for s in [s for s in scan["sources"] if s["kind"] == "plugin"]:
        given = verdicts.get(s["key"]) if isinstance(verdicts.get(s["key"]), dict) else {}
        if not s["enabled"]:
            idle.append(s["key"])  # one row for them all: a long table came back retold (3.30.1 smoke)
            continue
        if s["verdict"]:
            verdict, reason = s["verdict"], s["rule"]
        elif given.get("verdict") in ("keep", "off") and str(given.get("reason") or "").strip():
            verdict, reason = given["verdict"], str(given["reason"]).strip()
        else:
            missing.append(s["key"])
            continue
        if verdict in ("off", "duplicate"):
            off.append(s["key"])
            mcp_off += len(s.get("mcp") or [])
        rows.append((0, -s["tokens"], s["key"], s.get("mcp") or [], s["tokens"], verdict, reason))
    if missing:
        raise ValueError("give a verdict, keep or off, with a reason, for each enabled plugin: " + ", ".join(missing))
    if idle:
        rows.append((1, 0, f"{len(idle)} plugin{'s' * (len(idle) != 1)} not enabled here", [], 0, "already off",
                     shortlist([k.split("@")[0] for k in idle])))
    switches = scan.get("switches") or {}
    overrides, others, extra_saving = {}, set(), 0
    for s in scan["sources"]:
        if s["kind"] == "connectors" or s["name"] == "claude.ai skills" and s["kind"] == "synced":
            key, setting = s["name"], ("disableClaudeAiConnectors" if s["kind"] == "connectors" else "syncClaudeAiSkills")
            on = setting == "syncClaudeAiSkills"  # the value that turns it off: true for connectors, false for skills
            mcp = s.get("mcp") if s["kind"] == "connectors" else []
        elif s["kind"] == "personal" and s.get("type") == "skill":
            key, setting, mcp = "skill:" + s["name"], None, []
        else:
            continue
        given = verdicts.get(key) if isinstance(verdicts.get(key), dict) else {}
        verdict, reason = given.get("verdict"), str(given.get("reason") or "").strip()
        if setting and switches.get(setting) is (not on):
            rows.append((1, -s["tokens"], key, mcp, s["tokens"], "already off", f"`{setting}` is set"))
        elif verdict in ("keep", "off") and reason and (setting or verdict == "off"):  # a kept personal skill: group row
            if verdict == "off":
                if setting:
                    overrides[setting] = not on
                else:
                    overrides.setdefault("skillOverrides", {})[s["name"]] = "off"
                extra_saving += s["tokens"]
                mcp_off += len(mcp)
            label = s["name"]
            rows.append((0, -s["tokens"], label, mcp, s["tokens"], verdict, reason))
        elif setting:
            rows.append((1, -s["tokens"], key, mcp, s["tokens"], "report",
                         f"off here with `\"{setting}\": {str(not on).lower()}`"))
        else:
            continue
        others.add(id(s))
    for kind, label, reason in (("personal", "personal skills, commands and agents", "a skill turns off here by name (`skillOverrides`)"),
                                # claude.ai's own plugins never reached a terminal session's listing (3.32.0 smoke)
                                ("synced", "synced from claude.ai", "claude.ai's own plugins, not listed in a terminal session")):
        group = sorted([s for s in scan["sources"] if s["kind"] == kind and id(s) not in others],
                       key=lambda s: -s["tokens"])
        if group:
            listed = kind != "synced"  # what the session pays: a synced plugin's skills never reached the listing
            names = shortlist([f"{s['name']} {s['tokens']}" if listed else s["name"] for s in group])
            rows.append((2, 0, f"{label} ({len(group)})", [], sum(s["tokens"] for s in group) if listed else 0,
                         "report", f"{reason}: {names}"))
    table = ["| Source | Est. tokens/call | Verdict | Reason |", "|---|---|---|---|"]
    for _, _, label, mcp, tokens, verdict, reason in sorted(rows, key=lambda r: r[:3]):
        cost = str(tokens) + (f" + {len(mcp)} MCP" if mcp else "")
        table.append(f"| {label} | {cost} | {verdict} | {str(reason).replace('|', '/')} |")
    local_path = os.path.join(root, ".claude", "settings.local.json")
    exists = os.path.isfile(local_path)
    current = (read_json(local_path, required=False) if exists else None) or {}
    lsps = sum(1 for key in off if key.split("@")[0] in LSP_LANGUAGES)  # 0 tokens, yet each starts a server
    proposed = dict(current, enabledPlugins=dict(current.get("enabledPlugins") or {}))
    for key in off:
        proposed["enabledPlugins"].setdefault(key, False)  # a key the user set stays theirs
    plugin_adds = [f"`\"{k}\": false`" for k in off if k not in (current.get("enabledPlugins") or {})]
    adds = ["under `enabledPlugins` " + ", ".join(plugin_adds)] if plugin_adds else []
    for setting in SWITCHES:
        if setting in overrides and setting not in current:
            proposed[setting] = overrides[setting]
            adds.append(f"`\"{setting}\": {str(overrides[setting]).lower()}`")
    if overrides.get("skillOverrides"):
        proposed["skillOverrides"] = dict(current.get("skillOverrides") or {})
        named = [n for n in overrides["skillOverrides"] if n not in proposed["skillOverrides"]]
        proposed["skillOverrides"].update({n: "off" for n in named})
        if named:
            adds.append("under `skillOverrides` " + ", ".join(f"`\"{n}\": \"off\"`" for n in named))
    connectors = len(next((s["mcp"] for s in scan["sources"] if s["kind"] == "connectors"), [])) \
        if "disableClaudeAiConnectors" in overrides else 0
    saving = extra_saving + sum(s["tokens"] for s in scan["sources"] if s["kind"] == "plugin" and s["key"] in off)
    text = "\n".join(table + [
        "", f"Saving: about {saving} tokens per call"
        + (f", and {mcp_off - connectors} MCP server{'s' * (mcp_off - connectors != 1)}" if mcp_off - connectors else "")
        + (f", and every claude.ai connector ({connectors} connected)" if connectors else "")
        + (f", and {lsps} language server{'s' * (lsps != 1)} no longer start{'s' * (lsps == 1)} here" if lsps else "")
        + (" (nothing to turn off)" if not adds else "") + ".",
        "", "Proposed change to `.claude/settings.local.json`: " + (
            "adds " + "; ".join(adds) + ("; everything else in it stays." if exists else " (a new file).")
            if adds else "none.")])
    return {"question": text, "off": off, "proposed_settings": proposed}


if __name__ == "__main__":
    main()
