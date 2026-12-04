# Refresh existing research

Use the same output directory so the collector can compare against its last
snapshot and reuse Git objects and SHA-keyed measurements.

## Changes in known repositories

Run `python3 <skill>/scripts/explore.py refresh <research-dir>`. This probes
the current default branch and fetches current heads for the known set. It
reports newly observed branches, vanished branches, moved tips, and default
branch changes. Local Git fetch transfers missing objects incrementally.
Pairs whose tip or base SHA changed are recalculated. GitHub metadata and
the discovery timestamp come from the last discovery.

Check whether moved tips are forward or rewritten. In the bare cache,
`git --git-dir=<research-dir>/history.git merge-base --is-ancestor OLD NEW`
exits zero for a forward change, one when the old tip is outside the new
tip's ancestry, and errors when an object is unavailable. For a rewritten
series compare the patches and PR history before counting it as new work.
A branch is marked removed after a successful fresh ref inventory omits it.
A failed fetch retains any prior refs with a stale label.

## Look for new forks

Run `python3 <skill>/scripts/explore.py discover <research-dir>`. This
refreshes GitHub ancestry, walks fork lists again, includes changes to
`watch.json`, then probes refs. A previously known repo that was absent
from discovery stays visible as *not rediscovered*. Investigate rename,
detachment, permissions, or deletion before interpreting its absence.
A GitHub ID with a new name is tracked as a rename.

## Validate the round

- Keep `annotations.json` and `watch.json` as authored files. For old-format
  studies, migrate conclusions with their source SHAs and verify against
  the new capture before calling them current.
- Review changes to the focus default even when a fork tip did not move.
  Adoption annotations are bound to the candidate and focus default SHAs and disappear from
  the current findings when either changes. Reinspect both sides before
  re-stamping them.
- Summarize the new repositories, meaningful ref changes, upstream landings,
  stale conclusions, and scope gaps. Skip a full prose rewrite when only
  routine syncs moved.
- `snapshot.json` stores the latest round and its immediate delta. Copy
  prior snapshots elsewhere when the user asks to retain research history.
  If HTML rendering was interrupted after the snapshot was written, rerun
  `render`. If a killed process left `.capture.lock`, verify the recorded
  PID has stopped before clearing the stale file.
