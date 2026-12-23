---
name: sdlc-destructive-data
enabled: true
event: bash
action: ask
conditions:
  - field: command
    operator: regex_match
    pattern: (?:^|[;&|(]|\n)\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*(?:sudo\s+)?(?:(?:npx|bunx|pnpx)\s+|(?:pnpm|yarn|bun)\s+(?:exec\s+|dlx\s+|run\s+)?|(?:docker|podman)(?:\s+compose)?\s+exec\s+[^;&|\n]*?\s|bundle\s+exec\s+|php\s+)?(?:(?:psql|mysql|mariadb|sqlite3|mongosh|mongo|clickhouse-client|sqlcmd|turso|wrangler\s+d1\s+execute)\b[^;&|\n]*\b(?:drop\s+(?:database|schema|table)|truncate\s+(?:table\s+)?\w|dropDatabase\s*\()|(?:redis|valkey)-cli\b[^;&|\n]*\bflush(?:all|db)\b|dropdb\b|prisma\s+migrate\s+reset\b|prisma\s+db\s+push\b[^;&|\n]*\s--force-reset|supabase\s+db\s+reset\b|(?:rake|rails)\s+db:(?:drop|reset|purge)\b|artisan\s+(?:migrate:fresh|migrate:reset|db:wipe)\b|drizzle-kit\s+drop\b|aws\s+[^;&|\n]*\s(?:delete-[a-z-]+|terminate-instances|rb)\b|aws\s+s3\s+rm\b[^;&|\n]*\s--recursive|(?:gcloud|az|doctl|oci)\b[^;&|\n]*\s(?:delete|destroy|purge)\b|kubectl\s+delete\b|helm\s+(?:uninstall|delete)\b|(?:terraform|tofu|pulumi|cdk)\s+(?:-\S+\s+)*destroy\b|wrangler\b[^;&|\n]*\s(?:delete|destroy)\b|vercel\s+(?:rm|remove)\b|fly(?:ctl)?\s+(?:apps\s+)?destroy\b|heroku\s+apps:destroy\b|supabase\s+projects\s+delete\b|firebase\s+[^;&|\n]*:delete\b|gh\s+repo\s+delete\b|docker\s+(?:system|volume)\s+prune\b|docker\s+volume\s+rm\b|docker\s+compose\s+down\b[^;&|\n]*\s(?:-v|--volumes)\b)
---

**Asks first: this command destroys data that can't be brought back** (a database, a cloud resource or a volume). Approve it only if you asked for exactly this, on this target.
