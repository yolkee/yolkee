# Extensions (MIT)

Everything in this folder is MIT-licensed, so anyone can reuse it. It's the easiest place to contribute:

- `connectors.json`: the apps in Profile → Connections. Each one is a hosted MCP server:
  `id`, `name`, `color`, `auth` (`oauth`, `token`, `none` or `link`), `urls` (https only, tried in order), `what`,
  and `site` (the app's website, for its icon). `token` apps add `token_page`; `link` apps add `help_page`.
  `kind: "travel"` puts an app on the Travel page; `auto: true` (only with `auth: "none"`) connects it for everyone
  at the start. `reads` lists tool names that only read, when their names don't say so (`trivago-…-search`).
- `stores.json`: the shops in Shopping → Stores from the start, `{site, name}`. Each must answer AI assistants
  itself (a Shopify store does at `https://<site>/api/ucp/mcp`, with tools like `search_catalog`); check that
  before adding one. People can remove any of them, and a removed one never comes back.
- `sites.json`: the websites offered in Accounts: `name`, `site` and `login` (the sign-in page, https only).
- `plugins/*.json`: community plugins in Profile → Plugins. One file each: asks and routines, no code, with the
  capabilities they need (`web`, `your-data`, `notify`) shown to people before they add one. Format and limits:
  the top of `yolkee/plugins.py`. A routine without `your-data` runs with the web only.

Tests check every entry (https only, valid ids). A pull request that changes these files is reviewed like any
other: an app here can receive what people ask Yolkee to do with it.
