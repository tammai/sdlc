#!/usr/bin/env python3
"""Configuration loader for hookify plugin.

Loads and parses .claude/hookify.*.local.md files.
"""

import os
import sys
import glob
import re
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field


@dataclass
class Condition:
    """A single condition for matching."""
    field: str  # "command", "new_text", "old_text", "file_path", etc.
    operator: str  # "regex_match", "contains", "equals", etc.
    pattern: str  # Pattern to match

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Condition':
        """Create Condition from dict."""
        return cls(
            field=data.get('field', ''),
            operator=str(data.get('operator', 'regex_match')).strip().lower(),
            pattern=data.get('pattern', '')
        )


@dataclass
class Rule:
    """A hookify rule."""
    name: str
    enabled: bool
    event: str  # "bash", "file", "stop", "all", etc.
    pattern: Optional[str] = None  # Simple pattern (legacy)
    conditions: List[Condition] = field(default_factory=list)
    action: str = "warn"  # "warn", "ask" (a tool call waits for the user) or "block"
    tool_matcher: Optional[str] = None  # Override tool matching
    message: str = ""  # Message body from markdown

    @classmethod
    def from_dict(cls, frontmatter: Dict[str, Any], message: str) -> 'Rule':
        """Create Rule from frontmatter dict and message body."""
        # Handle both simple pattern and complex conditions
        conditions = []

        # New style: explicit conditions list
        if 'conditions' in frontmatter:
            cond_list = frontmatter['conditions']
            if isinstance(cond_list, list):
                conditions = [Condition.from_dict(c) for c in cond_list]

        # Legacy style: simple pattern field
        simple_pattern = frontmatter.get('pattern')
        if simple_pattern and not conditions:
            # Convert simple pattern to condition
            # Infer field from event
            event = str(frontmatter.get('event', 'all')).strip().lower()
            if event == 'bash':
                field = 'command'
            elif event == 'file':
                field = 'new_text'
            else:
                field = 'content'

            conditions = [Condition(
                field=field,
                operator='regex_match',
                pattern=simple_pattern
            )]

        return cls(
            name=frontmatter.get('name', 'unnamed'),
            enabled=frontmatter.get('enabled', True),
            event=str(frontmatter.get('event', 'all')).strip().lower(),
            pattern=simple_pattern,
            conditions=conditions,
            action=str(frontmatter.get('action', 'warn')).strip().lower(),
            tool_matcher=frontmatter.get('tool_matcher'),
            message=message.strip()
        )


def extract_frontmatter(content: str) -> tuple[Dict[str, Any], str]:
    """Extract YAML frontmatter and message body from markdown.

    Returns (frontmatter_dict, message_body).

    Supports multi-line dictionary items in lists by preserving indentation.
    """
    content = content.lstrip('\ufeff \t\r\n')
    if not content.startswith('---'):
        return {}, content

    # Split on --- markers
    parts = content.split('---', 2)
    if len(parts) < 3:
        return {}, content

    frontmatter_text = parts[1]
    message = parts[2].strip()

    # Simple YAML parser that handles indented list items
    frontmatter = {}
    lines = frontmatter_text.split('\n')

    current_key = None
    current_list = []
    current_dict = {}
    in_list = False
    in_dict_item = False

    for line in lines:
        # Skip empty lines and comments
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue

        # Check indentation level
        indent = len(line) - len(line.lstrip())

        # Top-level key (no indentation or minimal)
        if indent == 0 and ':' in line and not line.strip().startswith('-'):
            # Save previous list/dict if any
            if in_list and current_key:
                if in_dict_item and current_dict:
                    current_list.append(current_dict)
                    current_dict = {}
                frontmatter[current_key] = current_list
                in_list = False
                in_dict_item = False
                current_list = []

            key, value = line.split(':', 1)
            key = key.strip()
            value = value.strip()

            if not value:
                # Empty value - list or nested structure follows
                current_key = key
                in_list = True
                current_list = []
            else:
                # Simple key-value pair
                value = value.strip('"').strip("'")
                if value.lower() == 'true':
                    value = True
                elif value.lower() == 'false':
                    value = False
                frontmatter[key] = value

        # List item (starts with -)
        elif stripped.startswith('-') and in_list:
            # Save previous dict item if any
            if in_dict_item and current_dict:
                current_list.append(current_dict)
                current_dict = {}

            item_text = stripped[1:].strip()

            # Check if this is an inline dict (key: value on same line)
            if ':' in item_text and ',' in item_text:
                # Inline comma-separated dict: "- field: command, operator: regex_match"
                item_dict = {}
                for part in item_text.split(','):
                    if ':' in part:
                        k, v = part.split(':', 1)
                        item_dict[k.strip()] = v.strip().strip('"').strip("'")
                current_list.append(item_dict)
                in_dict_item = False
            elif ':' in item_text:
                # Start of multi-line dict item: "- field: command"
                in_dict_item = True
                k, v = item_text.split(':', 1)
                current_dict = {k.strip(): v.strip().strip('"').strip("'")}
            else:
                # Simple list item
                current_list.append(item_text.strip('"').strip("'"))
                in_dict_item = False

        # Continuation of dict item (indented under list item)
        elif indent > 2 and in_dict_item and ':' in line:
            # This is a field of the current dict item
            k, v = stripped.split(':', 1)
            current_dict[k.strip()] = v.strip().strip('"').strip("'")

    # Save final list/dict if any
    if in_list and current_key:
        if in_dict_item and current_dict:
            current_list.append(current_dict)
        frontmatter[current_key] = current_list

    return frontmatter, message


# Must match RuleEngine._check_condition: an unknown operator never matches.
OPERATORS = ('regex_match', 'not_regex_match', 'contains', 'not_contains', 'equals', 'starts_with', 'ends_with')
ACTIONS = ('warn', 'ask', 'block')
EVENTS = ('bash', 'file', 'stop', 'prompt', 'all')
MAX_PROBLEMS_SHOWN = 5


def rule_problems(rule: Rule) -> List[str]:
    """Why a rule would silently never fire (or fire weaker than written)."""
    problems = []
    if not rule.conditions:
        problems.append("no conditions parsed, so it never fires")
    if rule.event not in EVENTS:
        problems.append(f"unknown event '{rule.event}' (use {', '.join(EVENTS)}), so it never loads")
    if rule.action not in ACTIONS:
        problems.append(f"unknown action '{rule.action}' (use warn, ask or block), so it only warns")
    for c in rule.conditions:
        if c.operator not in OPERATORS:
            problems.append(f"unknown operator '{c.operator}', so it never matches")
        elif c.operator.endswith('regex_match'):
            try:
                re.compile(c.pattern)
            except re.error as e:
                problems.append(f"invalid regex ({e}), so it never matches")
    return problems


def attach_problems(result: Dict[str, Any], problems: List[str]) -> Dict[str, Any]:
    """Add rule problems to the hook output's systemMessage, where the user sees them."""
    if not problems:
        return result
    shown = problems[:MAX_PROBLEMS_SHOWN]
    note = "hookify: guardrail rules that may not work as written:\n- " + "\n- ".join(shown)
    if len(problems) > len(shown):
        note += f"\n- ...and {len(problems) - len(shown)} more (run /sdlc:doctor)"
    result = dict(result)
    result['systemMessage'] = (result['systemMessage'] + "\n\n" + note) if result.get('systemMessage') else note
    return result


def _rule_files(root: str) -> List[str]:
    # Personal rules: .claude/hookify.*.local.md (git-ignored).
    # Team rules: .claude/hookify/*.md (committed; sdlc-*.md are installed by /sdlc:setup).
    files = sorted(glob.glob(os.path.join(root, '.claude', 'hookify.*.local.md')))
    files += sorted(glob.glob(os.path.join(root, '.claude', 'hookify', '*.md')))
    return files


def find_project_root() -> str:
    """The directory whose .claude/ holds the rules.

    A hook can start in a subdirectory of the project; rules read relative to
    that cwd would silently not load, and every guardrail would allow.
    """
    project_dir = os.environ.get('CLAUDE_PROJECT_DIR')
    if project_dir:
        return project_dir
    start = os.getcwd()
    here = start
    while True:
        if _rule_files(here):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return start
        here = parent


def load_rules(event: Optional[str] = None, problems: Optional[List[str]] = None,
               extra_root: Optional[str] = None, guards_only: bool = False) -> List[Rule]:
    """Load all hookify rules from .claude directory.

    Args:
        event: Optional event filter ("bash", "file", "stop", etc.)
        problems: Optional list that receives one line per rule that is broken
            (see rule_problems), so the caller can report it instead of failing open silently.
        extra_root: Optional repo whose rules apply too (a call into an sdlc repo below a session started above
            it). Its enabled rules replace the project's enabled rules of the same name.
        guards_only: Only the guards (GUARDS): what an advisory repo still runs.

    Returns:
        List of enabled Rule objects matching the event.
    """
    files = _rule_files(find_project_root())
    rules = _load_rule_files(files, event, problems)
    if extra_root:
        more = _rule_files(extra_root)
        extra = _load_rule_files(more, event, problems)
        names = {r.name for r in extra}
        rules = [r for r in rules if r.name not in names] + extra
        files = files + more
    # The guards hold from install (ADR 0046): the plugin's own copy of each one the project has no file for. A
    # project file of that name, enabled or not, is the user's decision and stands in for it.
    own = {_file_rule_name(f) for f in files}
    rules += _load_rule_files([os.path.join(GUARDS_DIR, g + '.md') for g in GUARDS if g not in own], event, None)
    if guards_only:
        rules = [r for r in rules if r.name in GUARDS]
    return rules


GUARDS = ('sdlc-dangerous-rm', 'sdlc-force-push-main', 'sdlc-secret-values', 'sdlc-secret-values-bash', 'sdlc-destructive-data')
GUARDS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'templates', 'project', 'hookify')


def _file_rule_name(path: str) -> str:
    """The rule a file holds, by its file name: `hookify.<name>.local.md` or `hookify/<name>.md`."""
    base = os.path.basename(path)
    if base.startswith('hookify.') and base.endswith('.local.md'):
        return base[len('hookify.'):-len('.local.md')]
    return base[:-len('.md')]


def _load_rule_files(files: List[str], event: Optional[str], problems: Optional[List[str]]) -> List[Rule]:
    rules = []

    for file_path in files:
        try:
            rule = load_rule_file(file_path)
            if not rule:
                if problems is not None:
                    problems.append(f"{os.path.basename(file_path)}: no valid frontmatter, so it is ignored")
                continue

            if problems is not None and rule.enabled:
                problems.extend(f"{os.path.basename(file_path)}: {p}" for p in rule_problems(rule))

            # Filter by event if specified
            if event:
                if rule.event != 'all' and rule.event != event:
                    continue

            # Only include enabled rules
            if rule.enabled:
                rules.append(rule)

        except (IOError, OSError, PermissionError) as e:
            # File I/O errors - log and continue
            print(f"Warning: Failed to read {file_path}: {e}", file=sys.stderr)
            continue
        except (ValueError, KeyError, AttributeError, TypeError) as e:
            # Parsing errors - log and continue
            print(f"Warning: Failed to parse {file_path}: {e}", file=sys.stderr)
            continue
        except Exception as e:
            # Unexpected errors - log with type details
            print(f"Warning: Unexpected error loading {file_path} ({type(e).__name__}): {e}", file=sys.stderr)
            continue

    return rules


def load_rule_file(file_path: str) -> Optional[Rule]:
    """Load a single rule file.

    Returns:
        Rule object or None if file is invalid.
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        frontmatter, message = extract_frontmatter(content)

        if not frontmatter:
            print(f"Warning: {file_path} missing YAML frontmatter (must start with ---)", file=sys.stderr)
            return None

        rule = Rule.from_dict(frontmatter, message)
        return rule

    except (IOError, OSError, PermissionError) as e:
        print(f"Error: Cannot read {file_path}: {e}", file=sys.stderr)
        return None
    except (ValueError, KeyError, AttributeError, TypeError) as e:
        print(f"Error: Malformed rule file {file_path}: {e}", file=sys.stderr)
        return None
    except UnicodeDecodeError as e:
        print(f"Error: Invalid encoding in {file_path}: {e}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"Error: Unexpected error parsing {file_path} ({type(e).__name__}): {e}", file=sys.stderr)
        return None


# For testing
if __name__ == '__main__':
    import sys

    # Test frontmatter parsing
    test_content = """---
name: test-rule
enabled: true
event: bash
pattern: "rm -rf"
---

⚠️ Dangerous command detected!
"""

    fm, msg = extract_frontmatter(test_content)
    print("Frontmatter:", fm)
    print("Message:", msg)

    rule = Rule.from_dict(fm, msg)
    print("Rule:", rule)
