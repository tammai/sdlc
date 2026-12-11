---
paths:
  - "test/**"
  - "tests/**"
  - "**/*.test.ts"
  - "**/*.spec.ts"
  - "vitest.config.*"
---
# Nuxt full-stack: tests (Vitest)

- Nuxt injects auto-imports (`useQuery`, `$fetch` from `#build/fetch`) as module imports, so `vi.stubGlobal` never
  reaches them: mock the module (`vi.mock('@pinia/colada')`, `vi.mock('#build/fetch')`).
- A test of code that runs through Nuxt (plugins, composables using `useNuxtApp`, components) runs in the `nuxt`
  environment of `@nuxt/test-utils` with `happy-dom`. Without it that path is untested: say so in the change rather
  than claiming coverage.
- Services in `server/services/` are tested directly, without Nuxt; route handlers through a real h3 app or
  `$fetch` from `@nuxt/test-utils/e2e`, error responses included.
- A test against the database uses a local one (on Cloudflare, the D1 simulator; see the platform reference),
  never the deploy configuration's remote resources.
