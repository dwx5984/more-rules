#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

"""Refresh the embedded Mihomo providers from a Loyalsoldier geosite.dat."""

import argparse
import json
from pathlib import Path
import re


CATEGORIES = ("anthropic", "category-ntp", "category-ai-!cn", "apple-music")
RULE_TYPES = ("DOMAIN-KEYWORD", "DOMAIN-REGEX", "DOMAIN-SUFFIX", "DOMAIN")
CONFIG = Path(__file__).resolve().parent / "mihomo.yaml"


def varint(data, offset):
    value = 0
    for shift in range(0, 70, 7):
        if offset == len(data):
            raise ValueError("Truncated GeoSite protobuf")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, offset
    raise ValueError("Invalid GeoSite varint")


def protobuf_fields(data):
    offset = 0
    while offset < len(data):
        tag, offset = varint(data, offset)
        number, wire_type = divmod(tag, 8)
        if wire_type == 0:
            value, offset = varint(data, offset)
        elif wire_type == 2:
            length, offset = varint(data, offset)
            end = offset + length
            if end > len(data):
                raise ValueError("Truncated GeoSite field")
            value, offset = data[offset:end], end
        else:
            raise ValueError(f"Unexpected GeoSite wire type {wire_type}")
        yield number, value


def geosite_rules(data):
    wanted = {name.upper(): name for name in CATEGORIES}
    for field, site in protobuf_fields(data):
        if field != 1:
            continue
        entries = list(protobuf_fields(site))
        name = next(value.decode("ascii") for key, value in entries if key == 1)
        if name not in wanted:
            continue
        rules = set()
        for key, domain in entries:
            if key == 2:
                fields = dict(protobuf_fields(domain))
                rule_type = RULE_TYPES[fields.get(1, 0)]
                value = fields[2].decode("utf-8")
                # Loyalsoldier's Clash apple.txt already matches +.music.apple.com.
                if name == "APPLE-MUSIC" and rule_type in {"DOMAIN", "DOMAIN-SUFFIX"}:
                    if value == "music.apple.com" or value.endswith(".music.apple.com"):
                        continue
                rules.add(f"{rule_type},{value}")
        yield wanted[name], sorted(rules)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geosite", type=Path, help="Loyalsoldier geosite.dat")
    parser.add_argument("commit", help="Commit of Loyalsoldier/v2ray-rules-dat that published the file")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("commit must be a full lowercase Git SHA")

    categories = dict(geosite_rules(args.geosite.read_bytes()))
    missing = [name for name in CATEGORIES if not categories.get(name)]
    if missing:
        parser.error(f"missing or empty category: {', '.join(missing)}")

    config = CONFIG.read_text(encoding="utf-8")
    config, marker_count = re.subn(
        r"(?m)^# GeoSite source commit: .*$", f"# GeoSite source commit: {args.commit}", config
    )
    if marker_count != 1:
        parser.error("missing or duplicate source commit marker")
    for name in CATEGORIES:
        marker = re.escape(name)
        body = "\n".join(f"      - {json.dumps(rule, ensure_ascii=False)}" for rule in categories[name])
        config, marker_count = re.subn(
            rf"(      # BEGIN GENERATED {marker}\n).*?(\n?      # END GENERATED {marker})",
            lambda match: f"{match[1]}{body}\n{match[2].lstrip(chr(10))}",
            config,
            flags=re.DOTALL,
        )
        if marker_count != 1:
            parser.error(f"missing or duplicate YAML markers for {name}")
    CONFIG.write_text(config, encoding="utf-8")
    print(", ".join(f"{name}: {len(categories[name])}" for name in CATEGORIES))


if __name__ == "__main__":
    main()
