#!/usr/bin/env python3
"""Capture a GitHub fork network and compare branch tips in a bare Git cache."""
import argparse
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
VERSION = 1
CONTEXT = {key: value for key, value in os.environ.items()
           if key not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_NAMESPACE",
                          "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"}}
CONTEXT.update(GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1", GIT_NO_REPLACE_OBJECTS="1")


class CommandError(RuntimeError):
    pass


def run(*args, timeout=120, allowed=(0,)):
    proc = subprocess.run(args, env=CONTEXT, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout)
    if proc.returncode not in allowed:
        message = proc.stderr.decode(errors="replace").strip()
        raise CommandError(message[-800:] or f"{args[0]} exited {proc.returncode}")
    return proc.returncode, proc.stdout.decode("utf-8", errors="replace")


def repo_name(raw):
    if "://" in raw:
        url = urlsplit(raw)
        if url.scheme != "https" or url.netloc.lower() != "github.com":
            raise ValueError("Use a GitHub HTTPS URL or owner/repo.")
        raw = url.path.strip("/")
    name = raw.removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", name):
        raise ValueError(f"Expected owner/repo, got {raw!r}.")
    if name.split("/")[1] in {".", ".."}:
        raise ValueError("Invalid repository name.")
    return name


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write(path, content):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    temporary.replace(path)


def write_json(path, data):
    write(path, json.dumps(data, ensure_ascii=True, indent=2) + "\n")


@contextmanager
def output_lock(directory):
    lock = directory / ".capture.lock"
    try:
        with lock.open("x", encoding="utf-8") as handle:
            handle.write(f"{os.getpid()}\n")
    except FileExistsError as exc:
        raise CommandError(f"Capture already locked: {lock}. Check the recorded PID.") from exc
    try:
        yield
    finally:
        lock.unlink()


def api(endpoint):
    _, result = run("gh", "api", "--hostname", "github.com", endpoint)
    return json.loads(result)


def fork_list(name):
    page = 1
    while True:
        batch = api(f"repos/{name}/forks?per_page=100&page={page}")
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def discover(seed, watched, limit):
    by_id, errors, traversed = {}, [], set()
    lookup = {}

    def get(name):
        if name.lower() not in lookup:
            value = api(f"repos/{repo_name(name)}")
            lookup[name.lower()] = value
            lookup[value["full_name"].lower()] = value
        return lookup[name.lower()]

    selected = get(seed)
    root = (selected.get("source") or selected)["full_name"]
    queue = deque()

    def remember_chain(value):
        chain = set()
        while value["id"] not in chain:
            key = str(value["id"])
            parent = value.get("parent")
            source = value.get("source")
            by_id[key] = {
                "id": key, "name": repo_name(value["full_name"]),
                "parent": str(parent["id"]) if parent else None,
                "parent_name": parent["full_name"] if parent else None,
                "source": source["full_name"] if source else None,
                "fork": value["fork"], "private": value["private"],
                "description": value["description"], "stars": value["stargazers_count"],
                "forks": value["forks_count"], "pushed_at": value["pushed_at"],
                "default": value["default_branch"], "archived": value["archived"],
            }
            queue.append(key)
            if parent is None or str(parent["id"]) in by_id:
                break
            chain.add(value["id"])
            try:
                value = get(parent["full_name"])
            except (CommandError, subprocess.TimeoutExpired) as exc:
                errors.append(f"Parent metadata for {parent['full_name']}: {exc}")
                break

    remember_chain(selected)
    try:
        remember_chain(get(root))
    except (CommandError, subprocess.TimeoutExpired) as exc:
        errors.append(f"Network root {root}: {exc}")
    for name, evidence in watched.items():
        try:
            value = get(name)
            remember_chain(value)
            by_id[str(value["id"])]["watch"] = evidence
        except (CommandError, subprocess.TimeoutExpired) as exc:
            errors.append(f"Watched repository {name}: {exc}")

    while queue:
        key = queue.popleft()
        if key in traversed:
            continue
        traversed.add(key)
        repo = by_id[key]
        if repo["forks"] == 0:
            continue
        try:
            for item in fork_list(repo["name"]):
                if str(item["id"]) in by_id:
                    continue
                if len(by_id) >= limit:
                    errors.append(f"Repository limit ({limit}) reached while listing {repo['name']}.")
                    return root, by_id, errors
                try:
                    remember_chain(get(item["full_name"]))
                except (CommandError, subprocess.TimeoutExpired) as exc:
                    errors.append(f"Fork metadata for {item['full_name']}: {exc}")
                    if "rate limit" in str(exc).lower():
                        return root, by_id, errors
                    remember_chain(item)
        except (CommandError, subprocess.TimeoutExpired) as exc:
            errors.append(f"Fork discovery under {repo['name']}: {exc}")
            if "rate limit" in str(exc).lower():
                break
    return root, by_id, errors


class History:
    def __init__(self, path):
        self.path = path
        if not (path / "HEAD").is_file():
            run("git", "init", "--bare", str(path))

    def git(self, *args, **kwargs):
        return run("git", "--git-dir", str(self.path), "-c", "gc.auto=0",
                   "-c", "core.hooksPath=/dev/null", *args, **kwargs)

    def branches(self, repo):
        prefix = f"refs/fork-explorer/{repo['id']}/"
        url = f"https://github.com/{repo['name']}.git"
        auth = ("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential") if repo["private"] else ()
        _, advertised = self.git(*auth, "ls-remote", "--symref", url, "HEAD")
        default = re.search(r"^ref: refs/heads/(.+)\tHEAD$", advertised, re.M)
        default_name = default[1] if default else repo["default"]
        self.git(*auth, "fetch", "--quiet", "--atomic", "--prune", "--no-tags",
                 "--no-recurse-submodules", url, f"+refs/heads/*:{prefix}*", timeout=180)
        fmt = "%(refname)%00%(objectname)%00%(committerdate:iso-strict)%00%(subject)"
        _, refs = self.git("for-each-ref", f"--format={fmt}", prefix)
        branches = {}
        for line in refs.split("\n"):
            if line:
                ref, sha, date, subject = line.split("\0", 3)
                name = ref.removeprefix(prefix)
                branches[name] = {"sha": sha, "date": date, "subject": subject}
        return default_name, branches

    def compare(self, base, tip):
        status, result = self.git("merge-base", "--all", base, tip, allowed=(0, 1))
        if status == 1:
            return {"status": "unrelated"}
        merge_bases = result.splitlines()
        _, divergence = self.git("rev-list", "--left-right", "--count", f"{base}...{tip}")
        behind, ahead = map(int, divergence.split())
        _, cherry = self.git("cherry", base, tip)
        equivalent = sum(line.startswith("- ") for line in cherry.splitlines())
        distinct = sum(line.startswith("+ ") for line in cherry.splitlines())
        status = ("identical" if base == tip else "contained" if not ahead else
                  "patch-equivalent" if ahead == equivalent else "ahead" if not behind else "diverged")
        canonical = {"status": status, "ahead": ahead, "behind": behind,
                     "equivalent": equivalent, "distinct": distinct,
                     "other_commits": ahead - equivalent - distinct, "merge_bases": merge_bases}
        if len(merge_bases) != 1:
            return canonical
        canonical["files"] = 0
        canonical["additions"] = 0
        canonical["deletions"] = 0
        canonical["binary_files"] = 0
        canonical["paths"] = []
        canonical["file_stats"] = []
        _, numstat = self.git("diff", "--no-renames", "--no-ext-diff", "--no-textconv",
                              "--numstat", "-z", merge_bases[0], tip, "--")
        for row in filter(None, numstat.split("\0")):
            additions, deletions, path = row.split("\t", 2)
            canonical["files"] += 1
            if len(canonical["paths"]) < 40:
                canonical["paths"].append(path)
                canonical["file_stats"].append({
                    "path": path,
                    "additions": None if additions == "-" else int(additions),
                    "deletions": None if deletions == "-" else int(deletions),
                })
            if additions == "-":
                canonical["binary_files"] += 1
            else:
                canonical["additions"] += int(additions)
                canonical["deletions"] += int(deletions)
        _, log = self.git("log", "--topo-order", "-n", "16", "--format=%H%x00%s",
                          f"{base}..{tip}", "--")
        canonical["commits"] = [line.split("\0", 1) for line in log.split("\n") if line]
        return canonical


def probe_repos(history, repos, previous):
    rows, errors = {}, []
    for key, original in repos.items():
        repo = dict(original)
        try:
            repo["default"], repo["branches"] = history.branches(repo)
            repo["refs_state"] = "current"
        except (CommandError, subprocess.TimeoutExpired) as exc:
            repo["branches"] = previous.get(key, {}).get("branches", {})
            prior_state = previous.get(key, {}).get("refs_state")
            repo["refs_state"] = "stale" if prior_state in {"current", "stale"} else "unavailable"
            errors.append(f"Branches of {repo['name']}: {exc}")
        rows[key] = repo
    return rows, errors


def comparison_base(repo, branch, repos):
    parent = repos.get(repo["parent"])
    if parent and branch in parent["branches"]:
        return parent, branch, "parent counterpart"
    if branch != repo["default"]:
        return repo, repo["default"], "repository default"
    if parent:
        return parent, parent["default"], "parent default"
    return None


def analyze(history, repos, cache, limit):
    rows, errors = [], []
    attempted = 0
    skipped = 0

    def compare(candidate, head):
        nonlocal attempted, skipped
        if candidate is None:
            return None
        repo, branch, basis = candidate
        ref = repo["branches"].get(branch)
        info = {"repo": repo["name"], "branch": branch, "basis": basis}
        if not ref or repo["refs_state"] != "current":
            return dict(info, status="base unavailable")
        base = ref["sha"]
        info["sha"] = base
        key = f"{base}:{head}"
        cached = cache.get(key, {})
        if not cached or ("files" in cached and "file_stats" not in cached):
            if attempted >= limit:
                skipped += 1
                return dict(info, status="comparison limit")
            attempted += 1
            try:
                cache[key] = history.compare(base, head)
            except (CommandError, subprocess.TimeoutExpired) as exc:
                errors.append(f"Comparing {base[:12]} to {head[:12]}: {exc}")
                return dict(info, status="comparison failed")
        return dict(info, **cache[key])

    for repo in repos.values():
        ordered = sorted(repo["branches"], key=lambda name: (name != repo["default"], name.casefold()))
        for name in ordered:
            tip = repo["branches"][name]
            row = dict(tip, repo=repo["name"], repo_id=repo["id"], name=name,
                       default=name == repo["default"], refs_state=repo["refs_state"])
            if repo["refs_state"] == "current":
                row["lineage"] = compare(comparison_base(repo, name, repos), tip["sha"])
            row["change_summary"] = describe_branch(row)
            rows.append(row)
    if skipped:
        errors.append(f"Comparison limit ({limit}) left {skipped} branch/base pairs unmeasured.")
    return rows, errors


def describe_branch(row):
    if row["refs_state"] != "current":
        return "Current changes could not be verified because the branch refs were unavailable."
    metric = row.get("lineage")
    if not metric:
        return ("Network reference branch." if row["default"] else
                "No comparison reference was available.")
    status = metric["status"]
    if status == "identical":
        return "Same tip as the reference."
    if status == "contained":
        return "No unique commits. The reference already contains this branch."
    if status == "patch-equivalent":
        return "All ahead commits have equivalent patches in the reference."
    if status == "unrelated":
        return "No common Git ancestor with the reference."
    if "ahead" not in metric:
        return f"Changes could not be measured ({status})."
    subjects = list(dict.fromkeys(subject for _, subject in metric.get("commits", []) if subject))
    if subjects:
        return "Commit subjects: " + "; ".join(subject[:115] for subject in subjects[:2])
    return f"{metric['ahead']} ahead by ancestry. No commit preview was available."


def summarize_repositories(repos, branches):
    by_repo = {key: [] for key in repos}
    for branch in branches:
        by_repo[branch["repo_id"]].append(branch)
    for key, repo in repos.items():
        rows = by_repo[key]
        default = next((row for row in rows if row["default"]), None)
        changed = [row for row in rows if not row["default"] and
                   (row.get("lineage") or {}).get("status") in {"ahead", "diverged"}]
        if repo["refs_state"] != "current":
            summary = "Repository changes could not be verified because current refs were unavailable."
        elif not rows:
            summary = "No branch tips were returned."
        else:
            summary = f"Default branch: {default['change_summary']}" if default else "Default branch was unavailable."
            if changed:
                names = ", ".join(row["name"] for row in changed[:3])
                summary += f" Topic branches with unique history ({len(changed)}): {names}."
        refs = [(row["name"], row["sha"], (row.get("lineage") or {}).get("sha")) for row in rows]
        digest = hashlib.sha256(json.dumps([repo["refs_state"], refs]).encode()).hexdigest()
        repo.update(change_summary=summary, summary_key=digest)


def changes(old, current):
    before = old.get("repos", {})
    events = []
    for key, repo in current.items():
        if key not in before:
            events.append({"kind": "Repository discovered", "repo": repo["name"]})
        if repo["refs_state"] != "current":
            continue
        prior = before.get(key, {})
        if prior.get("name", repo["name"]) != repo["name"]:
            events.append({"kind": "Repository renamed", "repo": repo["name"], "previous": prior["name"]})
        if prior.get("default", repo["default"]) != repo["default"]:
            events.append({"kind": "Default branch changed", "repo": repo["name"],
                           "previous": prior["default"], "branch": repo["default"]})
        old_refs, new_refs = prior.get("branches", {}), repo["branches"]
        for name in sorted(old_refs.keys() | new_refs.keys()):
            old_sha = old_refs.get(name, {}).get("sha")
            new_sha = new_refs.get(name, {}).get("sha")
            if old_sha == new_sha:
                continue
            kind = "Branch added" if old_sha is None else "Branch removed" if new_sha is None else "Tip changed"
            events.append({"kind": kind, "repo": repo["name"], "branch": name,
                           "old_sha": old_sha, "new_sha": new_sha})
    return events


def render(directory, snapshot):
    notes = read(directory / "annotations.json", {})
    payload = json.dumps(dict(snapshot, annotations=notes), ensure_ascii=True)
    payload = payload.replace("<", "\\u003c")
    template = (ROOT / "assets" / "report.html").read_text(encoding="utf-8")
    write(directory / "index.html", template.replace("<!-- SNAPSHOT -->", payload, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("discover", "refresh", "render"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--repo", type=repo_name)
    parser.add_argument("--max-repos", type=int, default=60)
    parser.add_argument("--max-comparisons", type=int, default=400)
    args = parser.parse_args()
    if min(args.max_repos, args.max_comparisons) <= 0:
        parser.error("Limits must be positive.")
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    with output_lock(directory):
        return capture(args, directory, parser)


def capture(args, directory, parser):
    file = directory / "snapshot.json"
    old = read(file, {})
    if old and old.get("version") != VERSION:
        parser.error("Unsupported snapshot version.")
    if args.mode != "discover" and not old:
        parser.error("Run discover before refreshing or rendering.")
    if args.mode == "render":
        render(directory, old)
        return 0
    if args.mode == "refresh" and args.repo:
        parser.error("--repo is only used with discover.")
    previous = old.get("repos", {})
    root, focus = old.get("root"), old.get("focus")
    discovery_errors = old.get("discovery_errors", [])
    discovered_at = old.get("discovered_at")
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if args.mode == "discover":
        seed = args.repo or (previous[focus]["name"] if focus else None)
        if seed is None:
            parser.error("Pass --repo on initial discovery.")
        watched = read(directory / "watch.json", {})
        if not isinstance(watched, dict) or any(
            not isinstance(value, dict) or not value.get("evidence") or not value.get("relationship")
            for value in watched.values()
        ):
            parser.error("watch.json maps owner/repo to relationship and evidence.")
        root, repos, discovery_errors = discover(seed, watched, args.max_repos)
        if focus:
            if focus not in repos:
                parser.error("Use a new output directory for a different focus repository.")
            if args.repo and args.repo.lower() not in {previous[focus]["name"].lower(), repos[focus]["name"].lower()}:
                parser.error("Use a new output directory for a different focus repository.")
        else:
            # Discovery inserts the requested repository before walking its ancestry.
            focus = next(iter(repos))
        discovered_at = timestamp
        for key in previous.keys() - repos.keys():
            repos[key] = dict(previous[key], discovery_state="not rediscovered")
    else:
        repos = previous
    history = History(directory / "history.git")
    repos, errors = probe_repos(history, repos, previous)
    cache_path = directory / "comparisons.json"
    cache = read(cache_path, {})
    branches, comparison_errors = analyze(history, repos, cache, args.max_comparisons)
    summarize_repositories(repos, branches)
    snapshot = dict(version=VERSION, focus=focus, root=root, repos=repos, branches=branches,
                    discovered_at=discovered_at, captured_at=timestamp, mode=args.mode,
                    discovery_errors=discovery_errors, errors=errors + comparison_errors,
                    changes=changes(old, repos) if old else [])
    write_json(cache_path, cache)
    write_json(file, snapshot)
    render(directory, snapshot)
    print(f"{len(repos)} repositories, {len(branches)} branches · {directory / 'index.html'}")
    for error in discovery_errors + snapshot["errors"]:
        print(error, file=sys.stderr)
    return 2 if discovery_errors or snapshot["errors"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, CommandError, subprocess.TimeoutExpired) as exc:
        sys.exit(str(exc))
