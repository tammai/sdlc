"""A run's cost and tokens, summed over every transcript segment Claude Code wrote for it.

`claude -p --output-format json` reports `total_cost_usd` and `num_turns` for the last segment only when agents run
(BENCH-07), so cost comes from the transcripts: `<config>/projects/<the run repo's path, each non-alphanumeric
character as '-'>/` holds the main session, `<session>/subagents/*.jsonl` and any other session started there. Each
run has its own repo folder, so every transcript under that folder is the run's.
"""
import json
import os
import re
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(HERE, "prices.json")
TOKEN_FIELDS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")


def load_prices(path=PRICES):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def default_root():
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(base, "projects")


def project_dir(root, cwd):
    return os.path.join(root, re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(cwd)))


def price_for(prices, model):
    """The rate card for a model id: an exact entry, else its family's (opus, sonnet, ...); None when unknown."""
    models = prices.get("models", {})
    if model in models:
        return models[model]
    for family, target in prices.get("families", {}).items():
        if family in (model or "") and target in models:
            return models[target]
    return None


def _segments(root, cwd, session_id):
    d = project_dir(root, cwd)
    if not os.path.isdir(d) and session_id and os.path.isdir(root):
        # Claude Code shortens very long folder names; the session's own file still names the folder
        for name in os.listdir(root):
            if os.path.isfile(os.path.join(root, name, f"{session_id}.jsonl")):
                d = os.path.join(root, name)
                break
    found = []
    if os.path.isdir(d):
        for dirpath, _, files in os.walk(d):
            found.extend(os.path.join(dirpath, f) for f in sorted(files) if f.endswith(".jsonl"))
    return sorted(found)


def _usage(u):
    cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else None
    total_cw = u.get("cache_creation_input_tokens") or 0
    w1 = (cc or {}).get("ephemeral_1h_input_tokens") or 0
    w5 = (cc or {}).get("ephemeral_5m_input_tokens") if cc else None
    if w5 is None:
        w5 = max(total_cw - w1, 0)
    return {"input": u.get("input_tokens") or 0, "output": u.get("output_tokens") or 0,
            "cache_read": u.get("cache_read_input_tokens") or 0, "cache_write_5m": w5, "cache_write_1h": w1}


def _epoch(stamp):
    """Seconds since the epoch of a transcript row's ISO timestamp; None when it has none or can't be read."""
    if not isinstance(stamp, str):
        return None
    try:
        when = datetime.fromisoformat(stamp[:-1] + "+00:00" if stamp.endswith("Z") else stamp)
    except ValueError:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()


def run_cost(root, cwd, session_id, result, prices, since=None):
    """{'cost', 'cost_source', 'by_model', 'segments', 'api_calls', 'unpriced_models', 'result_cost'}.

    `since` (epoch seconds): count only rows written after the attempt started. A run redone in the same folder, or
    a rerun into a deleted run area, finds the earlier attempts' transcripts under the same project folder; a row
    without a readable timestamp is counted.
    """
    result_cost = (result or {}).get("total_cost_usd") if isinstance(result, dict) else None
    files = _segments(root, cwd, session_id)
    messages, used = {}, set()
    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for raw in f:
                    try:
                        row = json.loads(raw)
                    except ValueError:
                        continue
                    if not isinstance(row, dict) or row.get("type") != "assistant":
                        continue
                    when = _epoch(row.get("timestamp")) if since is not None else None
                    if when is not None and when < since:
                        continue
                    msg = row.get("message")
                    if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                        continue
                    key = msg.get("id") or f"{path}:{len(messages)}"
                    used.add(path)
                    messages[key] = (msg.get("model") or "unknown", _usage(msg["usage"]))
        except OSError:
            continue
    if since is not None:
        files = sorted(used)
    if not messages:
        cost = result_cost if isinstance(result_cost, (int, float)) else None
        return {"cost": cost, "cost_source": "result" if cost is not None else "none", "by_model": {},
                "segments": len(files), "api_calls": 0, "unpriced_models": [], "result_cost": result_cost}
    by_model, unpriced = {}, set()
    for model, usage in messages.values():
        m = by_model.setdefault(model, dict({k: 0 for k in TOKEN_FIELDS}, cost=0.0, calls=0))
        m["calls"] += 1
        for k in TOKEN_FIELDS:
            m[k] += usage[k]
        rate = price_for(prices, model)
        if rate is None:
            unpriced.add(model)
            continue
        m["cost"] += sum(usage[k] * float(rate.get(k, 0)) for k in TOKEN_FIELDS) / 1e6
    return {"cost": sum(m["cost"] for m in by_model.values()), "cost_source": "transcripts", "by_model": by_model,
            "segments": len(files), "api_calls": len(messages), "unpriced_models": sorted(unpriced),
            "result_cost": result_cost}
