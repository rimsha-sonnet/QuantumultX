"""Tools 下脚本的离线单元测试（纯标准库，不联网、不修改仓库 Rules/）。

运行：
  python3 -m unittest discover -s Tools/tests -v
"""

from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "Tools"))

import convert_loyalsoldier as loy  # noqa: E402
import sync_rules as sr  # noqa: E402
import validate as vd  # noqa: E402


def write_bm7(base: Path, upstream_name: str, lines: list[str]) -> None:
    d = base / "bm7" / upstream_name
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{upstream_name}.list").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_ls(base: Path, name: str, values: list[str]) -> None:
    d = base / "ls"
    d.mkdir(parents=True, exist_ok=True)
    payload = ["payload:"] + [f"  - '{v}'" for v in values]
    (d / f"{name}.txt").write_text("\n".join(payload) + "\n", encoding="utf-8")


class MiniWorkspace:
    """在临时目录构造最小可同步工作区。"""

    def __init__(self, root: Path):
        self.root = root
        self.rules_dir = root / "Rules"
        self.rules_dir.mkdir(parents=True, exist_ok=True)
        self.sources_toml = root / "sources.toml"
        self.source_dir = root / "upstream"

    def write_sources(self, lists: list[dict], unmanaged: list[str] | None = None) -> None:
        lines = [
            'bm7_base_url = "https://example.invalid/bm7"',
            'ls_base_url = "https://example.invalid/ls"',
            "unmanaged_files = [" + ", ".join(f'"{x}"' for x in (unmanaged or [])) + "]",
            "",
        ]
        for item in lists:
            lines.append("[[list]]")
            for k, v in item.items():
                if isinstance(v, str):
                    lines.append(f'{k} = "{v}"')
                elif isinstance(v, list):
                    lines.append(f"{k} = [" + ", ".join(f'"{x}"' for x in v) + "]")
            lines.append("")
        self.sources_toml.write_text("\n".join(lines), encoding="utf-8")

    def syncer(self) -> sr.RuleSyncer:
        return sr.RuleSyncer(sources_path=self.sources_toml, rules_dir=self.rules_dir)


class TestLoyalsoldierConvert(unittest.TestCase):
    def test_parse_payload_and_types(self) -> None:
        text = "payload:\n  # comment\n  - '+.Example.COM'\n  - DOMAIN,Foo.com\n  - 1.2.3.0/24\n  - IP-CIDR6,2001:db8::/32\n"
        vals = list(loy.parse_payload(text))
        self.assertEqual(vals, ["+.Example.COM", "DOMAIN,Foo.com", "1.2.3.0/24", "IP-CIDR6,2001:db8::/32"])
        self.assertEqual(loy.convert_entry(vals[0], "direct"), "HOST-SUFFIX,Example.COM,direct")
        self.assertEqual(loy.convert_entry(vals[1], "proxy"), "HOST,Foo.com,proxy")
        self.assertEqual(loy.convert_entry(vals[2], "proxy"), "IP-CIDR,1.2.3.0/24,proxy")
        self.assertEqual(loy.convert_entry(vals[3], "proxy"), "IP6-CIDR,2001:db8::/32,proxy")
        self.assertIsNone(loy.convert_entry("PROCESS-NAME,WeChat", "direct"))

    def test_main_requires_out_dir_and_never_touches_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "src"
            src.mkdir()
            (src / "private.txt").write_text("payload:\n  - '+.example.com'\n", encoding="utf-8")

            # 缺 --out-dir 必须报错退出
            with self.assertRaises(SystemExit) as cm:
                with contextlib.redirect_stderr(io.StringIO()):
                    loy.main(["--source-dir", str(src), "--only", "private"])
            self.assertNotEqual(cm.exception.code, 0)

            out_dir = tmp_path / "export"
            self.assertEqual(loy.main(["--source-dir", str(src), "--only", "private", "--out-dir", str(out_dir)]), 0)
            self.assertTrue((out_dir / "private.list").exists())
            self.assertFalse((tmp_path / "Rules").exists())

    def test_empty_source_refuses_to_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "src"
            src.mkdir()
            (src / "private.txt").write_text("# empty\n", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    loy.main(["--source-dir", str(src), "--only", "private", "--out-dir", str(tmp_path / "out")])
            self.assertFalse((tmp_path / "out" / "private.list").exists())


class TestSyncRules(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = MiniWorkspace(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_main(self, extra_args: list[str]) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return sr.main(
                extra_args,
                sources_path=self.ws.sources_toml,
                rules_dir=self.ws.rules_dir,
            )

    def test_prune_subsumed_and_plain_three_columns(self) -> None:
        ip_val = "198.51.100.7/32"
        rules = {
            ("HOST", "a.example.com"),
            ("HOST", "other.org"),
            ("HOST-SUFFIX", "example.com"),
        }
        pruned = sr.prune_subsumed(rules)
        self.assertNotIn(("HOST", "a.example.com"), pruned)
        self.assertIn(("HOST", "other.org"), pruned)
        line = sr.format_rule("IP-CIDR", ip_val, "direct")
        self.assertEqual(line, f"IP-CIDR,{ip_val},direct")
        self.assertNotIn("no-resolve", line)

    def test_sync_extra_exclude_exclude_from_and_idempotency(self) -> None:
        write_bm7(self.ws.source_dir, "Parent", [
            "HOST-SUFFIX,example.com,Parent",
            "HOST-SUFFIX,sub.example.com,Parent",
            "IP-CIDR,1.2.3.0/24,Parent",
        ])
        write_bm7(self.ws.source_dir, "Child", [
            "HOST-SUFFIX,child.com,Child",
            "HOST-SUFFIX,example.com,Child",
        ])
        self.ws.write_sources([
            {"name": "Parent.list", "tag": "Parent", "policy": "direct", "title": "P", "desc": "P", "bm7": "Parent", "ls": [], "exclude": ["HOST-SUFFIX,sub.example.com"], "exclude_from": [], "extra": ["HOST,local.extra.com"]},
            {"name": "Child.list", "tag": "Child", "policy": "proxy", "title": "C", "desc": "C", "bm7": "Child", "ls": [], "exclude": [], "exclude_from": ["Parent.list"], "extra": []},
        ])

        rc = self._run_main(["--source-dir", str(self.ws.source_dir)])
        self.assertEqual(rc, 0)

        p_rules = sr.read_local_rules(self.ws.rules_dir / "Parent.list")
        self.assertIn(("HOST-SUFFIX", "example.com"), p_rules)
        self.assertNotIn(("HOST-SUFFIX", "sub.example.com"), p_rules)  # exclude
        self.assertNotIn(("HOST", "a.example.com"), p_rules)
        self.assertIn(("HOST", "local.extra.com"), p_rules)  # extra

        c_text = (self.ws.rules_dir / "Child.list").read_text(encoding="utf-8")
        self.assertNotIn("example.com,proxy", c_text)  # exclude_from Parent.list
        self.assertIn("HOST-SUFFIX,child.com,proxy", c_text)

        # 第二次 --check 应该无变化（幂等）
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir), "--check"]), 0)
        self.assertEqual(self._run_main(["--only", "Child", "--source-dir", str(self.ws.source_dir)]), 0)

    def test_empty_upstream_aborts_without_touching_files(self) -> None:
        write_bm7(self.ws.source_dir, "Svc", ["HOST-SUFFIX,a.com,Svc", "HOST-SUFFIX,b.com,Svc"])
        self.ws.write_sources([
            {"name": "Svc.list", "tag": "Svc", "policy": "proxy", "title": "S", "desc": "S", "bm7": "Svc", "ls": [], "exclude": [], "exclude_from": [], "extra": ["HOST-SUFFIX,e1.com", "HOST-SUFFIX,e2.com"]},
        ])
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir)]), 0)
        before = (self.ws.rules_dir / "Svc.list").read_bytes()

        # 上游变空但本地 extra 仍有 2 条（占比可能不到 50%），也必须拒绝写入
        write_bm7(self.ws.source_dir, "Svc", ["# nothing"])
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir)]), 2)
        self.assertEqual((self.ws.rules_dir / "Svc.list").read_bytes(), before)

    def test_missing_upstream_aborts_without_touching_files(self) -> None:
        write_bm7(self.ws.source_dir, "Svc", ["HOST-SUFFIX,a.com,Svc"])
        self.ws.write_sources([
            {"name": "Svc.list", "tag": "Svc", "policy": "proxy", "title": "S", "desc": "S", "bm7": "Svc", "ls": [], "exclude": [], "exclude_from": [], "extra": []},
        ])
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir)]), 0)
        before = (self.ws.rules_dir / "Svc.list").read_bytes()
        shutil.rmtree(self.ws.source_dir)
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir)]), 2)
        self.assertEqual((self.ws.rules_dir / "Svc.list").read_bytes(), before)

    def test_shrink_guard_blocks_mass_removal(self) -> None:
        write_bm7(self.ws.source_dir, "Svc", [f"HOST-SUFFIX,d{i}.com,Svc" for i in range(20)])
        self.ws.write_sources([
            {"name": "Svc.list", "tag": "Svc", "policy": "proxy", "title": "S", "desc": "S", "bm7": "Svc", "ls": [], "exclude": [], "exclude_from": [], "extra": []},
        ])
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir)]), 0)
        before = (self.ws.rules_dir / "Svc.list").read_bytes()

        write_bm7(self.ws.source_dir, "Svc", [f"HOST-SUFFIX,d{i}.com,Svc" for i in range(4)])
        self.assertEqual(self._run_main(["--source-dir", str(self.ws.source_dir)]), 2)
        self.assertEqual((self.ws.rules_dir / "Svc.list").read_bytes(), before)

        # 显式 --allow-shrink 才允许
        self.assertEqual(self._run_main(["--allow-shrink", "--source-dir", str(self.ws.source_dir)]), 0)
        self.assertNotEqual((self.ws.rules_dir / "Svc.list").read_bytes(), before)


class TestRepositorySelfCheck(unittest.TestCase):
    def test_real_repository_sources_toml_consistency(self) -> None:
        cfg = tomllib.loads((ROOT / "Tools" / "sources.toml").read_text(encoding="utf-8"))
        names = [x["name"] for x in cfg["list"]]
        self.assertEqual(len(names), len(set(names)), "sources.toml 中 list.name 重复")
        tags = [x["tag"] for x in cfg["list"]]
        self.assertEqual(len(tags), len(set(tags)), "sources.toml 中 tag 重复")
        for item in cfg["list"]:
            self.assertTrue(item["bm7"] or item["ls"] or item.get("extra"), f"{item['name']} 没有任何规则来源")
            for ref in item.get("exclude_from", []):
                self.assertNotEqual(ref, item["name"], "exclude_from 不能引用自身")

    def test_sample_domains_from_pattern(self) -> None:
        s = vd.sample_domains_from_pattern(r"^https?:\/\/(www|s)\.youtube\.com\/youtubei\/")
        self.assertEqual(s, {"www.youtube.com", "s.youtube.com"})
        self.assertTrue(vd.wildcard_match("s.youtube.com", "*.youtube.com"))



class TestSupplementFilters(unittest.TestCase):
    def test_remove_overlap_drops_exact_parent_child_and_host_inside(self):
        cand = {
            ("HOST", "exact.com"),
            ("HOST", "deep.sub.ref.com"),
            ("HOST-SUFFIX", "s.ref.com"),
            ("HOST-SUFFIX", "child.ref.com"),
            ("HOST-SUFFIX", "ref.com"),
            ("HOST-SUFFIX", "clean-suffix.com"),
            ("HOST", "clean-host.org"),
        }
        ref = {
            ("HOST", "exact.com"),
            ("HOST-SUFFIX", "ref.com"),
            ("HOST", "s.ref.com"),
        }
        got = sr.remove_overlap(cand, ref)
        self.assertEqual(got, {("HOST-SUFFIX", "clean-suffix.com"), ("HOST", "clean-host.org")})

    def test_remove_overlap_parent_suffix_inside_candidate(self):
        # ref suffix sub.parent.com -> candidate suffix parent.com overlaps and must be dropped
        cand = {("HOST-SUFFIX", "parent.com"), ("HOST-SUFFIX", "clean.com")}
        ref = {("HOST-SUFFIX", "sub.parent.com")}
        self.assertEqual(sr.remove_overlap(cand, ref), {("HOST-SUFFIX", "clean.com")})

    def test_allow_types_and_exclude_overlaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = MiniWorkspace(Path(tmp))
            write_bm7(ws.source_dir, "Ref", ["HOST-SUFFIX,already.example.com,Ref"])
            (ws.source_dir / "bm7" / "Ref" / "Ref.list").write_text("HOST-SUFFIX,already.example.com,Ref\n", encoding="utf-8")
            (ws.source_dir / "bm7" / "Src").mkdir(parents=True, exist_ok=True)
            (ws.source_dir / "bm7" / "Src" / "Src.list").write_text(
                "HOST-SUFFIX,already.example.com,Src\n"
                "HOST-SUFFIX,fresh.example.com,Src\n"
                "HOST-KEYWORD,shouldbedropped,Src\n"
                "USER-AGENT,MyApp,Src\n",
                encoding="utf-8",
            )
            lines = [
                'bm7_base_url = "https://example.invalid/bm"',
                'ls_base_url = "https://example.invalid/ls"',
                "",
                "[[list]]",
                'name = "Ref.list"', 'tag = "Ref"', 'policy = "proxy"', 'title = "R"', 'desc = "R"',
                'bm7 = "Ref"', "ls = []",
                "",
                "[[list]]",
                'name = "Out.list"', 'tag = "Out"', 'policy = "proxy"', 'title = "O"', 'desc = "O"',
                'bm7 = "Src"', "ls = []", 'allow_types = ["HOST", "HOST-SUFFIX"]',
                "exclude = []", "exclude_from = []", 'exclude_overlaps_from = ["Ref.list"]',
            ]
            ws.sources_toml.write_text("\n".join(lines) + "\n", encoding="utf-8")
            syncer = sr.RuleSyncer(sources_path=ws.sources_toml, rules_dir=ws.rules_dir)
            fetcher = sr.RuleFetcher(syncer.cfg, ws.source_dir, None)
            got = syncer.build_rules("Out.list", fetcher)
            self.assertEqual(got, {("HOST-SUFFIX", "fresh.example.com")})


if __name__ == "__main__":
    unittest.main()
