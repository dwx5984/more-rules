#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

"""Refresh the embedded Shadowrocket rules using the current GeoSite build and pinned rulesets."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from ipaddress import ip_network
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import yaml


ROOT = Path(__file__).resolve().parent
BEGIN = "# BEGIN GENERATED RULES"
END = "# END GENERATED RULES"
DEFAULT_POLICY = "代理节点"
AI_REGEX = r"^chatgpt-async-webps-prod-\S+-\d+\.webpubsub\.azure\.com$"
HOST = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*")

# Shadowrocket uses the policy order of its initial conversion from mihomo-ai-strict.yaml.
# None marks a single rule. All other entries refer to lists expanded in place.
ROUTING = (
    ("classical", "overseas-ai", "AI服务"),
    (None, "DOMAIN-SUFFIX,apple.com", "苹果服务"),
    ("domain", "icloud", "苹果服务"),
    ("domain", "apple", "苹果服务"),
    ("classical", "apple-music", "苹果服务"),
    ("domain", "metacubex-google", "google"),
    ("domain", "metacubex-github", "github"),
    ("domain", "metacubex-telegram", "telegram"),
    ("domain", "metacubex-twitter", "twitter"),
    ("domain", "metacubex-facebook", "facebook"),
    ("domain", "metacubex-instagram", "facebook"),
    ("domain", "metacubex-docker", DEFAULT_POLICY),
    ("domain", "metacubex-huggingface", DEFAULT_POLICY),
    ("domain", "metacubex-reddit", DEFAULT_POLICY),
    (None, "DOMAIN,clash.razord.top", "DIRECT"),
    (None, "DOMAIN,yacd.haishan.me", "DIRECT"),
    ("domain", "private", "DIRECT"),
    ("domain", "direct", "DIRECT"),
    ("ipcidr", "lancidr", "DIRECT"),
    ("ipcidr", "cncidr", "DIRECT"),
    (None, "GEOIP,LAN", "DIRECT"),
    (None, "GEOIP,CN", "DIRECT"),
)


def commit_sha(value):
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise argparse.ArgumentTypeError("expected a full lowercase Git commit SHA")
    return value


def fetch(url, target):
    subprocess.run([
        "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "3",
        "--connect-timeout", "15", "--max-time", "90", "--output", str(target), url,
    ], check=True)


def load_rules(behavior, name, args, downloads):
    if name == "overseas-ai":
        source = ROOT / "ruleset/overseas-ai.yaml"
        content = source.read_text(encoding="utf-8")
        if f"# Loyalsoldier GeoSite category-ai-!cn: {args.geosite_commit}\n" not in content:
            raise ValueError(f"{source.name} was not generated from the requested GeoSite commit")
        return yaml.safe_load(content)["payload"]

    if name == "apple-music":
        content = (ROOT / "mihomo.yaml").read_text(encoding="utf-8")
        if f"# GeoSite source commit: {args.geosite_commit}\n" not in content:
            raise ValueError("mihomo.yaml was not generated from the requested GeoSite commit")
        return yaml.safe_load(content)["rule-providers"][name]["payload"]

    if name == "direct" or name.startswith("metacubex-"):
        source = ROOT / "ruleset/loyalsoldier-direct.mrs"
        if name != "direct":
            category = name.removeprefix("metacubex-")
            source = downloads / f"{name}.mrs"
            fetch(f"https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/{args.meta_commit}"
                  f"/geo/geosite/{category}.mrs", source)
        output = downloads / f"{name}.list"
        subprocess.run([str(args.mihomo), "convert-ruleset", behavior, "mrs", str(source), str(output)], check=True)
        return output.read_text(encoding="utf-8").splitlines()

    source = downloads / f"{name}.txt"
    fetch(f"https://raw.githubusercontent.com/Loyalsoldier/clash-rules/{args.clash_commit}/{name}.txt", source)
    return yaml.safe_load(source.read_text(encoding="utf-8"))["payload"]


def condition(value, behavior):
    if behavior == "domain":
        if value.startswith("+."):
            return "DOMAIN-SUFFIX", value[2:]
        if value.startswith("."):
            if not HOST.fullmatch(value[1:]):
                raise ValueError(f"invalid domain suffix {value!r}")
            return "DOMAIN-WILDCARD", "*" + value
        return "DOMAIN", value
    if behavior == "ipcidr":
        network = ip_network(value)
        return ("IP-CIDR" if network.version == 4 else "IP-CIDR6"), str(network)

    kind, host = value.split(",", 1)
    if (kind, host) == ("DOMAIN-REGEX", AI_REGEX):
        return "DOMAIN-WILDCARD", "chatgpt-async-webps-prod-?*-?*.webpubsub.azure.com"
    if kind not in {"DOMAIN", "DOMAIN-SUFFIX", "GEOIP"}:
        raise ValueError(f"unsupported rule {value!r}")
    return kind, host


def parents(host):
    while host:
        yield host
        host = host.partition(".")[2]


def render_rules(payloads, policies):
    earlier_suffixes, earlier_exact, seen = set(), set(), set()
    for behavior, name, policy in ROUTING:
        if policy not in policies:
            raise ValueError(f"undefined Shadowrocket policy {policy!r}")
        if behavior is None:
            entries = [name]
        else:
            entries = payloads[name]
            if not isinstance(entries, list) or not entries or any(not isinstance(value, str) for value in entries):
                raise ValueError(f"missing or invalid rules in {name}")
            yield f"\n# {name}"
        rules = [condition(entry, behavior) for entry in entries]
        block_suffixes = {host for kind, host in rules if kind == "DOMAIN-SUFFIX"}
        for kind, host in rules:
            if kind in {"DOMAIN", "DOMAIN-SUFFIX"} and not HOST.fullmatch(host):
                raise ValueError(f"invalid domain {host!r} in {name}")
            if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
                if any(parent in earlier_suffixes for parent in parents(host)):
                    continue
                if any(parent in block_suffixes for parent in parents(host.partition(".")[2])):
                    continue
                if kind == "DOMAIN":
                    if host in earlier_exact or host in block_suffixes:
                        continue
                    earlier_exact.add(host)
                elif host in earlier_exact:
                    # Shadowrocket keeps one rule for an identical domain value. Preserve the earlier
                    # exact match and apply the later suffix policy only to its subdomains.
                    kind, host = "DOMAIN-WILDCARD", "*." + host
                else:
                    earlier_suffixes.add(host)
            if (kind, host) in seen:
                continue
            seen.add((kind, host))
            flag = ",no-resolve" if kind in {"IP-CIDR", "IP-CIDR6", "GEOIP"} else ""
            yield f"{kind},{host},{policy}{flag}"
    yield f"FINAL,{DEFAULT_POLICY}"


def refresh_config(text, payloads, args):
    if text.splitlines().count(BEGIN) != 1 or text.splitlines().count(END) != 1:
        raise ValueError("missing or duplicate Shadowrocket generated rule markers")
    prefix, previous = text.split(BEGIN + "\n", 1)
    _, suffix = previous.split(END + "\n", 1)
    groups = prefix.split("\n[Proxy Group]\n", 1)[1].split("\n[Rule]\n", 1)[0]
    policies = {"DIRECT"} | {
        line.split("=", 1)[0].strip() for line in groups.splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    }
    provenance = [
        f"# Loyalsoldier GeoSite {args.geosite_commit}",
        f"# Loyalsoldier Clash {args.clash_commit}",
        f"# MetaCubeX GeoSite {args.meta_commit}",
    ]
    return "\n".join([prefix + BEGIN, *provenance, *render_rules(payloads, policies), END, suffix])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geosite-commit", required=True, type=commit_sha)
    parser.add_argument("--clash-commit", required=True, type=commit_sha)
    parser.add_argument("--meta-commit", required=True, type=commit_sha)
    parser.add_argument("--mihomo", required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--config", type=Path, default=ROOT / "shadowrocket-ai-strict.conf")
    args = parser.parse_args()

    original = args.config.read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="shadowrocket-rules-") as directory:
        downloads = Path(directory)
        providers = [(behavior, name) for behavior, name, _ in ROUTING if behavior is not None]

        def load(provider):
            behavior, name = provider
            return name, load_rules(behavior, name, args, downloads)

        with ThreadPoolExecutor(max_workers=8) as pool:
            payloads = dict(pool.map(load, providers))

    refreshed = refresh_config(original, payloads, args)
    if refreshed == original:
        print(f"{args.config.name} is already current.")
        return
    with TemporaryDirectory(dir=args.config.parent) as directory:
        staged = Path(directory) / args.config.name
        staged.write_text(refreshed, encoding="utf-8")
        staged.replace(args.config)
    print(f"Updated {args.config.name}.")


if __name__ == "__main__":
    main()
