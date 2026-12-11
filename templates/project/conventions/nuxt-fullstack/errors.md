---
paths:
  - "server/**"
  - "app/composables/**"
  - "app/error.vue"
---
# Nuxt full-stack: errors (Nitro, h3, ofetch)

- A server error is `createError({ statusCode, statusMessage, data: { code } })`: a typed `code` the client
  branches on, beside a message it can show. A validation 400 names the fields that failed and never echoes the
  input back.
- On the client, ofetch's `error.statusMessage` is the HTTP reason phrase (`Conflict`, or empty over HTTP/2), not
  yours: read `error.data.statusMessage` and `error.data.data.code` from the body first.
- Nitro's and Nuxt's error handlers replace headers a middleware set (`X-Frame-Options`, the Content Security
  Policy), which breaks an app embedded in an iframe host such as Teams. Set those headers again for error
  responses, and test the real error path in an h3 app rather than a stubbed `setResponseHeader`.
- h3 1.x `readBody` and `readMultipartFormData` read the whole body into memory before the handler sees it. A
  route that takes uploads refuses a request with no `Content-Length` (411) or one over the cap (413) before reading,
  and the cap counts the multipart framing, not only the file.
