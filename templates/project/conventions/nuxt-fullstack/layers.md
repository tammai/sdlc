---
paths:
  - "app/**"
  - "server/**"
  - "shared/**"
  - "nuxt.config.ts"
---
# Nuxt full-stack: layers

A Nuxt 4 app that renders on the server and serves its own API from Nitro routes in `server/api/`.

- Nuxt 4 layout: UI in `app/`, Nitro routes and server code in `server/`, code both use in `shared/`
  (auto-imported). No Nuxt 3 root-level `pages/` or `components/`.
- One read path per endpoint: `useAsyncData`/`useFetch` for data the route needs for its first paint, Pinia Colada
  `useQuery` for cached or interactive data, `useMutation` for writes. A composable in `app/composables/` owns each
  endpoint; pages and components never call `$fetch` or `useQuery` directly.
- Keys go from general to specific (`["orders"]`, `["orders", id]`); a mutation invalidates every key whose data
  it changes.
- A route handler validates its input with Zod (`readValidatedBody`, `getValidatedQuery`,
  `getValidatedRouterParams`), calls one function in `server/services/` and returns its result. Business rules live
  in the service, never in the handler.
- Platform bindings (database, storage, secrets) come from the request (`event.context.cloudflare.env` on Workers,
  `useRuntimeConfig(event)` elsewhere): no module-level database, auth or storage client, and no `process.env` in
  app code.
- Browser-only code is guarded with `import.meta.client`, `onMounted` or a `.client.ts` plugin; server-only code
  stays in `server/` and is never imported from `app/`.
- Pinia stores hold UI state only; server data is never copied into one. `runtimeConfig.public` holds public values
  only, and user content is never rendered with `v-html`.
- Route middleware that sends a signed-out user to the sign-in page is user experience only: each server route
  checks the session itself.
