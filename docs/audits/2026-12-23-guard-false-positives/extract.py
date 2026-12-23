import json, os, sys, hashlib, glob
root = os.path.expanduser('~/.claude/projects')
seen = set(); n = {'bash': 0, 'file': 0}
out = {k: open(k + '.jsonl', 'w') for k in n}
def put(kind, proj, text, path=''):
    if not isinstance(text, str) or not text: return
    h = hashlib.sha1((kind + text).encode('utf-8', 'replace')).digest()
    if h in seen: return
    seen.add(h); n[kind] += 1
    out[kind].write(json.dumps({'p': proj, 'f': path, 't': text}) + '\n')
for fp in glob.glob(root + '/*/*.jsonl') + glob.glob(root + '/*/*/subagents/*.jsonl'):
    proj = fp[len(root) + 1:].split('/')[0]
    try:
        with open(fp, errors='replace') as f:
            for line in f:
                if '"tool_use"' not in line: continue
                try: d = json.loads(line)
                except Exception: continue
                c = (d.get('message') or {}).get('content')
                if not isinstance(c, list): continue
                for b in c:
                    if not isinstance(b, dict) or b.get('type') != 'tool_use': continue
                    i = b.get('input') or {}; t = b.get('name')
                    if t == 'Bash': put('bash', proj, i.get('command'))
                    elif t == 'Write': put('file', proj, i.get('content'), i.get('file_path', ''))
                    elif t == 'Edit': put('file', proj, i.get('new_string'), i.get('file_path', ''))
                    elif t == 'MultiEdit':
                        for e in i.get('edits') or []: put('file', proj, (e or {}).get('new_string'), i.get('file_path', ''))
    except OSError: pass
print(n)
