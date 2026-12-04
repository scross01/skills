import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import explore


def repository(identity, name, parent=None, source=None, forks=0):
    info = dict(id=identity, full_name=name, fork=parent is not None, forks_count=forks,
                private=False, description=None, stargazers_count=0, pushed_at=None,
                default_branch="main", archived=False)
    if parent:
        info.update(parent=parent, source=source or parent)
    return info


class CaptureTests(unittest.TestCase):
    def test_summary_key_changes_when_a_comparison_base_moves(self):
        repos = {"1": {"refs_state": "current"}}
        branch = {"repo_id": "1", "name": "main", "default": True, "sha": "tip",
                  "refs_state": "current", "lineage": {"sha": "old", "status": "contained"}}
        branch["change_summary"] = explore.describe_branch(branch)
        self.assertIn("No unique commits", branch["change_summary"])
        explore.summarize_repositories(repos, [branch])
        old_key = repos["1"]["summary_key"]
        branch["lineage"]["sha"] = "new"
        explore.summarize_repositories(repos, [branch])
        self.assertNotEqual(repos["1"]["summary_key"], old_key)

    def test_branch_comparisons_use_parent_counterpart_or_local_default(self):
        root = dict(name="example/root", parent=None, default="trunk",
                    branches={"trunk": {}, "shared": {}})
        fork = dict(name="example/fork", parent="1", default="main",
                    branches={"main": {}, "shared": {}, "feature/topic": {}})
        repos = {"1": root, "2": fork}
        self.assertEqual(explore.comparison_base(fork, "shared", repos),
                         (root, "shared", "parent counterpart"))
        self.assertEqual(explore.comparison_base(fork, "feature/topic", repos),
                         (fork, "main", "repository default"))
        self.assertEqual(explore.comparison_base(fork, "main", repos),
                         (root, "trunk", "parent default"))
        self.assertEqual(explore.comparison_base(root, "shared", repos),
                         (root, "trunk", "repository default"))
        self.assertIsNone(explore.comparison_base(root, "trunk", repos))

    def test_discovery_walks_root_and_deduplicates_without_guessing_parents(self):
        root = repository(1, "example/root", forks=3)
        parent = repository(2, "example/parent", root, forks=1)
        focus = repository(3, "example/focus", parent, root)
        sibling = repository(4, "example/sibling", root)
        missing = dict(repository(5, "hidden/fork"), fork=True)
        objects = {f"repos/{repo['full_name']}": repo for repo in (root, parent, focus, sibling)}
        objects["repos/example/root/forks?per_page=100&page=1"] = [missing, sibling, focus, parent]
        objects["repos/example/parent/forks?per_page=100&page=1"] = [focus]

        def fake_api(endpoint):
            if endpoint == "repos/hidden/fork":
                raise explore.CommandError("Not Found (HTTP 404)")
            return objects[endpoint]

        with patch.object(explore, "api", side_effect=fake_api):
            name, repos, errors = explore.discover(focus["full_name"], {}, 20)
        self.assertEqual(name, root["full_name"])
        self.assertEqual(list(repos), ["3", "2", "1", "5", "4"])
        self.assertEqual(repos["3"]["parent"], "2")
        self.assertIsNone(repos["5"]["parent"])
        self.assertIn("hidden/fork", errors[0])

    def test_pagination_reads_more_only_when_needed(self):
        with patch.object(explore, "api", side_effect=[list(range(100)), [100]]) as api:
            forks = explore.fork_list("example/root")
            self.assertEqual(next(forks), 0)
            self.assertEqual(api.call_count, 1)
            self.assertEqual(list(forks), list(range(1, 101)))
            api.assert_called_with("repos/example/root/forks?per_page=100&page=2")

    def test_failed_refresh_does_not_report_branch_deletions(self):
        old_repo = dict(name="example/fork", default="work",
                        branches={"work": {"sha": "abc"}}, refs_state="current")
        old = dict(repos={"12": old_repo})
        self.assertEqual(explore.changes(old, {"12": dict(old_repo, refs_state="stale")}), [])
        self.assertEqual(explore.changes(old, {"12": dict(old_repo, branches={})})[0]["kind"],
                         "Branch removed")

    def test_render_escapes_script_terminators(self):
        with tempfile.TemporaryDirectory() as path:
            directory = Path(path)
            payload = "</script><script>untrusted()</script>"
            explore.render(directory, {"payload": payload})
            html = (directory / "index.html").read_text()
        embedded = html.split('id="snapshot">', 1)[1].split("</script>", 1)[0]
        self.assertNotIn("<script>", embedded)
        self.assertEqual(json.loads(embedded)["payload"], payload)

    def test_output_lock_serializes_writers(self):
        with tempfile.TemporaryDirectory() as path:
            directory = Path(path)
            with explore.output_lock(directory):
                with self.assertRaises(explore.CommandError):
                    with explore.output_lock(directory):
                        self.fail("Concurrent writer acquired lock")
            self.assertFalse((directory / ".capture.lock").exists())


class GitHistoryTests(unittest.TestCase):
    def test_fetch_slash_branch_prune_and_detect_cherry_pick(self):
        with tempfile.TemporaryDirectory() as path:
            folder = Path(path)
            source = folder / "working"
            explore.run("git", "init", "-b", "main", str(source))

            def git(*args):
                return explore.run("git", "-C", str(source), "-c", "user.name=Fixture",
                                   "-c", "user.email=fixture@example.com",
                                   "-c", "commit.gpgsign=false", *args)[1].strip()

            def commit(name):
                (source / name).write_text(name)
                git("add", name)
                git("commit", "-m", name)
                return git("rev-parse", "HEAD")

            common = commit("common")
            git("switch", "-c", "feature/one")
            feature = commit("feature")
            git("switch", "main")
            commit("upstream")
            git("cherry-pick", feature)
            history = explore.History(folder / "history.git")
            repo = dict(id="1", name="example/repo", private=False, default="main")

            class LocalHistory(explore.History):
                def git(self, *args, **kwargs):
                    return super().git(*(str(source) if value == "https://github.com/example/repo.git"
                                         else value for value in args), **kwargs)

            local = LocalHistory(history.path)
            default, refs = local.branches(repo)
            self.assertEqual(default, "main")
            self.assertEqual(refs["feature/one"]["sha"], feature)
            measured = local.compare(refs["main"]["sha"], feature)
            self.assertEqual(measured["status"], "patch-equivalent")
            self.assertEqual(measured["merge_bases"], [common])
            self.assertEqual(measured["paths"], ["feature"])
            self.assertEqual(measured["file_stats"],
                             [{"path": "feature", "additions": 1, "deletions": 0}])
            git("branch", "-D", "feature/one")
            _, refs = local.branches(repo)
            self.assertEqual(list(refs), ["main"])


if __name__ == "__main__":
    unittest.main()
