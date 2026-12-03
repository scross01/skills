---
name: searxngr
description: Search the web through a configured SearXNG instance. Use for source discovery, targeted engine or category searches, and one-shot searches that return JSON for a pipeline.
---

# Searxngr

Use the user's configured SearXNG instance or pass an authorized instance
with `--searxng-url URL`. The instance must enable JSON search output. If
needed, install the reviewed release with
`uv tool install git+https://github.com/scross01/searxngr.git@v0.9.0`
(Python 3.10 or later). Homebrew users can install `scross01/tools/searxngr`.

## Search once

```bash
searxngr --json --np --timeout 15 --retries 1 --query "$SEARCH_QUERY"
```

Use `--query` when passing `--engines` or `--categories` so their multi-value
arguments cannot consume the query. Choose one of those selectors. Categories
take precedence if both are supplied. Use `--list-engines` and
`--list-categories` to discover instance-specific names in text tables.
Use `--site example.com` to add a site operator once, and
`--time-range day|week|month|year` for recency.

Read the underlying pages before citing claims from search results. Use text
mode or refine the query when the first JSON page is insufficient.

## Interpret output and failures

- Capture stdout and stderr separately. `--json` returns an array from one
  server page. `--num` controls text rendering. `--np` also prevents
  interactive prompting when a terminal is attached.
- A successful empty search returns `[]`. A request failure with no usable
  results returns a nonzero status. Healthy engines can return partial
  results while stderr reports failed engines. Confirm stdout parses as a
  JSON array before processing it. v0.9.0 can exit successfully with a text
  diagnostic for invalid time-range or safe-search values, a case fixed on
  [upstream main](https://github.com/scross01/searxngr/tree/958a4ffac0f63585d3eb74ed054d3f1230020d2d).
- The defaults are a 30-second timeout per attempt and two retries, subject
  to config. Retries apply to transient transport errors and HTTP
  500/502/503/504. Use 0–5 retries. For invalid JSON, check the instance's
  `search.formats`. For rate limits or challenges, report the server
  condition. The CLI uses the selected instance throughout the request.

## Configure when needed

CLI options override `$XDG_CONFIG_HOME/searxngr/config.ini` (commonly under
`~/.config` on macOS and Linux), then built-in defaults apply. The
`[searxngr]` section uses `searxng_url`, `result_count`, and, when needed,
`searxng_username` and `searxng_password` for HTTP Basic Auth. Keep credentials
in the user's private config. The CLI reads the server URL from its config
or flag. A shell variable such as `$SEARXNG_URL` must be passed explicitly.

Use `--config` for interactive setup. `--first` and `--lucky` open a URL
through a local handler, so omit them from result-processing pipelines.

See [searxngr v0.9.0](https://github.com/scross01/searxngr/tree/v0.9.0) for
interactive commands and additional filters.
