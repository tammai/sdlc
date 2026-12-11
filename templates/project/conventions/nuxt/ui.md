---
paths:
  - "app/components/**"
  - "app/pages/**"
  - "app/layouts/**"
  - "app/app.vue"
  - "app/app.config.ts"
  - "app/assets/css/**"
---
# Nuxt: UI with Nuxt UI

`sdlc-ui.md` and the design system hold the general UI rules; this file says how they map onto Nuxt UI.

- The root wraps the app in `<UApp>`, so toasts, tooltips and overlays work.
- Nuxt UI covers buttons, inputs, forms, tables, modals, menus, navigation and layout: look there before writing
  markup. A custom component is composed from Nuxt UI primitives; no second component library.
- Colors are set once in `app/app.config.ts` under `ui.colors` (`primary`, `neutral`), tokens in `main.css`
  (`@import "tailwindcss"; @import "@nuxt/ui";`). Components use the semantic colors (`primary`, `neutral`,
  `success`, `error`) and Tailwind utilities; no scoped CSS overriding Nuxt UI internals.
- Forms are `<UForm>` with a Zod schema (shared with the API where the schemas are shared) and `<UFormField>`
  around every input, which gives it its label.
- Mutations confirm through `useToast()` and disable their trigger while pending. A destructive action confirms in
  a `<UModal>` with the button colored `error`.
- Icons through the `icon` prop or `<UIcon>` (Iconify); no other icon package. With server rendering on an edge
  preset (`cloudflare-module`), `@nuxt/icon`'s `serverBundle: 'auto'` becomes `remote` and calls the Iconify API
  on every render: set `icon: { serverBundle: 'local' }`.
- There's no global variant default: each component's defaults come from `ui.<component>.defaultVariants` in
  `app.config.ts`.
- Fonts declared in `@theme` are self-hosted through the bundled `@nuxt/fonts`; no Google Fonts link.
- A subtle `warning` `<UAlert>` measures about 1.6:1 in light mode: use a subtle `neutral` alert with a warning
  icon, or measure the contrast.
- `<UFileUpload>`'s `accept` drops a file that doesn't match before the model or your validation sees it: handle
  `@reject` so the user hears why.
