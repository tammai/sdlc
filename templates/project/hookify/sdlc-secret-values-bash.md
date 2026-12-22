---
name: sdlc-secret-values-bash
enabled: true
event: bash
action: block
conditions:
  - field: command
    operator: regex_match
    pattern: (sk-ant-[a-z0-9_-]{20,}|sk-proj-[a-z0-9_-]{20,}|sk-[a-z0-9]{32,}|gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{30,}|[rs]k_(?:live|test)_[a-z0-9]{20,}|AIza[0-9a-z_-]{35}|AKIA[0-9A-Z]{16}|xox[baprs]-[a-z0-9-]{10,}|-{5}BEGIN [A-Z ]*PRIVATE KEY|whsec_[a-z0-9]{24,}|\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?|mssql|sqlserver)(?:\+\w+)?://[^\s:/@'\"`]*:(?!\$|\{|<|%|\[|\*|x{3,}|\.{3}|your|my|some|example|dummy|fake|test|placeholder|changeme|redacted|django-insecure|pass(?:word|wd)?\b|secret\b|postgres\b|root\b|admin\b|user\b|pw\b)[^\s@'\"`/]{8,}@(?!(?:localhost|127\.0\.0\.1|0\.0\.0\.0|db|host|host\.docker\.internal)(?:[:/?\s'\"`]|$))|\beyJ[a-z0-9_-]{15,}\.(?![a-z0-9_-]*(?-i:InJvbGUiOiJhbm9uI|Jyb2xlIjoiYW5vbi|icm9sZSI6ImFub24i))eyJ[a-z0-9_-]{15,}\.[a-z0-9_-]{20,}|aws_?secret_?(?:access_?)?key[\"']?\s*[=:]\s*[\"']?[a-z0-9/+]{40}(?![a-z0-9/+])|(?-i:\b[A-Z][A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|PRIVATE_KEY|ACCESS_KEY)[A-Z0-9_]*(?<!_ID))\s*[=:]\s*[\"']?(?!\$|\{|<|%|\[|\*|x{3,}|\.{3}|your|my|some|example|dummy|fake|test|placeholder|changeme|redacted|django-insecure|pass(?:word|wd)?\b|secret\b|postgres\b|root\b|admin\b|user\b|pw\b)(?=[a-z0-9/+_.-]*[0-9])(?=[a-z0-9/+_.-]*[a-z])[a-z0-9/+_.-]{24,}(?![a-z0-9/+_.-]))
---

**Blocked: this command contains what looks like a real secret** (API key, token, password or private key), which would land in shell history and logs. Read it from an environment variable or the secret manager instead.
