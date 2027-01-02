"""离线校验 Quantumult X 配置仓库的一致性与安全性（纯标准库，不联网）。

用法：
  python3 Tools/validate.py
"""

from __future__ import annotations

import fnmatch
import re
import shutil
import subprocess
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "Rules"
CONF = ROOT / "QuanX.conf"
SOURCES_TOML = Path(__file__).resolve().parent / "sources.toml"
RAW_BASE = "https://raw.githubusercontent.com/rimsha-sonnet/quanx-config/main"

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
ALLOWED_POLICIES = {"direct", "proxy", "reject", "reject-200", "reject-dict"}
IP_TYPES = {"IP-CIDR", "IP6-CIDR"}

# 上游来源（blackmatrix7 的 Apple 与 Google）本身就重复收录的跨策略项。
# 因 Apple.list 在 [filter_remote] 中排在 Google.list 之前，实际生效策略为 Apple 侧的 direct。
KNOWN_CROSS_POLICY_CONFLICTS = {
    ("HOST-SUFFIX", "crashlytics.com"),
}


def parse_sections(conf_text: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    active: dict[str, list[str]] = defaultdict(list)
    commented: dict[str, list[str]] = defaultdict(list)
    cur = "_root"
    for raw in conf_text.splitlines():
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1].strip()
            continue
        if not s:
            continue
        if s.startswith((";", "#", "//")):
            commented[cur].append(s)
        else:
            active[cur].append(s)
    return active, commented


def parse_remote_line(line: str) -> dict[str, str]:
    parts = [p.strip() for p in line.split(",")]
    out = {"url": parts[0]}
    for kv in parts[1:]:
        if "=" in kv:
            k, v = kv.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def wildcard_match(host: str, pattern: str) -> bool:
    pattern = pattern.lower().strip()
    host = host.lower().strip()
    if pattern.startswith("*."):
        suffix = pattern[1:]
        return host.endswith(suffix)
    if "*" in pattern or "?" in pattern:
        return fnmatch.fnmatch(host, pattern)
    return host == pattern


def sample_domains_from_pattern(pattern_line: str) -> set[str]:
    """从 rewrite URL 正则中提取可能的字面量域名样本（用于匹配 MITM hostname）。"""
    s = pattern_line.replace("\\/", "/").replace("\\.", ".")
    if "://" not in s:
        return set()
    raw_host = s.split("://", 1)[1].split("/", 1)[0].split("?", 1)[0]
    samples = {raw_host}
    # 展开一层简单的 (a|b) 分支，如 (www|s).youtube.com
    alt = re.search(r"\(([^()]+)\)", raw_host)
    if alt and "|" in alt.group(1) and not alt.group(1).startswith("?"):
        for opt in alt.group(1).split("|"):
            samples.add(raw_host[: alt.start()] + opt + raw_host[alt.end() :])
    out = set()
    for cand in samples:
        if "|" in cand:
            continue
        cleaned = re.sub(r"\[[^\]]*\][+*?]?", "abc", cand)
        cleaned = re.sub(r"[+*()\[\]^$\\]", "", cleaned)
        if "." in cleaned and " " not in cleaned and "?" not in cleaned:
            out.add(cleaned.lower())
    return out


def check_sensitive(conf: str, errors: list[str]) -> None:
    active, _ = parse_sections(conf)
    for sec in ("server_local", "server_remote"):
        for line in active.get(sec, []):
            if line.startswith(("http://", "https://")) or "=" in line:
                errors.append(f"[敏感信息] [{sec}] 包含非注释配置行（公开模板应为空）: {line[:60]}...")

    for line in active.get("mitm", []):
        low = line.lower().replace(" ", "")
        if low.startswith(("passphrase=", "p12=")):
            val = line.split("=", 1)[1].strip()
            if val:
                errors.append("[敏感信息] [mitm] 中存在非空 passphrase 或 p12 配置")

    # 全仓库文本配置类文件检查非注释行中的凭证特征
    cred_re = re.compile(r"(ss://|trojan://|vmess://|vless://|hy2://|hysteria2://|Cookie:\s*\S|sessionid=|x-tt-token)", re.I)
    for path in list(RULES_DIR.glob("*.list")) + list((ROOT / "Rewrites").glob("*.conf")):
        for i, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            s = raw.strip()
            if not s or s.startswith(("#", ";", "//")):
                continue
            if cred_re.search(s):
                errors.append(f"[敏感信息] {path.relative_to(ROOT)}:{i} 疑似包含凭证/订阅信息")

    # .gitignore 必须忽略抓包目录和对话记录等敏感本地文件
    gi = ROOT / ".gitignore"
    if gi.exists() and "对话记录.md" not in gi.read_text(encoding="utf-8"):
        errors.append("[.gitignore] 缺少 对话记录.md 忽略项")


def check_rules_and_conf(errors: list[str], warnings: list[str]) -> None:
    cfg = tomllib.loads(SOURCES_TOML.read_text(encoding="utf-8"))
    unmanaged = set(cfg.get("unmanaged_files", []))
    managed = {item["name"] for item in cfg["list"]}
    spec_by_file = {item["name"]: item for item in cfg["list"]}

    local_files = sorted(p.name for p in RULES_DIR.glob("*.list"))
    expected_managed = managed | unmanaged
    for f in sorted(set(local_files) - expected_managed):
        errors.append(f"[Rules] 文件 {f} 既不在 sources.toml 的 list 中，也不在 unmanaged_files 中（需明确归属）")
    for f in sorted(expected_managed - set(local_files)):
        errors.append(f"[Rules] sources.toml 声明的文件 {f} 在 Rules/ 下不存在")

    all_domain_rules: list[tuple[str, str, str, str]] = []  # (file, policy, type, val)

    for fn in local_files:
        path = RULES_DIR / fn
        lines = path.read_text(encoding="utf-8").splitlines()
        tot_hdr = [l for l in lines if l.strip().startswith("# TOTAL:")]
        rows = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]

        if not tot_hdr:
            errors.append(f"[TOTAL] {fn} 缺少 # TOTAL 头")
        else:
            try:
                declared = int(tot_hdr[-1].split(":", 1)[1].strip())
                if declared != len(rows):
                    errors.append(f"[TOTAL] {fn} 头部声明 {declared} != 实际行数 {len(rows)}")
            except ValueError:
                errors.append(f"[TOTAL] {fn} 的 # TOTAL 格式不是整数")

        seen = set()
        pols = set()
        for r in rows:
            p = [x.strip() for x in r.split(",")]
            if len(p) < 3:
                errors.append(f"[格式] {fn} 规则列数不足: {r}")
                continue
            rtype, val, pol = p[0], p[1], p[2]
            if rtype not in ALLOWED_TYPES:
                errors.append(f"[格式] {fn} 非法规则类型: {r}")
            if pol not in ALLOWED_POLICIES:
                errors.append(f"[格式] {fn} 非法策略: {r}")
            pols.add(pol)
            if any(x.lower() == "no-resolve" for x in p[3:]):
                errors.append(f"[语法] {fn} 含 Quantumult X 不支持的 Surge 参数 no-resolve: {r}")
            key = (rtype.lower(), val.lower())
            if key in seen:
                warnings.append(f"[重复] {fn} 内部重复规则: {r}")
            seen.add(key)
            if rtype in ("HOST", "HOST-SUFFIX", "HOST-KEYWORD", "HOST-WILDCARD"):
                all_domain_rules.append((fn, pol, rtype, val.lower()))
            if "{" in r or "}" in r:
                errors.append(f"[占位符] {fn} 疑似含未替换占位符: {r}")

        if len(pols) == 1 and fn in spec_by_file:
            sp = spec_by_file[fn]["policy"]
            if pols != {sp}:
                errors.append(f"[策略] {fn} 实际策略 {pols} 与 sources.toml 声明的 {sp} 不一致")

    # 跨文件同 (type, value) 策略冲突
    by_key: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    for fn, pol, rtype, val in all_domain_rules:
        by_key[(rtype, val)].add((pol, fn))
    for (rtype, val), locs in sorted(by_key.items()):
        if len({x[0] for x in locs}) > 1:
            if (rtype, val) in KNOWN_CROSS_POLICY_CONFLICTS:
                warnings.append(f"[已知跨文件重叠] {rtype},{val} 策略冲突 {sorted(locs)}（按上游收录与现有顺序生效）")
            else:
                errors.append(f"[跨文件冲突] {rtype},{val} 在不同文件中策略冲突: {sorted(locs)}")


def check_conf_references(conf: str, errors: list[str]) -> None:
    # 按行区间精确读取 [filter_remote]（排除 ; # 开头的注释）
    in_fr = False
    fr_lines = []
    for raw in conf.splitlines():
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            in_fr = s == "[filter_remote]"
            continue
        if in_fr and s and not s.startswith((";", "#", "//")):
            fr_lines.append(s)

    tags = []
    own_urls = {}
    own_url_info = {}
    for l in fr_lines:
        if l.startswith("http://") or l.startswith("https://"):
            info = parse_remote_line(l)
            tag = info.get("tag", "")
            if not tag:
                errors.append(f"[filter_remote] 缺少 tag: {l}")
            tags.append(tag)
            url = info["url"]
            if url.startswith(f"{RAW_BASE}/"):
                rel = url[len(RAW_BASE) + 1 :]
                if not (ROOT / rel).exists():
                    errors.append(f"[filter_remote] 远程 URL 对应本地文件不存在: {l}")
                own_url_info[rel] = info
                own_urls[rel] = tag
                if rel.endswith(".list") and info.get("opt-parser") != "false":
                    errors.append(f"[filter_remote] 本仓库原生 .list 需显式设置 opt-parser=false（防资源解析器改写原生规则）: {l}")
            else:
                warnings_msg = f"[filter_remote] 非本仓库远程规则（请确认是有意保留）: {url}"
                print("WARN:", warnings_msg)
        elif not l.startswith(("FILTER_REGION", "FILTER_LAN", "FILTER_")):
            errors.append(f"[filter_remote] 无法识别的配置行: {l}")

    for l in fr_lines:
        if "no-resolve" in l.lower():
            errors.append(f"[filter_remote] 不支持 no-resolve 参数: {l}")

    if len(tags) != len(set(tags)):
        errors.append(f"[filter_remote] 存在重复 tag: {sorted(tags)}")

    # 检查所有 Rules/*.list 都被引用，且 tag 与 sources.toml 一致
    ref_files = {rel.split("/", 1)[1] for rel in own_urls if rel.startswith("Rules/")}
    for p in sorted(RULES_DIR.glob("*.list")):
        if p.name not in ref_files:
            errors.append(f"[filter_remote] {p.name} 存在但未在 QuanX.conf 中引用")
    cfg = tomllib.loads(SOURCES_TOML.read_text(encoding="utf-8"))
    for item in cfg["list"]:
        want_tag = item["tag"]
        got_tag = own_urls.get(f"Rules/{item['name']}")
        if got_tag != want_tag:
            errors.append(f"[tag 稳定性] {item['name']} 在 QuanX.conf 中的 tag 为 {got_tag}，预期 {want_tag}（改 tag 会导致手机端残留旧条目）")

    # ClaudeBlock 必须排第一
    non_builtin = [l for l in fr_lines if l.startswith("http")]
    if not non_builtin or "Rules/ClaudeBlock.list" not in non_builtin[0]:
        errors.append("[filter_remote] ClaudeBlock.list 必须放在 [filter_remote] 的第一个远程 URL 位置（确保封禁优先）")
    else:
        first_info = parse_remote_line(non_builtin[0])
        if first_info.get("enabled", "true") != "true":
            errors.append("[filter_remote] ClaudeBlock 必须 enabled=true")


def check_rewrites_and_mitm(conf: str, errors: list[str]) -> None:
    active, _ = parse_sections(conf)
    # [mitm] 中 hostname 取值（可能有多个行，合并）
    mitm_hosts: list[str] = []
    for l in active.get("mitm", []):
        if l.lower().startswith("hostname"):
            val = l.split("=", 1)[1] if "=" in l else l.split(",", 1)[1]
            mitm_hosts.extend(h.strip() for h in val.split(",") if h.strip())
    if not mitm_hosts:
        errors.append("[MITM] QuanX.conf 的 [mitm] 中没有任何 hostname 配置")

    yt_conf = ROOT / "Rewrites" / "YouTube.conf"
    yt_text = yt_conf.read_text(encoding="utf-8")
    used_scripts = set()
    for i, raw in enumerate(yt_text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if "url " not in s:
            errors.append(f"[YouTube.conf:{i}] 非标准重写规则行: {s[:60]}")
            continue
        pat, rest = s.split(" url ", 1)
        samples = sample_domains_from_pattern(pat)
        if samples and not any(any(wildcard_match(sample, mh) for sample in samples) for mh in mitm_hosts):
            errors.append(f"[MITM 覆盖] YouTube.conf:{i} 的域名样本 {sorted(samples)} 不在 [mitm] hostname {mitm_hosts} 中")
        for m in re.finditer(rf"{re.escape(RAW_BASE)}/(Scripts/[A-Za-z0-9._-]+\.js)", rest):
            used_scripts.add(m.group(1))

    # 本地存在的 yt 脚本检查
    for js in sorted((ROOT / "Scripts").glob("*.js")):
        rel = js.relative_to(ROOT).as_posix()
        if rel.startswith("Scripts/yt-auto-") and rel not in used_scripts:
            errors.append(f"[脚本引用] {rel} 在 Rewrites/YouTube.conf 中未被引用（且会由远程加载）")
        node = shutil.which("node")
        if node:
            proc = subprocess.run([node, "--check", str(js)], capture_output=True, text=True)
            if proc.returncode != 0:
                errors.append(f"[JS 语法] {rel} node --check 失败: {proc.stderr.strip()[:200]}")


def check_readme_consistency(errors: list[str]) -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for p in sorted(RULES_DIR.glob("*.list")):
        if p.name not in readme:
            errors.append(f"[README] 仓库结构说明缺少 {p.name}")
    for required_phrase in ("更新主配置时 MITM 证书的处理", "ProxyExtra.list", "ChinaExtra.list", "opt-parser=false"):
        if required_phrase not in readme:
            errors.append(f"[README] 缺少关键维护说明文字: {required_phrase}")


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    conf = CONF.read_text(encoding="utf-8")

    check_sensitive(conf, errors)
    check_rules_and_conf(errors, warnings)
    check_conf_references(conf, errors)
    check_rewrites_and_mitm(conf, errors)
    check_readme_consistency(errors)

    for w in warnings:
        print("WARN:", w)
    if errors:
        print(f"\n校验失败，共 {len(errors)} 个问题：")
        for e in errors:
            print("  [ERROR]", e)
        return 1
    print(f"全部校验通过（警告 {len(warnings)} 条）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
