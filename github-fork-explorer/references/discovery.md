# Initial discovery

1. Resolve the input to `owner/repo`. Confirm the objective when it would
   materially change the study. For adoption, identify the receiving project
   and branch for the written assessment.
2. Check `gh auth status --hostname github.com` and, for large networks,
   `gh api rate_limit --jq .rate.remaining`. Use the user's existing
   account and repository access. Run the capture in a writable directory
   with room for full Git objects. The bare repository fetches branch heads,
   without checking out code or fetching submodules.
3. Run `discover`. GitHub's detailed repository response supplies `parent`
   and `source`. The collector starts with the focus and its parent chain,
   then walks paginated fork lists from the canonical root and known seed
   repositories. It keys by GitHub ID so the same fork returned at multiple
   levels is studied once. Fork-list membership alone does not prove an
   immediate parent. Metadata that cannot be read leaves a coverage gap.
4. Inspect `snapshot.json` and the HTML coverage section. The default bounds
   are 60 discovered repositories and 400 uncached comparisons per run.
   Required seeds, parent chains, and previously known entries can take
   precedence over the repository limit. For a large network, use bounds
   appropriate to the task, report omitted coverage, and raise
   `--max-repos` or `--max-comparisons` when a broader study is warranted.
   Use `discover` again to add repository coverage and `refresh` to continue
   branch comparisons. Successful SHA-pair comparisons are reused.
5. Look for related projects alongside the official network. Follow named
   successor links in READMEs and release notes, cross-referenced issues and
   PR heads, distinctive project or package names, and exact historic
   commits. A limited search across these leads is the default. For
   uncertain leads, inspect code, author attribution, package manifests,
   or a common Git ancestor. Record the evidence before adding a lead.
6. Add verified related repositories to `watch.json` and rerun discovery.
   The relationship label and evidence link appear in the report.
   A mirror, detached descendant, port, or rewrite may be worth studying
   alongside the official family. State the relationship and confidence
   in the written assessment and leave GitHub's parent field independent.

```json
{
  "example-owner/example-successor": {
    "relationship": "Detached descendant · confirmed by maintainer",
    "evidence": "https://github.com/example-owner/example-successor/issues/4"
  }
}
```

The collector recursively follows official forks of watched repositories as
well. `refresh` does not read new watch entries. If a lead is unverified,
cite it in the write-up as a lead and describe what evidence is missing.

## Coverage and failure handling

- GitHub returns what the authenticated caller can see. A missing or
  inaccessible repository, empty branch inventory, deleted remote, rate
  limit, and a repository with no forks are different situations.
- A 404 on repository details after a fork appears in the list is an
  unresolved listing. Retain that distinction in the findings.
- On rate limiting, use the reset information or continue from the partial
  snapshot after the limit resets. On repeated access failure, report the
  affected repo. Use one capture at a time per output directory.
- Repo activity timestamps, stars, and counts are context. Inspect the actual
  ref tips, changed paths, and verified patches to determine substantive work.
- Treat an output directory for private repositories as private. The report
  embeds commit subjects, paths, and any curated notes in its HTML.

See [GitHub fork endpoints](https://docs.github.com/en/rest/repos/forks),
[repository metadata](https://docs.github.com/en/rest/repos/repos#get-a-repository),
and [GitHub CLI pagination](https://cli.github.com/manual/gh_api).
