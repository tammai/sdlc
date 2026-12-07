---
paths:
  - "app/composables/**"
  - "app/plugins/**"
  - "nuxt.config.ts"
---
# Nuxt full-stack: data access with Pinia Colada

- `@pinia/nuxt` comes before `@pinia/colada-nuxt` in `modules`: Colada's plugin depends on Pinia's, and the wrong
  order fails at start with `PINIA_COLADA_C0001`.
- On the server, Nuxt's bare `$fetch` doesn't forward the request's `Cookie`, so a query prefetched during
  server rendering calls an authenticated route as anonymous and the first paint shows the error state. Fetch with
  `useRequestFetch()`, or don't prefetch that query on the server (`enabled: () => !import.meta.server`).
- `refetchOnWindowFocus` and `refetchOnReconnect` default to `true` and retry entries that errored, so a 401 turns
  into a loop of requests. Turn them off on queries that only a user action may retry, and don't retry a 4xx.
- `isPending` stays `false` while a query that errored fetches again: a Try again button shows its loading state
  from `isLoading`.
- A new cached key is added to the invalidations of every mutation that changes its data, in the same change.
