#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

"""Pin the strict Mihomo rule sources and convert its routing to Shadowrocket."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from ipaddress import ip_network
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import yaml


ROOT = Path(__file__).resolve().parent
BEGIN = "# BEGIN GENERATED RULES"
END = "# END GENERATED RULES"
MAIN_GROUP = "代理节点"
AI_REGEX = r"^chatgpt-async-webps-prod-\S+-\d+\.webpubsub\.azure\.com$"
HOST = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*")
PROCESS_RULES = {"PROCESS-NAME", "PROCESS-PATH", "PROCESS-NAME-WILDCARD", "PROCESS-PATH-WILDCARD",
                 "PROCESS-NAME-REGEX", "PROCESS-PATH-REGEX"}
PROCESS_AND_PREFIXES = tuple(f"AND,(({kind}," for kind in PROCESS_RULES)
BUILTINS = {"DIRECT", "PROXY", "REJECT"}
DOMAIN_RULES = {"DOMAIN", "DOMAIN-SUFFIX"}
IP_RULES = {"IP-CIDR", "IP-CIDR6", "GEOIP"}
REPO = "dwx5984/more-rules"


def commit_sha(value):
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise argparse.ArgumentTypeError("expected a full lowercase Git commit SHA")
    return value


def github_source(url):
    parts = urlsplit(url)
    if parts.scheme != "https":
        return None
    if parts.netloc == "raw.githubusercontent.com":
        owner, repo, tail = parts.path.lstrip("/").split("/", 2)
        ref, path = tail.removeprefix("refs/heads/").split("/", 1)
        return f"{owner}/{repo}", ref, path
    if parts.netloc == "cdn.jsdelivr.net" and parts.path.startswith("/gh/"):
        owner, repo_ref, path = parts.path.removeprefix("/gh/").split("/", 2)
        repo, separator, ref = repo_ref.partition("@")
        if separator:
            return f"{owner}/{repo}", ref, path
    return None


def pin_strict_sources(text, config, args):
    commits = {"loyalsoldier/clash-rules": args.clash_commit, "metacubex/meta-rules-dat": args.meta_commit}
    urls = {p["url"] for p in config.get("rule-providers", {}).values() if p["type"] == "http"}
    for url in urls:
        source = github_source(url)
        if source is None:
            continue
        repo, _, path = source
        if repo.lower() not in commits:
            continue
        commit = commits[repo.lower()]
        if urlsplit(url).netloc == "cdn.jsdelivr.net":
            pinned = f"https://cdn.jsdelivr.net/gh/{repo}@{commit}/{path}"
        else:
            pinned = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
        # Edit only provider URL lines to preserve comments and the template's formatting.
        text, count = re.subn(rf"(?m)^([ \t]+url:[ \t]*['\"]?){re.escape(url)}(?=['\"]?(?:[ \t]*(?:#.*)?)$)",
                              lambda match: match[1] + pinned, text)
        if not count:
            raise ValueError(f"cannot update provider URL {url}")

    if f"# GeoSite source commit: {args.geosite_commit}\n" not in text:
        raise ValueError("strict template was not generated from the requested GeoSite commit")
    for prefix, commit in (("# Clash rule source commit:", args.clash_commit),
                           ("# MetaCubeX source commit:", args.meta_commit)):
        text, count = re.subn(rf"(?m)^{re.escape(prefix)}.*$", f"{prefix} {commit}", text)
        if count != 1:
            raise ValueError(f"missing or duplicate {prefix!r} marker")
    return text


def fetch(url, target):
    subprocess.run([
        "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "3",
        "--connect-timeout", "15", "--max-time", "90", "--output", str(target), url,
    ], check=True)


def load_rules(provider, args, downloads, root):
    kind = provider["type"]
    if kind == "inline":
        return provider["payload"]
    if kind == "file":
        source = root / provider["path"]
    elif kind == "http":
        url = provider["url"]
        repo = github_source(url)
        if repo and repo[0].lower() == REPO and repo[1] == "main":
            # Files built in the same workflow must be read before they are published to main.
            source = root / repo[2]
            if not source.resolve().is_relative_to(root.resolve()):
                raise ValueError(f"invalid repository rule path in {url}")
        else:
            source = downloads / "source"
            fetch(url, source)
    else:
        raise ValueError(f"unsupported rule provider type {kind!r}")

    file_format = provider.get("format", "yaml")
    if file_format == "mrs":
        output = downloads / "domains"
        subprocess.run([str(args.mihomo), "convert-ruleset", provider["behavior"], "mrs",
                        str(source), str(output)], check=True)
        return output.read_text(encoding="utf-8").splitlines()
    content = source.read_text(encoding="utf-8")
    if file_format == "yaml":
        if source == root / "ruleset/overseas-ai.yaml" and (
            f"# Loyalsoldier GeoSite category-ai-!cn: {args.geosite_commit}\n" not in content
        ):
            raise ValueError("overseas AI rules were not generated from the requested GeoSite commit")
        return yaml.safe_load(content)["payload"]
    if file_format == "text":
        return [line for raw in content.splitlines() if (line := raw.strip()) and not line.startswith("#")]
    raise ValueError(f"unsupported rule format {file_format!r}")


def group_names(config):
    names = {group["name"]: group["name"] for group in config.get("proxy-groups", ())}
    if "PROXY" in names:
        if MAIN_GROUP in names:
            raise ValueError(f"Shadowrocket group name {MAIN_GROUP!r} is already used")
        names["PROXY"] = MAIN_GROUP
    return names


def proxy_groups(config, names):
    for group in config.get("proxy-groups", ()):
        kind, name = group["type"], names[group["name"]]
        if kind not in {"select", "fallback", "url-test"}:
            raise ValueError(f"unsupported Shadowrocket group type {kind!r} in {name}")
        members = group.get("proxies", [])
        options = []
        if group.get("include-all-proxies") or group.get("include-all"):
            exclude = group.get("exclude-type", "").split("|")
            if kind == "fallback" and members[:1] == ["REJECT"] and group.get("empty-fallback") == "REJECT":
                # Shadowrocket's automatic group has its own health and empty-group handling.
                members = members[1:]
                exclude.append("Reject")
            excluded = "|".join(re.escape(value.lower()) for value in exclude if value)
            pattern = f"^(?!(?i:{excluded})$).+" if excluded else ".+"
            options.append(f"policy-regex-filter={pattern}")
        members = [names.get(member, member) for member in members]
        if kind == "select" and members:
            options.append(f"policy-select-name={members[0]}")
        if kind != "select":
            if "interval" in group:
                options.append(f"interval={group['interval']}")
            if "timeout" in group:
                options.append(f"timeout={(group['timeout'] + 999) // 1000}")
            if "url" in group:
                options.append(f"url={group['url']}")
        yield f"{name} = {','.join([kind, *members, *options])}"


def convert_condition(value, behavior):
    if behavior == "domain":
        if value.startswith("+."):
            return "DOMAIN-SUFFIX", value[2:], []
        if value.startswith("."):
            if not HOST.fullmatch(value[1:]):
                raise ValueError(f"invalid domain suffix {value!r}")
            return "DOMAIN-WILDCARD", "*" + value, []
        return "DOMAIN", value, []
    if behavior == "ipcidr":
        network = ip_network(value)
        return ("IP-CIDR" if network.version == 4 else "IP-CIDR6"), str(network), []
    if behavior != "classical":
        raise ValueError(f"unsupported rule behavior {behavior!r}")

    kind, host, *flags = (part.strip() for part in value.split(","))
    if (kind, host) == ("DOMAIN-REGEX", AI_REGEX):
        return "DOMAIN-WILDCARD", "chatgpt-async-webps-prod-?*-?*.webpubsub.azure.com", flags
    if kind in IP_RULES - {"GEOIP"}:
        network = ip_network(host)
        return ("IP-CIDR" if network.version == 4 else "IP-CIDR6"), str(network), flags
    if kind not in DOMAIN_RULES | IP_RULES | PROCESS_RULES | {"DOMAIN-KEYWORD"}:
        raise ValueError(f"unsupported rule {value!r}")
    return kind, host, flags


def parents(host):
    while host:
        yield host
        host = host.partition(".")[2]


def rule_blocks(config, payloads, names):
    used_providers = set()
    for line in config["rules"]:
        kind, value, *options = (part.strip() for part in line.split(","))
        if kind == "MATCH":
            if options:
                raise ValueError(f"unsupported options on final rule for {value!r}")
            local = names.get(value, value)
            if value not in names and value not in BUILTINS:
                raise ValueError(f"undefined policy {value!r}")
            # Shadowrocket has one FINAL, and handles rejected UDP in [General].
            yield "", local, (), [("FINAL", "", [])]
            return

        policy, *flags = options
        if policy not in names and policy not in BUILTINS:
            raise ValueError(f"undefined policy {policy!r}")
        if kind == "RULE-SET":
            provider_key = (value, tuple(flags))
            if provider_key in used_providers:
                continue
            used_providers.add(provider_key)
            payload = payloads[value]
            if not isinstance(payload, list) or not payload or any(not isinstance(row, str) for row in payload):
                raise ValueError(f"missing or invalid rules in {value}")
            behavior = config["rule-providers"][value]["behavior"]
            # A required process match cannot be expressed in Shadowrocket.
            # Omit the whole conjunction so shared WebKit hosts stay scoped to macOS.
            rows = [convert_condition(row, behavior) for row in payload
                    if not (behavior == "classical" and row.startswith(PROCESS_AND_PREFIXES))]
            if rows:
                yield value, names.get(policy, policy), flags, rows
        else:
            yield "", names.get(policy, policy), flags, [convert_condition(f"{kind},{value}", "classical")]
    raise ValueError("missing Mihomo MATCH rule")


def render_rules(config, payloads, names):
    earlier_suffixes, earlier_exact, seen = set(), set(), set()
    for name, policy, flags, rules in rule_blocks(config, payloads, names):
        if rules[0][0] == "FINAL":
            yield f"FINAL,{policy}"
            return
        rules = [(kind, host, extra) for kind, host, extra in rules if kind not in PROCESS_RULES]
        if not rules:
            continue
        if name:
            yield f"\n# {name}"
        block_suffixes = {host for kind, host, _ in rules if kind == "DOMAIN-SUFFIX"}
        for kind, host, extra in rules:
            if kind in DOMAIN_RULES | {"DOMAIN-KEYWORD"} and not HOST.fullmatch(host):
                raise ValueError(f"invalid domain {host!r} in {name or 'rules'}")
            if kind in DOMAIN_RULES:
                if any(parent in earlier_suffixes for parent in parents(host)):
                    continue
                if any(parent in block_suffixes for parent in parents(host.partition(".")[2])):
                    continue
                if kind == "DOMAIN":
                    if host in earlier_exact or host in block_suffixes:
                        continue
                    earlier_exact.add(host)
                elif host in earlier_exact:
                    # The earlier exact match wins at the root, the later policy covers subdomains.
                    kind, host = "DOMAIN-WILDCARD", "*." + host
                else:
                    earlier_suffixes.add(host)
            rule_flags = tuple(dict.fromkeys([*extra, *flags]))
            if rule_flags and not (kind in IP_RULES and rule_flags == ("no-resolve",)):
                raise ValueError(f"unsupported flags {rule_flags!r} for {kind},{host}")
            key = (kind, host, rule_flags)
            if key not in seen:
                seen.add(key)
                yield ",".join([kind, host, policy, *rule_flags])


def refresh_config(text, config, payloads, args):
    if text.splitlines().count(BEGIN) != 1 or text.splitlines().count(END) != 1:
        raise ValueError("missing or duplicate Shadowrocket generated rule markers")
    prefix, previous = text.split(BEGIN + "\n", 1)
    _, suffix = previous.split(END + "\n", 1)
    general, group_section = prefix.split("\n[Proxy Group]\n", 1)
    _, rule_header = group_section.split("\n[Rule]\n", 1)
    names = group_names(config)
    groups = "\n".join(proxy_groups(config, names))
    provenance = [
        f"# Loyalsoldier GeoSite {args.geosite_commit}",
        f"# Loyalsoldier Clash {args.clash_commit}",
        f"# MetaCubeX GeoSite {args.meta_commit}",
    ]
    return "\n".join([
        f"{general}\n[Proxy Group]\n{groups}\n\n[Rule]\n{rule_header}{BEGIN}",
        *provenance, *render_rules(config, payloads, names), END, suffix,
    ])


def write_changed(path, original, refreshed):
    if original != refreshed:
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            staged.write_text(refreshed, encoding="utf-8")
            staged.replace(path)
        print(f"Updated {path.name}.")
    else:
        print(f"{path.name} is already current.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geosite-commit", required=True, type=commit_sha)
    parser.add_argument("--clash-commit", required=True, type=commit_sha)
    parser.add_argument("--meta-commit", required=True, type=commit_sha)
    parser.add_argument("--mihomo", required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--template", type=Path, default=ROOT / "mihomo-ai-strict.yaml")
    parser.add_argument("--config", type=Path, default=ROOT / "shadowrocket-ai-strict.conf")
    args = parser.parse_args()

    original_mihomo = args.template.read_text(encoding="utf-8")
    original_sr = args.config.read_text(encoding="utf-8")
    mihomo = pin_strict_sources(original_mihomo, yaml.safe_load(original_mihomo), args)
    config = yaml.safe_load(mihomo)
    providers = config.get("rule-providers", {})
    fields = ([part.strip() for part in line.split(",", 2)] for line in config["rules"])
    referenced = dict.fromkeys(value for kind, value, *_ in fields if kind == "RULE-SET")
    with TemporaryDirectory(prefix="shadowrocket-rules-") as directory:
        def load(item):
            index, name = item
            folder = Path(directory) / str(index)
            folder.mkdir()
            return name, load_rules(providers[name], args, folder, args.template.parent)

        with ThreadPoolExecutor(max_workers=8) as pool:
            payloads = dict(pool.map(load, enumerate(referenced)))

    shadowrocket = refresh_config(original_sr, config, payloads, args)
    write_changed(args.template, original_mihomo, mihomo)
    write_changed(args.config, original_sr, shadowrocket)


if __name__ == "__main__":
    main()
