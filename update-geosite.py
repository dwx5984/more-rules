#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

"""Refresh the embedded Mihomo providers from a Loyalsoldier geosite.dat."""

import argparse
import json
from pathlib import Path
import re


PROVIDERS = {
    "anthropic": ("anthropic",),
    "category-ntp": ("category-ntp",),
    "category-ai-!cn": ("category-ai-!cn",),
    "streaming": (
        "apple-music", "apple-tvplus", "disney", "hbo", "netflix",
        "primevideo", "spotify", "tiktok", "twitch", "youtube",
    ),
    "telegram": ("telegram",),
    "google-services": ("google",),
    "apple-services": ("apple",),
    "microsoft-services": ("microsoft",),
    "games-cn": ("category-games@cn",),
    "games": ("category-games-!cn",),
}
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
    wanted = {}
    results = {}
    for source in set().union(*PROVIDERS.values()):
        name, _, attribute = source.partition("@")
        wanted.setdefault(name.upper(), {})[source] = attribute.encode("ascii")
        results[source] = set()

    for field, site in protobuf_fields(data):
        if field != 1:
            continue
        entries = list(protobuf_fields(site))
        name = next(value.decode("ascii") for key, value in entries if key == 1)
        if name not in wanted:
            continue
        for key, domain in entries:
            if key != 2:
                continue
            domain_fields = list(protobuf_fields(domain))
            fields = dict(domain_fields)
            rule_type = RULE_TYPES[fields.get(1, 0)]
            rule = f"{rule_type},{fields[2].decode('utf-8')}"
            attributes = {
                value for field, entry in domain_fields if field == 3
                for subfield, value in protobuf_fields(entry) if subfield == 1
            }
            for source, attribute in wanted[name].items():
                if not attribute or attribute in attributes:
                    results[source].add(rule)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geosite", type=Path, help="Loyalsoldier geosite.dat")
    parser.add_argument("commit", help="Commit of Loyalsoldier/v2ray-rules-dat that published the file")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("commit must be a full lowercase Git SHA")

    source_rules = geosite_rules(args.geosite.read_bytes())
    missing = sorted(name for name, rules in source_rules.items() if not rules)
    if missing:
        parser.error(f"missing or empty category: {', '.join(missing)}")
    providers = {
        name: sorted(set().union(*(source_rules[source] for source in sources)))
        for name, sources in PROVIDERS.items()
    }

    config = CONFIG.read_text(encoding="utf-8")
    config, marker_count = re.subn(
        r"(?m)^# GeoSite source commit: .*$", f"# GeoSite source commit: {args.commit}", config
    )
    if marker_count != 1:
        parser.error("missing or duplicate source commit marker")
    for name, rules in providers.items():
        marker = re.escape(name)
        body = "\n".join(f"      - {json.dumps(rule, ensure_ascii=False)}" for rule in rules)
        config, marker_count = re.subn(
            rf"(      # BEGIN GENERATED {marker}\n).*?(\n?      # END GENERATED {marker})",
            lambda match: f"{match[1]}{body}\n{match[2].lstrip(chr(10))}",
            config,
            flags=re.DOTALL,
        )
        if marker_count != 1:
            parser.error(f"missing or duplicate YAML markers for {name}")
    CONFIG.write_text(config, encoding="utf-8")
    print(", ".join(f"{name}: {len(rules)}" for name, rules in providers.items()))


if __name__ == "__main__":
    main()
