from __future__ import annotations

import argparse
import ipaddress
import re
import urllib.request
from pathlib import Path

REPO = "https://github.com/Loyalsoldier/clash-rules"
RAW_URL = "https://raw.githubusercontent.com/Loyalsoldier/clash-rules/release/{name}.txt"

LISTS = {
    "private": ("direct", "私有网络专用域名"),
    "apple": ("direct", "Apple 全球服务域名（不区分地区）"),
    "icloud": ("direct", "iCloud 域名"),
    "google": ("direct", "Google 在中国大陆可直连的域名"),
    "direct": ("direct", "直连域名"),
    "proxy": ("proxy", "代理域名"),
    "reject": ("reject", "广告域名"),
    "tld-not-cn": ("proxy", "非中国大陆使用的顶级域名"),
    "telegramcidr": ("proxy", "Telegram IP 地址"),
    "lancidr": ("direct", "局域网 IP 及保留 IP 地址"),
    "cncidr": ("direct", "中国大陆 IP 地址"),
}


def parse_payload(text: str):
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("- "):
            continue
        value = line[2:].strip().strip("'\"")
        if value and not value.startswith("#"):
            yield value


def convert_entry(value: str, policy: str):
    value = value.strip().strip("'\"")
    if not value or value.startswith(("#", "PROCESS-NAME,")):
        return None
    if value.startswith("+."):
        return f"HOST-SUFFIX,{value[2:]},{policy}"
    if value.startswith("*."):
        return f"HOST-WILDCARD,{value},{policy}"
    if "," in value:
        parts = [part.strip() for part in value.split(",")]
        kind = parts[0].upper()
        mapped = {
            "DOMAIN": "HOST",
            "DOMAIN-SUFFIX": "HOST-SUFFIX",
            "DOMAIN-KEYWORD": "HOST-KEYWORD",
            "DOMAIN-WILDCARD": "HOST-WILDCARD",
            "IP-CIDR": "IP-CIDR",
            "IP-CIDR6": "IP6-CIDR",
            "IP6-CIDR": "IP6-CIDR",
            "IP-ASN": "IP-ASN",
        }.get(kind)
        if mapped and len(parts) >= 2:
            suffix = ",no-resolve" if mapped in ("IP-CIDR", "IP6-CIDR", "IP-ASN") else ""
            return f"{mapped},{parts[1]},{policy}{suffix}"
        return None
    if "/" in value:
        host = value.split("/", 1)[0]
        if not (re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host) or ":" in host):
            return None
        try:
            network = ipaddress.ip_network(value, strict=False)
        except ValueError:
            return None
        kind = "IP6-CIDR" if network.version == 6 else "IP-CIDR"
        return f"{kind},{network.with_prefixlen},{policy},no-resolve"
    return f"HOST,{value},{policy}"


def read_source(name: str, source_dir: Path | None) -> str:
    if source_dir is not None:
        for filename in (f"{name}.txt", f"loy_{name}.txt"):
            path = source_dir / filename
            if path.exists():
                return path.read_text(encoding="utf-8")
        raise FileNotFoundError(f"{name}.txt (or loy_{name}.txt) not found in {source_dir}")
    with urllib.request.urlopen(RAW_URL.format(name=name), timeout=30) as response:
        return response.read().decode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="将 Loyalsoldier Clash 规则独立导出为 QX .list（不修改 Rules/，日常上游同步请用 sync_rules.py）"
    )
    parser.add_argument("--only", default="private,telegramcidr", help="逗号分隔的规则名（默认 %(default)s）")
    parser.add_argument("--all", action="store_true", help="导出 LISTS 中的全部规则")
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="输出目录（必填，仅写独立 <name>.list 文件，绝不写入 Rules/）",
    )
    parser.add_argument("--source-dir", type=Path, help="读取本地 <name>.txt 文件而不联网下载")
    args = parser.parse_args(argv)

    names = list(LISTS) if args.all else [n.strip() for n in args.only.split(",") if n.strip()]
    unknown = [n for n in names if n not in LISTS]
    if unknown:
        parser.error(f"unknown list(s): {', '.join(unknown)}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in names:
        policy, desc = LISTS[name]
        source = read_source(name, args.source_dir)
        rules: list[str] = []
        seen = set()
        for value in parse_payload(source):
            rule = convert_entry(value, policy)
            if rule and rule not in seen:
                seen.add(rule)
                rules.append(rule)
        if not rules:
            raise SystemExit(f"{name}: 未解析到有效规则，拒绝导出空文件")

        out_path = args.out_dir / f"{name}.list"
        header = [
            f"# NAME: Loyalsoldier {name}",
            f"# SOURCE: {REPO}",
            f"# POLICY: {policy}",
            f"# DESC: {desc}",
            f"# TOTAL: {len(rules)}",
            "",
        ]
        out_path.write_text("\n".join(header + rules) + "\n", encoding="utf-8")
        print(f"{name}: {len(rules)} rules -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
