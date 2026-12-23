"""scripts/context_diet.py: per-source cost of what Claude Code lists every call, and the deterministic verdicts."""
import json
import math
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook

SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "context_diet.py")


class ContextDietTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.write("project/app.py", "print('hi')\n")
        cache = ".claude/plugins/cache"
        self.write("home/.claude/settings.json", json.dumps({"enabledPlugins": {
            "sdlc@sdlc": True, "code-review@claude-plugins-official": True,
            "rust-analyzer-lsp@claude-plugins-official": True, "playwright@claude-plugins-official": True,
            "figma@claude-plugins-official": False}}))
        self.write("home/.claude/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {
            k: [{"scope": "user", "installPath": self.path(f"home/{cache}/{k.split('@')[0]}")}]
            for k in ("sdlc@sdlc", "code-review@claude-plugins-official", "rust-analyzer-lsp@claude-plugins-official",
                      "playwright@claude-plugins-official", "figma@claude-plugins-official")}}))
        self.write(f"home/{cache}/sdlc/skills/start/SKILL.md", "---\nname: start\ndescription: >\n  Start a feature\n---\n")
        self.write(f"home/{cache}/code-review/commands/code-review.md", "---\ndescription: Review a PR\n---\n")
        self.write(f"home/{cache}/rust-analyzer-lsp/README.md", "lsp\n")
        self.write(f"home/{cache}/playwright/.mcp.json", json.dumps({"playwright": {"command": "npx"}}))  # no mcpServers key
        self.write(f"home/{cache}/figma/skills/figma-use/SKILL.md", "---\nname: figma-use\ndescription: Figma\n---\n")
        self.write(f"home/{cache}/figma/.mcp.json", json.dumps({"mcpServers": {"figma": {}}}))
        self.write("home/.claude/skills/wrangler/SKILL.md", "---\nname: wrangler\ndescription: Run Wrangler\n---\n")
        self.write("home/.claude/skills/synced/b1/docx/SKILL.md", "---\nname: docx\ndescription: Word files\n---\n")

    def diet(self):
        p = subprocess.run([sys.executable, SCRIPT, "--home", self.path("home"), "--root", self.path("project")],
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        return out, {s["name"]: s for s in out["sources"]}

    def test_fixture_home_gives_sources_costs_and_duplicate_verdicts(self):
        out, src = self.diet()
        cost = lambda line: math.ceil(len(line) / 4)  # noqa: E731
        self.assertEqual((src["sdlc"]["tokens"], src["sdlc"]["items"]), (cost("- sdlc:start: Start a feature\n"), 1))
        self.assertEqual(src["code-review"]["verdict"], "duplicate")
        self.assertEqual(src["rust-analyzer-lsp"]["verdict"], "off")  # python here, no rust
        self.assertIsNone(src["sdlc"]["verdict"])
        self.assertEqual((src["figma"]["enabled"], src["figma"]["tokens"]), (False, 0))
        self.assertEqual(src["playwright"]["mcp"], ["playwright"])
        self.assertEqual((src["wrangler"]["kind"], src["wrangler"]["tokens"]), ("personal", cost("- wrangler: Run Wrangler\n")))
        self.assertEqual((src["claude.ai skills"]["kind"], src["claude.ai skills"]["items"]), ("synced", 1))
        self.assertNotIn("docx", src)  # a synced skill is not a personal one
        self.assertEqual(out["problems"], [])

    def render(self, verdicts):
        self.write("verdicts.json", json.dumps(verdicts))
        return subprocess.run([sys.executable, SCRIPT, "--home", self.path("home"), "--root", self.path("project"),
                               "--render", self.path("verdicts.json")], capture_output=True, encoding="utf-8",
                              errors="replace")

    def test_render_prints_the_table_and_proposed_file_to_paste_into_the_question(self):
        # 3.30.0 and 3.30.1 smoke: left to write the table itself, a session summarised it in prose
        self.write("project/.claude/settings.local.json", json.dumps({"enabledPlugins": {"x@y": True}, "env": {"A": "1"}}))
        p = self.render({"sdlc@sdlc": {"verdict": "keep", "reason": "sdlc repo"}, "x@y": {"verdict": "keep", "reason": "mine"},
                         "playwright@claude-plugins-official": {"verdict": "off", "reason": "no browser tests here"}})
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        text = out["question"]
        self.assertIn("| Source | Est. tokens/call | Verdict | Reason |", text)
        rows = [line for line in text.splitlines() if line.startswith("| ") and "---" not in line][1:]
        by_source = {r.split("|")[1].strip(): [c.strip() for c in r.split("|")[2:5]] for r in rows}
        self.assertEqual(by_source["code-review@claude-plugins-official"][1], "duplicate")  # the script's verdict stands
        self.assertEqual(by_source["rust-analyzer-lsp@claude-plugins-official"][1], "off")
        self.assertEqual(by_source["playwright@claude-plugins-official"][1:], ["off", "no browser tests here"])
        self.assertEqual(by_source["sdlc@sdlc"][1], "keep")
        self.assertIn("+ 1 MCP", by_source["playwright@claude-plugins-official"][0])
        self.assertLess(text.index("sdlc@sdlc"), text.index("wrangler"))  # plugins first, then the rest
        # Short enough to paste whole (3.30.1 smoke: ~50 rows came back merged): one row per enabled plugin, one for
        # those already off, one for personal sources, one for synced
        self.assertEqual(by_source["1 plugin not enabled here"][1:], ["already off", "figma"])
        self.assertIn("personal skills, commands and agents (1)", by_source)
        self.assertEqual(by_source["claude.ai skills"][1], "report")  # no verdict on it: the setting is named
        self.assertEqual(len(rows), 8)  # 5 enabled plugins (x@y included), already off, personal, claude.ai skills
        proposed = out["proposed_settings"]
        self.assertEqual(proposed["enabledPlugins"], {
            "x@y": True, "code-review@claude-plugins-official": False,
            "rust-analyzer-lsp@claude-plugins-official": False, "playwright@claude-plugins-official": False})
        self.assertEqual(proposed["env"], {"A": "1"})  # every other setting kept
        # the change, not the whole file: a session replaced a 27-line JSON block with this sentence (3.30.1 smoke)
        self.assertIn("Proposed change to `.claude/settings.local.json`: adds under `enabledPlugins` "
                      '`"code-review@claude-plugins-official": false`', text)
        self.assertIn("everything else in it stays.", text)
        self.assertNotIn('"x@y"', text)  # an existing key isn't repeated
        self.assertEqual(sorted(out["off"]), ["code-review@claude-plugins-official",
                                              "playwright@claude-plugins-official",
                                              "rust-analyzer-lsp@claude-plugins-official"])
        self.assertIn("and 1 MCP server", text)
        # 3.30.1 smoke: the session added these itself when the text left them out
        self.assertIn("and 1 language server no longer starts here", text)  # rust-analyzer: 0 tokens, still a server
        os.remove(self.path("project/.claude/settings.local.json"))
        p = self.render({"sdlc@sdlc": {"verdict": "keep", "reason": "sdlc repo"},
                         "playwright@claude-plugins-official": {"verdict": "keep", "reason": "browser tests"}})
        text = json.loads(p.stdout)["question"]
        self.assertIn("(a new file).", text)
        self.assertNotIn("everything else in it stays", text)

    def test_the_diet_question_is_asked_with_the_rendered_table_whole(self):
        # smoke tests 3.30.0, 3.30.1 and 3.31.7 C4: the instruction alone didn't hold; a session retold the table in
        # one line of prose, so a hook now holds the question until it carries the table
        subprocess.run(["git", "init", "-q", self.path("project")], check=True)
        self.write("project/.sdlc/config.json", "{}")
        p = self.render({"sdlc@sdlc": {"verdict": "keep", "reason": "sdlc repo"},
                         "playwright@claude-plugins-official": {"verdict": "off", "reason": "no browser tests here"}})
        self.assertEqual(p.returncode, 0, p.stderr)
        text = json.loads(p.stdout)["question"]
        record = self.path("project/.sdlc/.work/diet-question.json")
        with open(record, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["question"], text)
        hook = [sys.executable, os.path.join(HOOKS, "user_answer.py")]

        def ask(header, question):
            return run_hook(hook, {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion",
                                   "tool_use_id": "toolu_1", "cwd": self.path("project"), "tool_input": {"questions": [
                                       {"header": header, "question": question, "multiSelect": False, "options": [
                                           {"label": "All", "description": "write it"},
                                           {"label": "None", "description": "leave it"}]}]}},
                            self.path("project"), {"PYTHONUTF8": "1"})[1]

        out = ask("Context diet", "Turn off playwright and the rust language server (~900 tokens/call)?")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny", out)
        self.assertIn("diet-question.json", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNone(ask("Layout", "Where should sdlc's docs live?"))  # another question passes
        # 3.35.0 smoke H5: the diet question was asked in chat, the record stayed, and an hour of dialogs that
        # only name a plugin were refused: /sdlc:eject's own question among them
        self.assertIsNone(ask("Eject", "Remove the sdlc plugin's files from this repo? Your docs stay."))
        self.assertIsNone(ask("Plugin keys", "Where do the plugin keys go: this machine or the team's settings?"))
        # asked as plain text (the step's own fallback): the user's next message is the answer, so the record goes
        prompt = [sys.executable, os.path.join(HOOKS, "userpromptsubmit.py")]

        def says(words):
            run_hook(prompt, {"hook_event_name": "UserPromptSubmit", "cwd": self.path("project"), "prompt": words},
                     self.path("project"), {"PYTHONUTF8": "1"})

        says("<task-notification>a background command ended</task-notification>")
        self.assertTrue(os.path.exists(record))  # not the user's words
        says("all of them")
        self.assertFalse(os.path.exists(record))
        self.assertIsNone(ask("Context diet", "Turn off playwright as well?"))
        self.render({"sdlc@sdlc": {"verdict": "keep", "reason": "sdlc repo"},
                     "playwright@claude-plugins-official": {"verdict": "off", "reason": "no browser tests here"}})
        self.assertIsNone(ask("Context diet", text + "\n\nWrite the file?"))  # the table whole passes
        self.assertFalse(os.path.exists(record))  # asked: the next plugin question isn't held
        self.assertIsNone(ask("Plugins", "Turn on sdlc-extras?"))

    def test_connectors_claude_ai_skills_and_personal_skills_can_be_turned_off_here(self):
        # Claude Code turns these off per project in settings.local.json: `disableClaudeAiConnectors`,
        # `syncClaudeAiSkills` and `skillOverrides`; the diet reported them as out of reach (3.31.7 smoke)
        self.write("home/.claude.json", json.dumps({"claudeAiMcpEverConnected": ["claude.ai Gmail", "claude.ai Slack"]}))
        self.write("home/.claude/skills/brand/SKILL.md", "---\nname: brand\ndescription: House style\n---\n")
        out, src = self.diet()
        self.assertEqual(src["claude.ai connectors"]["mcp"], ["claude.ai Gmail", "claude.ai Slack"])
        keep = {"sdlc@sdlc": {"verdict": "keep", "reason": "sdlc repo"},
                "playwright@claude-plugins-official": {"verdict": "keep", "reason": "browser tests"}}
        # no verdict on them: report rows that name the setting
        text = json.loads(self.render(keep).stdout)["question"]
        self.assertIn("disableClaudeAiConnectors", text)
        self.assertIn("syncClaudeAiSkills", text)
        p = self.render(dict(keep, **{
            "claude.ai connectors": {"verdict": "off", "reason": "no mail or chat work here"},
            "claude.ai skills": {"verdict": "off", "reason": "no office files here"},
            "skill:wrangler": {"verdict": "off", "reason": "no Cloudflare here"},
            "skill:brand": {"verdict": "keep", "reason": "the site's style"}}))
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        proposed, text = out["proposed_settings"], out["question"]
        self.assertIs(proposed["disableClaudeAiConnectors"], True)
        self.assertIs(proposed["syncClaudeAiSkills"], False)
        self.assertEqual(proposed["skillOverrides"], {"wrangler": "off"})
        rows = {r.split("|")[1].strip(): r.split("|")[3].strip() for r in text.splitlines() if r.startswith("| ")}
        self.assertEqual((rows["claude.ai connectors"], rows["claude.ai skills"], rows["wrangler"]), ("off",) * 3)
        self.assertIn("personal skills, commands and agents (1)", rows)  # brand stays in the group row
        self.assertIn("every claude.ai connector (2 connected)", text)  # off removes them all, not only these
        self.assertIn('`"disableClaudeAiConnectors": true`', text)
        self.assertNotIn("pdf and xlsx", text)  # 3.32.0 smoke: with syncClaudeAiSkills off, none synced
        # claude.ai's own plugins never reached a terminal session's listing (3.32.0 smoke): 0, not their size
        self.write("home/.claude/plugins/synced/b1/figma/.claude-plugin/plugin.json", "{}")
        self.write("home/.claude/plugins/synced/b1/figma/skills/f/SKILL.md", "---\nname: f\ndescription: Figma\n---\n")
        text = json.loads(self.render(keep).stdout)["question"]
        row = next(r for r in text.splitlines() if r.startswith("| synced from claude.ai (1)"))
        self.assertEqual(row.split("|")[2].strip(), "0")
        self.assertNotIn("smoke", text)  # a provenance note is the code's, never the user's (3.32.0 smoke)
        # set already: the row says so and the file isn't changed for it
        self.write("project/.claude/settings.local.json", json.dumps({"disableClaudeAiConnectors": True}))
        p = self.render(dict(keep, **{"claude.ai connectors": {"verdict": "off", "reason": "x"}}))
        rows = {r.split("|")[1].strip(): r.split("|")[3].strip() for r in json.loads(p.stdout)["question"].splitlines()
                if r.startswith("| ")}
        self.assertEqual(rows["claude.ai connectors"], "already off")

    def test_render_refuses_an_enabled_plugin_left_without_a_verdict(self):
        p = self.render({"sdlc@sdlc": {"verdict": "keep", "reason": "sdlc repo"}})
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("playwright@claude-plugins-official", p.stderr)
        p = self.render({"sdlc@sdlc": {"verdict": "maybe", "reason": "?"},
                         "playwright@claude-plugins-official": {"verdict": "off", "reason": "x"}})
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("keep or off", p.stderr)

    def test_security_guidance_is_a_companion_not_a_duplicate(self):
        # ADR 0041: sdlc relies on the upstream security-guidance plugin, so the diet never offers to turn it off
        key, cache = "security-guidance@claude-plugins-official", ".claude/plugins/cache"
        settings = json.loads(self.read("home/.claude/settings.json"))
        settings["enabledPlugins"][key] = True
        self.write("home/.claude/settings.json", json.dumps(settings))
        installed = json.loads(self.read("home/.claude/plugins/installed_plugins.json"))
        installed["plugins"][key] = [{"scope": "user", "installPath": self.path(f"home/{cache}/security-guidance")}]
        self.write("home/.claude/plugins/installed_plugins.json", json.dumps(installed))
        self.write(f"home/{cache}/security-guidance/commands/security-review.md", "---\ndescription: Review\n---\n")
        out, src = self.diet()
        self.assertTrue(src["sdlc"]["enabled"])
        self.assertTrue(src["security-guidance"]["enabled"])
        self.assertNotEqual(src["security-guidance"]["verdict"], "duplicate")
        self.assertEqual(src["code-review"]["verdict"], "duplicate")
        self.assertEqual(out["problems"], [])

    def test_a_settings_layer_linked_out_of_the_repo_is_skipped(self):
        # R2-M2 of 2026-11-22-s-fixed-writers-refuse-links: a linked project layer never decides what's on
        outside = self.outside_dir()
        with open(os.path.join(outside, "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"enabledPlugins": {"figma@claude-plugins-official": True}}, f)
        os.makedirs(self.path("project/.claude"))
        try:
            os.symlink(os.path.join(outside, "settings.json"), self.path("project/.claude/settings.json"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        _, src = self.diet()
        self.assertFalse(src["figma"]["enabled"])

    def test_malformed_installed_plugins_is_reported_not_a_crash(self):
        self.write("home/.claude/plugins/installed_plugins.json", "{not json")
        out, src = self.diet()
        files = [p["file"] for p in out["problems"]]
        self.assertTrue(any(f.endswith("installed_plugins.json") for f in files), out["problems"])
        self.assertIn("sdlc@sdlc", files)  # enabled, but its folder can't be found
        self.assertEqual(src["code-review"]["verdict"], "duplicate")


class TrimmingProcedureTest(unittest.TestCase):
    def test_the_table_is_shown_and_a_zero_token_off_verdict_is_proposed(self):
        # smoke test 3.20.0 C4: swift-lsp came back `off` at 0 tokens, and setup skipped the table and the question
        with open(os.path.join(PLUGIN_ROOT, "skills", "setting-up-projects", "references", "trimming-context.md"),
                  encoding="utf-8") as f:
            text = f.read()
        show = text.split("## 3. Show", 1)[1].split("## 4.", 1)[0]
        self.assertIn("Always show this step", show)
        self.assertIn("whatever its `tokens`", show)
        self.assertIn("go inside the dialog", show)  # 3.20.1 C4: shown before the dialog, it was never seen
