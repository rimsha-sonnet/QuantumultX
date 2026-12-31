from __future__ import annotations

import argparse
import ipaddress
import re
import sys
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

DEFAULT_LISTS = ["private", "apple", "icloud", "telegramcidr"]

MERGE_TARGETS = {
    "private": "Apple.list",
    "apple": "Apple.list",
    "icloud": "Apple.list",
    "telegramcidr": "Telegram.list",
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
            suffix = ",no-resolve" if mapped in ("IP-CIDR", "IP6-CIDR") else ""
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


def merge_rules(target: Path, rules, source_url: str) -> int:
    existing = target.read_text(encoding="utf-8").splitlines() if target.exists() else []
    header = []
    current_rules = []
    for line in existing:
        if line.strip() and not line.strip().startswith("#"):
            current_rules.append(line.strip())
        elif not current_rules:
            header.append(line)

    seen = set(current_rules)
    added = 0
    for rule in rules:
        if rule not in seen:
            seen.add(rule)
            current_rules.append(rule)
            added += 1

    updated_header = []
    has_total = False
    for line in header:
        if line.startswith("# TOTAL:"):
            updated_header.append(f"# TOTAL: {len(current_rules)}")
            has_total = True
        else:
            updated_header.append(line)
    if not has_total:
        updated_header.append(f"# TOTAL: {len(current_rules)}")
    if not any(line.startswith("# SOURCE:") for line in updated_header):
        updated_header.append(f"# SOURCE: {REPO}")

    target.write_text(
        "\n".join(updated_header + [""] + current_rules) + "\n",
        encoding="utf-8",
    )
    return added


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        default=",".join(DEFAULT_LISTS),
        help="comma-separated list names (default: %(default)s)",
    )
    parser.add_argument("--all", action="store_true", help="convert all supported lists")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="write standalone files to this directory instead of merging into Rules/",
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        help="read local <name>.txt files instead of downloading",
    )
    args = parser.parse_args()

    names = list(LISTS) if args.all else [name.strip() for name in args.only.split(",") if name.strip()]
    unknown = [name for name in names if name not in LISTS]
    if unknown:
        parser.error(f"unknown list(s): {', '.join(unknown)}")

    for name in names:
        policy, desc = LISTS[name]
        source = read_source(name, args.source_dir)
        rules = []
        seen = set()
        for value in parse_payload(source):
            rule = convert_entry(value, policy)
            if rule and rule not in seen:
                seen.add(rule)
                rules.append(rule)

        if not rules:
            print(f"skip {name}: no convertible rules", file=sys.stderr)
            continue

        if args.out_dir is None:
            target_name = MERGE_TARGETS.get(name)
            if target_name:
                target = Path(__file__).resolve().parent.parent / "Rules" / target_name
                added = merge_rules(target, rules, RAW_URL.format(name=name))
                print(f"{name}: {added} new rules merged -> {target}")
            else:
                print(
                    f"skip {name}: no merge target; use --out-dir to write standalone files",
                    file=sys.stderr,
                )
            continue

        out_dir = args.out_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        header = [
            f"# NAME: Loyalsoldier {name}",
            f"# SOURCE: {REPO}",
            f"# URL: {RAW_URL.format(name=name)}",
            f"# POLICY: {policy}",
            f"# DESC: {desc}",
            f"# TOTAL: {len(rules)}",
            "",
        ]
        (out_dir / f"{name}.list").write_text("\n".join(header + rules) + "\n", encoding="utf-8")
        print(f"{name}: {len(rules)} rules -> {out_dir / f'{name}.list'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
