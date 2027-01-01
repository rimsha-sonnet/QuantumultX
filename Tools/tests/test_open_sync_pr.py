"""Tools/open_sync_pr.sh 的本地隔离测试（临时 git 仓库 + 模拟 gh，绝不访问 GitHub）。

运行：
  python3 -m unittest discover -s Tools/tests -v
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "Tools" / "open_sync_pr.sh"

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path

log = Path(os.environ["FAKE_GH_LOG"])
args = sys.argv[1:]
with log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\\n")

state_file = Path(os.environ["FAKE_GH_STATE"])
open_pr = state_file.read_text(encoding="utf-8").strip()

if args[:2] == ["pr", "list"]:
    out = [{"number": 7, "headRefName": "auto/sync-upstream"}] if open_pr == "yes" else []
    # 模拟 gh --jq 中针对本脚本使用的过滤表达式
    if "--jq" in args:
        jq_expr = args[args.index("--jq") + 1]
        import re
        m = re.search(r'headRefName == \"([^\"]+)\"', jq_expr)
        target = m.group(1) if m else None
        nums = [str(x["number"]) for x in out if x["headRefName"] == target]
        if nums:
            print(nums[0])
    else:
        print(json.dumps(out))
elif args[:2] in (["pr", "create"], ["pr", "edit"], ["pr", "comment"], ["workflow", "run"]):
    print("https://example.invalid/pr/7")
else:
    print("unexpected gh args", args, file=sys.stderr)
    sys.exit(9)
"""


class TestOpenSyncPrScript(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.remote = self.base / "remote.git"
        self.repo = self.base / "repo"
        self.bin_dir = self.base / "bin"
        self.bin_dir.mkdir()

        gh_path = self.bin_dir / "gh"
        gh_path.write_text(FAKE_GH, encoding="utf-8")
        gh_path.chmod(0o755)

        self.log_file = self.base / "gh.log"
        self.log_file.write_text("", encoding="utf-8")
        self.state_file = self.base / "gh_state"
        self.state_file.write_text("no", encoding="utf-8")

        self.env = os.environ.copy()
        self.env.update({
            "PATH": f"{self.bin_dir}:{self.env.get('PATH', '/usr/bin:/bin')}",
            "GH_TOKEN": "test-token",
            "FAKE_GH_LOG": str(self.log_file),
            "FAKE_GH_STATE": str(self.state_file),
            "GIT_AUTHOR_NAME": "test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
        })

        self._git(self.base, "init", "--bare", "-b", "main", str(self.remote))
        self._git(self.base, "clone", str(self.remote), str(self.repo))
        self._git(self.repo, "config", "user.name", "test")
        self._git(self.repo, "config", "user.email", "test@example.invalid")
        self._git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "Rules").mkdir()
        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,a.com,proxy\n", encoding="utf-8")
        (self.repo / "QuanX.conf").write_text("[general]\n", encoding="utf-8")
        self._git(self.repo, "add", ".")
        self._git(self.repo, "commit", "-m", "init")
        self._git(self.repo, "push", "origin", "main")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        env = self.env.copy()
        return subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=cwd, env=env, check=True, capture_output=True, text=True,
        )

    def _run(self, env_overrides: dict | None = None) -> subprocess.CompletedProcess:
        env = self.env.copy()
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(["bash", str(SCRIPT)], cwd=self.repo, env=env, capture_output=True, text=True)

    def _gh_calls(self) -> list[list[str]]:
        return [__import__("json").loads(line) for line in self.log_file.read_text().splitlines() if line.strip()]

    def test_no_rules_change_is_noop(self) -> None:
        (self.repo / "QuanX.conf").write_text("[general]\nfoo = 1\n", encoding="utf-8")
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Rules/ 无变更", r.stdout)
        self.assertEqual(self._gh_calls(), [])
        remote_head = self._git(self.repo, "ls-remote", "origin", "refs/heads/auto/sync-upstream").stdout
        self.assertEqual(remote_head.strip(), "")

    def test_missing_token_aborts(self) -> None:
        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,b.com,proxy\n", encoding="utf-8")
        r = self._run({"GH_TOKEN": ""})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("GH_TOKEN", r.stderr)

    def test_refuses_same_sync_and_base_branch(self) -> None:
        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,b.com,proxy\n", encoding="utf-8")
        r = self._run({"SYNC_BRANCH": "main", "BASE_BRANCH": "main"})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("不能与 BASE_BRANCH 相同", r.stderr)

    def test_creates_new_pr_only_with_rules_changes(self) -> None:
        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,b.com,proxy\n", encoding="utf-8")
        (self.repo / "QuanX.conf").write_text("[general]\nsecret = 1\n", encoding="utf-8")
        (self.repo / "untracked.txt").write_text("secret", encoding="utf-8")

        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)

        # 远端 auto/sync-upstream 存在，但 main 未被动
        refs = self._git(self.repo, "ls-remote", "origin").stdout
        self.assertIn("refs/heads/auto/sync-upstream", refs)
        remote_main = self._git(self.repo, "ls-remote", "origin", "refs/heads/main").stdout.split()[0]
        local_init = self._git(self.repo, "rev-parse", "HEAD~1").stdout.strip()
        self.assertEqual(remote_main, local_init, "main 分支绝不能被脚本推送修改")

        # 提交里只包含 Rules/A.list
        committed_files = self._git(self.repo, "show", "--name-only", "--format=", "HEAD").stdout.split()
        self.assertEqual(committed_files, ["Rules/A.list"])

        # 调用 gh pr create 而不是 edit
        calls = self._gh_calls()
        self.assertTrue(any(c[:2] == ["pr", "create"] for c in calls), calls)
        self.assertTrue(any(c[:2] == ["workflow", "run"] for c in calls), calls)
        self.assertFalse(any(c[:2] == ["pr", "edit"] for c in calls), calls)

    def test_updates_existing_pr_instead_of_creating_duplicate(self) -> None:
        self.state_file.write_text("yes", encoding="utf-8")
        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,c.com,proxy\n", encoding="utf-8")
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = self._gh_calls()
        self.assertTrue(any(c[:2] == ["pr", "edit"] and "7" in c for c in calls), calls)
        self.assertTrue(any(c[:2] == ["pr", "comment"] for c in calls), calls)
        self.assertFalse(any(c[:2] == ["pr", "create"] for c in calls), calls)

    def test_stale_head_aborts_without_pushing(self) -> None:
        # 模拟 origin/main 前进而本地 HEAD 落后
        other = self.base / "other"
        self._git(self.base, "clone", str(self.remote), str(other))
        self._git(other, "config", "user.name", "other")
        self._git(other, "config", "user.email", "other@example.invalid")
        (other / "Rules" / "B.list").write_text("HOST-SUFFIX,b.com,direct\n", encoding="utf-8")
        self._git(other, "add", ".")
        self._git(other, "commit", "-m", "advance main")
        self._git(other, "push", "origin", "main")

        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,new.com,proxy\n", encoding="utf-8")
        r = self._run()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("未基于最新", r.stderr)
        self.assertEqual(self._gh_calls(), [])
        refs = self._git(self.repo, "ls-remote", "origin", "refs/heads/auto/sync-upstream").stdout
        self.assertEqual(refs.strip(), "")

    def test_dry_run_makes_no_commits_or_network_calls(self) -> None:
        (self.repo / "Rules" / "A.list").write_text("HOST-SUFFIX,z.com,proxy\n", encoding="utf-8")
        head_before = self._git(self.repo, "rev-parse", "HEAD").stdout
        r = self._run({"DRY_RUN": "1", "GH_TOKEN": ""})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[DRY_RUN]", r.stdout)
        self.assertEqual(self._git(self.repo, "rev-parse", "HEAD").stdout, head_before)
        self.assertEqual(self._gh_calls(), [])


if __name__ == "__main__":
    unittest.main()
