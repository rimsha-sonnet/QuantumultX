"""按 Tools/sources.toml 同步生成 Rules/*.list。

用法：
  python3 Tools/sync_rules.py --check            # 只预览差异，不写文件
  python3 Tools/sync_rules.py                   # 生成并写入 Rules/*.list
  python3 Tools/sync_rules.py --only DouYin,QQ   # 只同步指定文件（支持 tag 或文件名）
  python3 Tools/sync_rules.py --source-dir DIR   # 离线模式：从 DIR 读取上游文件，不联网

离线目录结构：
  DIR/bm7/<上游名>/<上游名>.list
  DIR/ls/<规则名>.txt
"""

from __future__ import annotations

import argparse
import fnmatch
import sys
import tempfile
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "Rules"
SOURCES_TOML = Path(__file__).resolve().parent / "sources.toml"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert_loyalsoldier as loy  # noqa: E402

ALLOWED_TYPES = {
    "HOST",
    "HOST-SUFFIX",
    "HOST-KEYWORD",
    "HOST-WILDCARD",
    "IP-CIDR",
    "IP6-CIDR",
    "IP-ASN",
    "USER-AGENT",
}

TYPE_ORDER = {
    "HOST": 0,
    "HOST-SUFFIX": 1,
    "HOST-KEYWORD": 2,
    "HOST-WILDCARD": 3,
    "IP-CIDR": 4,
    "IP6-CIDR": 5,
    "IP-ASN": 6,
    "USER-AGENT": 7,
}

IP_TYPES = {"IP-CIDR", "IP6-CIDR", "IP-ASN"}


def parse_rule_line(text: str, policy: str | None = None) -> tuple[str, str]:
    """解析 'TYPE,VALUE[,POLICY,...]' 为规范化的 (TYPE, VALUE)。"""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) < 2:
        raise ValueError(f"invalid rule line: {text!r}")
    rtype = parts[0].upper()
    if rtype not in ALLOWED_TYPES:
        raise ValueError(f"unsupported rule type in {text!r}")
    value = parts[1] if rtype == "USER-AGENT" else parts[1].lower()
    return rtype, value


def format_rule(rtype: str, value: str, policy: str) -> str:
    # Quantumult X 原生不支持 Surge 的 no-resolve 参数，规则只输出三列（类型、匹配值、策略）。
    return f"{rtype},{value},{policy}"


def sort_key(item: tuple[str, str]):
    rtype, value = item
    return (TYPE_ORDER[rtype], value.lower(), value)


def parse_bm7(text: str) -> list[tuple[str, str]]:
    rules = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        rules.append(parse_rule_line(line))
    return rules


def parse_loyalsoldier(text: str, policy: str) -> list[tuple[str, str]]:
    rules = []
    for value in loy.parse_payload(text):
        line = loy.convert_entry(value, policy)
        if line:
            rules.append(parse_rule_line(line))
    return rules


def prune_subsumed(rules: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """去掉同文件内已被 HOST-SUFFIX 覆盖的冗余 HOST 规则，或已被父后缀覆盖的子后缀规则。"""
    suffixes = sorted(v for t, v in rules if t == "HOST-SUFFIX")
    kept = set()
    for rtype, value in rules:
        if rtype == "HOST":
            if any(value == s or value.endswith("." + s) for s in suffixes):
                continue
        elif rtype == "HOST-SUFFIX":
            if any(value != s and value.endswith("." + s) for s in suffixes):
                continue
        kept.add((rtype, value))
    return kept


class RuleFetcher:
    def __init__(self, cfg: dict, source_dir: Path | None, cache_dir: Path | None, timeout: int = 30):
        self.cfg = cfg
        self.source_dir = source_dir
        self.cache_dir = cache_dir
        self.timeout = timeout
        self._mem: dict[str, str] = {}

    def _fetch_url(self, url: str, cache_rel: Path) -> str:
        if url in self._mem:
            return self._mem[url]
        if self.source_dir is not None:
            local = self.source_dir / cache_rel
            if not local.exists():
                raise FileNotFoundError(f"offline source missing: {local}")
            text = local.read_text(encoding="utf-8")
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "quanx-config-sync"})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    raise RuntimeError(f"HTTP {resp.status} for {url}")
                text = resp.read().decode("utf-8")
            if self.cache_dir is not None:
                target = self.cache_dir / cache_rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
        self._mem[url] = text
        return text

    def bm7(self, name: str) -> str:
        url = f"{self.cfg['bm7_base_url']}/{name}/{name}.list"
        return self._fetch_url(url, Path("bm7") / name / f"{name}.list")

    def ls(self, name: str) -> str:
        url = f"{self.cfg['ls_base_url']}/{name}.txt"
        return self._fetch_url(url, Path("ls") / f"{name}.txt")


def domain_matches(domain: str, rtype: str, value: str) -> bool:
    """判断域名是否命中规则（不含通配符规则）。"""
    if rtype == "HOST":
        return domain == value
    if rtype == "HOST-SUFFIX":
        return domain == value or domain.endswith("." + value)
    if rtype == "HOST-KEYWORD":
        return value in domain
    return False


class RuleSyncer:
    def __init__(self, sources_path: Path = SOURCES_TOML, rules_dir: Path = RULES_DIR, conf_path: Path | None = None):
        self.cfg = tomllib.loads(sources_path.read_text(encoding="utf-8"))
        self.rules_dir = rules_dir
        self.conf_path = conf_path or rules_dir.parent / "QuanX.conf"
        self.specs: dict[str, dict] = {item["name"]: item for item in self.cfg["list"]}
        self.unmanaged: list[str] = list(self.cfg.get("unmanaged_files", []))
        self._memo: dict[str, set[tuple[str, str]]] = {}
        self._raw_cache: dict[str, set[tuple[str, str]]] = {}

    def raw_rules_for(self, name: str, fetcher: RuleFetcher) -> set[tuple[str, str]]:
        """只来自上游源 + extra 的原始集合（不含 exclude / exclude_from，供 exclude_from 引用）。"""
        spec = self.specs[name]
        policy = spec["policy"]
        key = name
        if key in self._raw_cache:
            return set(self._raw_cache[key])
        rules: set[tuple[str, str]] = set()
        if spec.get("bm7"):
            bm_rules = parse_bm7(fetcher.bm7(spec["bm7"]))
            if not bm_rules:
                raise RuntimeError(f"{name}: 上游 bm7/{spec['bm7']} 解析结果为 0 条规则（疑似空文件/异常响应），拒绝写入")
            rules.update(bm_rules)
        for ls_name in spec.get("ls", []):
            ls_rules = parse_loyalsoldier(fetcher.ls(ls_name), policy)
            if not ls_rules:
                raise RuntimeError(f"{name}: 上游 ls/{ls_name} 解析结果为 0 条规则（疑似空文件/异常响应），拒绝写入")
            rules.update(ls_rules)
        allow_types = set(spec.get("allow_types", []))
        if allow_types:
            before_n = len(rules)
            rules = {r for r in rules if r[0] in allow_types}
            if not rules and (spec.get("bm7") or spec.get("ls")):
                raise RuntimeError(
                    f"{name}: 按 allow_types 过滤后从上游解析结果为 0 条规则，拒绝写入"
                )
            _ = before_n
        for extra in spec.get("extra", []):
            rules.add(parse_rule_line(extra))
        self._raw_cache[key] = rules
        return set(rules)

    def build_rules(self, name: str, fetcher: RuleFetcher, _stack: tuple[str, ...] = ()) -> set[tuple[str, str]]:
        if name in self._memo:
            return set(self._memo[name])
        if name in _stack:
            raise RuntimeError(f"exclude_from cycle detected: {' -> '.join(_stack + (name,))}")
        spec = self.specs[name]
        policy = spec["policy"]
        rules = self.raw_rules_for(name, fetcher)

        exclude = {parse_rule_line(x) for x in spec.get("exclude", [])}
        rules -= exclude

        for ref in spec.get("exclude_from", []):
            if ref in self.specs:
                ref_rules = self.build_rules(ref, fetcher, _stack + (name,))
            else:
                ref_rules = read_local_rules(self.rules_dir / ref)
            rules -= ref_rules

        for ref in spec.get("exclude_overlaps_from", []):
            ref_rules = self.load_ref_rules(ref, fetcher, _stack + (name,))
            rules = remove_overlap(rules, ref_rules)

        rules = prune_subsumed(rules)
        if not rules:
            raise RuntimeError(f"{name}: 0 rules produced; aborting to prevent wiping file")

        # Ensure policy-normalized values stay consistent
        for rtype, value in rules:
            if policy not in ("direct", "proxy", "reject"):
                raise ValueError(f"{name}: unsupported policy {policy!r}")
        self._memo[name] = set(rules)
        return rules

    def load_ref_rules(self, ref: str, fetcher: RuleFetcher, stack: tuple[str, ...]) -> set[tuple[str, str]]:
        """加载用于参照的其他规则集合（托管列表递归构建；非托管列表从本地 Rules/ 读取）。"""
        if ref in self.specs:
            return self.build_rules(ref, fetcher, stack)
        if ref == "@filter_local":
            return read_filter_local_domain_rules(self.conf_path)
        path = self.rules_dir / ref
        if not path.exists():
            raise RuntimeError(f"引用参照文件不存在: {path}")
        return read_local_rules(path)

    def render(self, name: str, rules: set[tuple[str, str]]) -> str:
        spec = self.specs[name]
        policy = spec["policy"]
        lines = [
            f"# NAME: {spec['title']}",
            "# AUTHOR: blackmatrix7 + Loyalsoldier" if spec.get("bm7") and spec.get("ls") else (
                "# AUTHOR: blackmatrix7" if spec.get("bm7") else "# AUTHOR: local"
            ),
            f"# POLICY: {policy}",
            f"# DESC: {spec['desc']}",
        ]
        sources = []
        if spec.get("bm7"):
            sources.append(f"{self.cfg['bm7_base_url']}/{spec['bm7']}")
        for ls_name in spec.get("ls", []):
            sources.append(f"{self.cfg['ls_base_url']}/{ls_name}.txt")
        if sources:
            lines.append(f"# SOURCE: {' + '.join(sources)}")
        note_parts = []
        if spec.get("note"):
            note_parts.append(spec["note"])
        note_parts.append("由 Tools/sync_rules.py 按 Tools/sources.toml 生成，请勿直接手改正文")
        lines.append("# NOTE: " + "；".join(note_parts))
        ordered = [format_rule(t, v, policy) for t, v in sorted(rules, key=sort_key)]
        lines.append(f"# TOTAL: {len(ordered)}")
        lines.append("")
        return "\n".join(lines + ordered) + "\n"


def read_filter_local_domain_rules(conf_path: Path) -> set[tuple[str, str]]:
    """读取 QuanX.conf [filter_local] 中的域名类规则（与 .list 规则同样剔除以尽量隔离影响）。"""
    out: set[tuple[str, str]] = set()
    if not conf_path.exists():
        return out
    in_fl = False
    for raw in conf_path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            in_fl = s.lower() == "[filter_local]"
            continue
        if not in_fl or not s or s.startswith((";", "#", "//")):
            continue
        p = [x.strip() for x in s.split(",")]
        rtype = p[0].upper()
        if rtype == "DOMAIN-SUFFIX":
            rtype = "HOST-SUFFIX"
        if rtype == "DOMAIN":
            rtype = "HOST"
        if rtype in ("HOST", "HOST-SUFFIX"):
            out.add((rtype, p[1].lower()))
    return out


def read_local_rules(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    out = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith(("#", ";")):
            continue
        p = [x.strip() for x in s.split(",")]
        out.add((p[0].upper(), p[1].lower() if p[0].upper() != "USER-AGENT" else p[1]))
    return out


def resolve_targets(spec: dict, only: str | None) -> list[str]:
    all_names = [item["name"] for item in spec["list"]]
    if not only:
        return all_names
    wanted = [w.strip() for w in only.split(",") if w.strip()]
    lookup: dict[str, str] = {}
    for item in spec["list"]:
        lookup[item["name"].lower()] = item["name"]
        lookup[item["name"].removesuffix(".list").lower()] = item["name"]
        lookup[item["tag"].lower()] = item["name"]
    resolved: list[str] = []
    unknown: list[str] = []
    for w in wanted:
        target = lookup.get(w.lower())
        if target is None:
            unknown.append(w)
        elif target not in resolved:
            resolved.append(target)
    if unknown:
        raise SystemExit(f"未知同步目标: {', '.join(unknown)}（可选 tag 或文件名）")
    return [n for n in all_names if n in resolved]


def _suffixes_of_domain(domain: str) -> list[str]:
    parts = domain.split(".")
    return [".".join(parts[i:]) for i in range(len(parts))]


def remove_overlap(rules: set[tuple[str, str]], ref: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """删除与 ref 中任何 HOST 或 HOST-SUFFIX 规则存在域名空间交集的条目。

    用于「兜底/补盲列表」：被本函数过滤后与现有列表零重叠，无论客户端是否开启
    「分流匹配优化」或按什么优先级匹配，都不会抢走现有规则的任何命中。
    """
    ref_hosts = {v for t, v in ref if t == "HOST"}
    ref_sufs = {v for t, v in ref if t == "HOST-SUFFIX"}
    # ref_ancestors 收集 ref 所有 HOST 和 HOST-SUFFIX 值自身的各级父后缀。
    # 若候选后缀 v 出现在 ref_ancestors 中，说明至少有一个 ref 主机/后缀落在 v 内部，二者重叠。
    ref_ancestors = set()
    for item in ref_hosts | ref_sufs:
        ref_ancestors.update(_suffixes_of_domain(item))

    out: set[tuple[str, str]] = set()
    for rtype, value in rules:
        if rtype == "HOST":
            if value in ref_hosts:
                continue
            if any(s in ref_sufs for s in _suffixes_of_domain(value)):
                continue
        elif rtype == "HOST-SUFFIX":
            if any(s in ref_sufs for s in _suffixes_of_domain(value)):
                continue
            if value in ref_ancestors:
                continue
        out.add((rtype, value))
    return out


def is_covered(host_val: str, keys: set[tuple[str, str]]) -> bool:
    for t, v in keys:
        if t == "HOST-SUFFIX" and (host_val == v or host_val.endswith("." + v)):
            return True
    return False


def main(
    argv: list[str] | None = None,
    sources_path: Path = SOURCES_TOML,
    rules_dir: Path = RULES_DIR,
) -> int:
    parser = argparse.ArgumentParser(description="同步 Rules/*.list（来源声明在 Tools/sources.toml）")
    parser.add_argument("--check", action="store_true", help="只打印差异摘要，不修改任何文件")
    parser.add_argument("--only", help="只同步指定文件，逗号分隔（支持 tag 或文件名，如 DouYin,X）")
    parser.add_argument("--source-dir", type=Path, help="离线源目录（含 bm7/ 与 ls/ 子目录），指定后不联网")
    parser.add_argument("--cache-dir", type=Path, help="下载缓存目录（默认使用临时目录，运行结束自动清理）")
    parser.add_argument("--allow-shrink", action="store_true", help="允许单个文件规则数比当前减少超过 50%%")
    args = parser.parse_args(argv)

    syncer = RuleSyncer(sources_path=sources_path, rules_dir=rules_dir)
    targets = resolve_targets(syncer.cfg, args.only)

    with tempfile.TemporaryDirectory(prefix="qx-sync-") as tmp:
        cache_dir = args.cache_dir if args.cache_dir is not None else Path(tmp)
        fetcher = RuleFetcher(syncer.cfg, args.source_dir, cache_dir)

        # 预构建本次目标及其 exclude_from 依赖（不强制拉取无关上游源）
        need: list[str] = []
        queue = list(targets)
        while queue:
            cur = queue.pop(0)
            if cur in need:
                continue
            need.append(cur)
            for ref in syncer.specs[cur].get("exclude_from", []) + syncer.specs[cur].get("exclude_overlaps_from", []):
                if ref in syncer.specs and ref not in need:
                    queue.append(ref)
        try:
            for name in need:
                syncer.build_rules(name, fetcher)
        except Exception as exc:  # noqa: BLE001
            print(f"[ABORT] 上游规则获取或解析失败，未修改任何文件: {exc}", file=sys.stderr)
            return 2

        changed = 0
        for name in targets:
            rules = syncer.build_rules(name, fetcher)
            content = syncer.render(name, rules)
            target_path = syncer.rules_dir / name
            old_content = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
            old_rules = read_local_rules(target_path)
            new_keys = {(t, v.lower()) for t, v in rules}

            if old_content == content:
                print(f"[OK   ] {name:18s} 无变化 ({len(rules)} 条)")
                continue

            old_keys = {(t, v.lower()) for t, v in old_rules}
            added = sorted(new_keys - old_keys)
            removed_all = sorted(old_keys - new_keys)
            # 被新集合中后缀规则覆盖的子域移除属于冗余去重，匹配范围未变
            redundant = [k for k in removed_all if is_covered(k[1], new_keys)]
            real_removed = [k for k in removed_all if not is_covered(k[1], new_keys)]

            eff_old = max(1, len(old_rules) - len(redundant))
            if len(real_removed) > eff_old * 0.5 and not args.allow_shrink:
                print(
                    f"[ABORT] {name}: 非冗余规则减少 {len(real_removed)}/{eff_old}（>50%）。"
                    "如确认上游大幅删减属于预期，请加 --allow-shrink 重跑。",
                    file=sys.stderr,
                )
                return 2

            changed += 1
            prefix = "[DIFF ]" if args.check else "[WRITE]"
            note_red = f"，其中冗余后缀子项去重 -{len(redundant)}" if redundant else ""
            print(
                f"{prefix} {name:18s} {len(old_rules)} -> {len(rules)} 条 "
                f"(+{len(added)} / -{len(real_removed)}{note_red})"
            )
            if added[:5]:
                print(f"         + 新增样例: {[f'{t},{v}' for t, v in added[:5]]}")
            if real_removed[:5]:
                print(f"         - 移除样例: {[f'{t},{v}' for t, v in real_removed[:5]]}")
            if not args.check:
                target_path.write_text(content, encoding="utf-8")

        print(f"\n汇总: {len(targets)} 个目标中 {changed} 个有变化" + ("（--check 模式未写入）" if args.check else "（已写入）"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
