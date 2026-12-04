---
name: github-fork-explorer
description: Investigate a GitHub project's fork genealogy, upstream lineage, and branch divergence. Use to discover maintained forks and detached descendants, find changes worth adopting, generate an interactive HTML report, or refresh a previous fork study.
---

# GitHub Fork Explorer

Produce a reproducible network snapshot and an evidence-led shortlist. The
requested repository is the **focus**, even when GitHub identifies a different
network root. Default to finding changes worth adopting into the focus's
default branch. If the user gives a target branch or favors choosing a fork
to run, use that objective in the written assessment.

## Run the appropriate workflow

Use Python 3.9+ and Git. Discovery also needs an authenticated GitHub CLI
(`gh`). The generated HTML opens locally in a browser.

Resolve `<skill>` to this skill directory and choose a writable
`<research-dir>`, preferably the project's existing research destination if
it already uses this pipeline. Keep artifacts local unless asked to share
them. Use a new directory for the first run or when migrating an older
research format.

| Request | Command | Procedure |
| --- | --- | --- |
| First study | `python3 <skill>/scripts/explore.py discover <research-dir> --repo OWNER/REPO` | [Discover the network](references/discovery.md) |
| Look for more forks | `python3 <skill>/scripts/explore.py discover <research-dir>` | [Rediscover and refresh](references/refresh.md) |
| Check known forks for new commits or branches | `python3 <skill>/scripts/explore.py refresh <research-dir>` | [Refresh known repositories](references/refresh.md) |
| Apply notes or regenerate the HTML offline | `python3 <skill>/scripts/explore.py render <research-dir>` | [Annotate and deliver](references/assessment.md) |

The capture writes `snapshot.json` and a self-contained `index.html`.
`history.git` and `comparisons.json` are local caches. Keep curated
`annotations.json` and evidence-backed `watch.json` separate. Exit status
`2` means the script wrote a partial capture. Read the coverage, address
recoverable gaps within scope, and state the remaining gaps.

## Assess before recommending

Read [the assessment procedure](references/assessment.md) for branch
triage, patch verification, and the annotation format. Summarize what
changed in every repository and branch. Review the diff for substantive
changes and carry those summaries into the HTML branch explorer. Repository parent,
branch comparison reference, and adoption target answer different questions.
Use all three where relevant. Commit counts and patch equivalence are
signals for selecting diffs to read.

Deliver the HTML, a short written assessment with pinned evidence, and the
snapshot if the user will want to refresh. On a refresh, lead with what
moved, what newly matters, and which earlier findings need revalidation.
Keep code adoption and unrelated project edits outside the research task.
