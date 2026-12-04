# Assess changes worth adopting

## Read the comparisons correctly

- **GitHub lineage** links a repository to the parent GitHub records.
- **Comparison reference** uses the same-name branch of the direct parent
  when present. A repo-specific branch is compared to its own repository's
  default branch (usually `main`). If the fork's default branch has no
  same-name parent branch, compare it to the parent's default. A root
  default branch has no reference. The report shows the selected reference
  beside each row.
  When chronology matters, compare plausible sibling and upstream branches.
  Inspect their merge bases and PR targets. Record a likely fork point with
  its SHA and rationale, or state that the available refs cannot resolve it.
- **Adoption assessment** uses the intended target's pinned commit to
  review shortlisted changes. Inspect the target's current code and tests
  for equivalent work. Record this separately in the write-up when it
  changes the recommendation.
- **Ahead / behind** counts are unique commit ancestry on each side. File
  and line totals diff the single merge base to the branch tip. With multiple
  merge bases, the report shows ancestry counts and withholds file totals.
  Binary path counts are separate and rename detection is disabled, so moves
  can count as deletion plus addition. Path and commit lists are previews.
- **Distinct / equivalent** counts are from `git cherry` for non-merge commits.
  Other ahead commits can include merges. Matching patches can reveal
  cherry-picks and rebases. Squashed or edited variants need manual
  verification. A matching historic patch can have been reverted later.
  Distinct patches can include reverts, generated files, or inherited work.

## Triage and verify

1. Group identical tip SHAs. Use the distinct-patch filter as a lead and
   include branches with merge commits, noteworthy behavior, or PR evidence
   as appropriate. Read the latest upstream releases and relevant open and
   merged PRs. Inspect differences before calling a fork maintained.
2. For each recommendation, inspect representative commits, changed files,
   and the receiving implementation at their pinned SHAs. Compare
   `git log BASE..TIP`, `git cherry -v BASE TIP` and
   `git diff MERGE_BASE TIP -- PATH` in `history.git`. Also inspect the
   current target's code for differently implemented or reverted patches.
   A detached rewrite without common history can be assessed independently
   using provenance and source evidence.
3. Explain the behavior, who benefits, the smallest useful slice, its
   interaction with focus code, required tests or dependencies, and likely
   integration effort. Check the actual license at the revision and preserve
   attribution. If reuse rights are unclear, distinguish evaluating the idea
   from copying code. Read local plans only when relevant to the question.
4. Assign a plain-language verdict such as **Adopt**, **Adapt**, **Already
   landed**, **Watch**, or **Skip** with a reason. Give high-value alternatives
   their own comparison when they address the same need. Preserve SHA-pinned
   source links and note unverified behavior.

## Add notes and verify the report

Give every captured repository and branch a one- or two-sentence change
summary. For branches with substantive differences, use the measured reference
and inspect the diff or commits to describe what behavior changed. Distinguish
inherited upstream work from changes authored on the fork. Summarize a
repository's default branch and its notable topic branches without counting
shared work twice. The generated summaries cover identical tips, contained
branches, patch matches, and unavailable data. For unreviewed changes the
report labels its commit-subject preview.

Write `annotations.json` next to `snapshot.json`. Branch keys are
`<GitHub repository ID>:<exact branch name>` from the snapshot. Repository
summaries use the snapshot's `summary_key`. In `change_summaries`, use the
branch's `lineage.sha` as `base_sha` (or `null` for a reference branch).
Adoption notes under `branches` use the focus default's SHA as `base_sha`.
Summaries and adoption notes stay visible while their respective evidence
matches the current snapshot.
Set a numeric `priority` on the few notes that belong in the report's
shortlist. Lower numbers appear first. All current notes are available
through the Reviewed branches filter.
Use the Markdown assessment for broader or custom-target conclusions.

```json
{
  "repositories": {
    "123": {
      "summary_key": "REPOSITORY_SUMMARY_KEY_FROM_SNAPSHOT",
      "summary": "Keeps the upstream default and adds a compatibility topic branch."
    }
  },
  "change_summaries": {
    "123:feature/topic": {
      "sha": "FULL_BRANCH_TIP_SHA",
      "base_sha": "FULL_LINEAGE_BASE_SHA",
      "summary": "Replaces newer widget APIs so the app builds on older GTK releases."
    }
  },
  "branches": {
    "123:feature/topic": {
      "sha": "FULL_BRANCH_TIP_SHA",
      "base_sha": "FULL_ADOPTION_BASE_SHA",
      "priority": 1,
      "verdict": "Adapt",
      "summary": "The change improves behavior X. Keep the focus API and port the test case.",
      "sources": [
        { "label": "Implementation at the captured commit", "url": "https://github.com/owner/repo/commit/FULL_BRANCH_TIP_SHA" }
      ]
    }
  }
}
```

Run `render`, open `index.html` locally, and verify counts, repository
filtering, search, summaries, reference-branch navigation, changed file
counts, commit links, and coverage
warnings. Deliver `assessment.md` with scope and capture time, the best
candidates with pinned evidence, and any uncertainty that affects a
decision. A report can be shared as one HTML file. Keep the source snapshot
and output directory if the research will be refreshed.
