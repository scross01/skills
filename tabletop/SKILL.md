---
name: tabletop
description: Parse and transform space-aligned CLI tables such as df, docker ps, and ollama list. Use to sort or filter rows, select columns, or export the parsed table as JSON, CSV, TSV, or Markdown.
---

# Tabletop

Pipe the source table into `tabletop` or pass a saved table as a positional
file. Use the source command's native structured output if it already
provides the requested data. If needed, install the reviewed release with
`uv tool install git+https://github.com/scross01/tabletop.git@v0.2.0`.

## Inspect and transform

```bash
df -h | tabletop --json
df -h | tabletop --sort-reverse Used --head 5 --markdown
tabletop --filter 'NAME:^worker-' --columns NAME,STATUS --csv table.txt
```

- Inspect parsed headers and representative rows before relying on a new
  source layout. Field boundaries are inferred. When the source omits the
  header, use `--no-header` to retain the first data row and generate names
  such as `col1`. Select columns by parsed name or 1-based index.
- `--sort` and `--sort-reverse` recognize supported size units and time
  phrases. Inspect the ordering when a column mixes numeric and text values.
- Repeat `--filter 'COL:REGEX'` for multiple conditions. Use
  `--columns LIST` or `--remove LIST` with comma-separated column selectors.
- Transforms run in a fixed order: sort, filter, select, remove, head, tail,
  then unique. For example, `--head 5 --unique NAME` can return fewer than
  five rows. Use separate passes if the requested order differs.
- Use an explicit output format in pipelines. `--json` emits an array of
  objects. `--dkvp` emits key-value pairs. `--stats` reports column statistics.

Some tools change their layout when piped. Automatic parsing of headerless
tab-separated `flatpak list` output is on
[upstream main](https://github.com/scross01/tabletop/commit/1517a61e969ee2a0c2e791c5d88b9fe638874ffe)
after v0.2.0. For tab-separated data on v0.2.0, use a TSV-aware parser if the
inferred columns are unreliable.

See [tabletop v0.2.0](https://github.com/scross01/tabletop/tree/v0.2.0) or
`tabletop --help` for the full option list.
