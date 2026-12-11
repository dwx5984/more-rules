#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

"""根据 Loyalsoldier GeoSite 和第三方 AI 清单生成 Mihomo 规则。

海外 AI 规则以 GeoSite 的 category-ai-!cn 为基础，补充第三方域名，过滤国产 AI 后去重，
输出到 ruleset/overseas-ai.yaml。默认还刷新 mihomo.yaml 中的 GeoSite 内联分类和严格版的
Apple Music 列表。手动运行时可加 --ai-only，仅重生成独立的海外 AI 文件。
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
import json
from pathlib import Path
import re
from urllib.request import urlopen


AI_CATEGORY = "category-ai-!cn"
INLINE_CATEGORIES = ("anthropic", "category-ntp", "apple-music")
CATEGORIES = INLINE_CATEGORIES + (AI_CATEGORY,)
GITHUB_RAW = "https://raw.githubusercontent.com/"
# 每个仓库选一个独立的 AI 规则文件。HEAD 指向仓库默认分支，ruleset 和 release 指向发布分支。
# 定时任务会重新读取这些地址。替换来源时选用纯文本清单或带顶层 payload 的 Mihomo YAML。
AI_SOURCES = (
    "Accademia/Additional_Rule_For_Clash/HEAD/Gemini/Gemini.yaml",
    "E-R-Butch/ACL4SSR-Redux/HEAD/Rules/Ruleset/Active/Grok.list",
    "F5GO/F5GO-Mihomo-stuff/HEAD/domains-list/google_ai.yaml",
    "QuixoticHeart/rule-set/ruleset/meta/ai.list",
    "RanFR/Rules/HEAD/Clash/AI.yaml",
    "Sor85/claude-ruleset/HEAD/clash/claude.list",
    "TannayeJ/ai-vendor-rules/HEAD/generated/clash/all-ai-global.yaml",
    "VPSDance/ai-proxy-rules/HEAD/rules/clash/global.yaml",
    "finalSddd/ai-proxy-rules/HEAD/rules/clash/ai-all.yaml",
    "ma-wenqian/ai-proxy-rules/HEAD/Clash/ai-proxy.yaml",
    "openxbond/rules/HEAD/clash-yaml/AI.yaml",
    "storevip/Quantumult-X-Rules/HEAD/AI-Clash.yaml",
    "styrigx/mihomo-rules/release/geosite/ai.yaml",
    "wenjinliuu/Lane/HEAD/dist/clash-verge-rev/rules/ai.list",
    "zfdang/clash-ruleset-ai-providers/HEAD/rules/ai-providers.yaml",
)
# 从同一份 geosite.dat 读取这些分类，与基础 AI 清单一起更新。
# bytedance-ai-!cn 收录字节跳动产品的国际入口，因此这里把它用于排除。
AI_EXCLUSION_CATEGORIES = ("category-ai-cn", "bytedance-ai-!cn", "manus", "youmind")
# 在上游排除分类之外，补充已确认的国产 AI 国际域名后缀。
AI_EXCLUSION_SUFFIXES = (
    # 字节跳动国际产品共用的接口、静态资源和遥测域名。
    "bytedance.com",
    "bytedapm.com",
    "bytednsdoc.com",
    "byteintlapi.com",
    "bytelemon.com",
    "byteoversea.com",
    "ibyteimg.com",
    "zijieapi.com",
    # 其余已确认的产品国际域名。填写主域名即可覆盖它的子域名。
    "dify.ai",
    "heygen.com",
    "kimi.ai",
    "klingai.com",
    "lovart.ai",
    "minimax.io",
    "moonshot.ai",
    "qoder.com",
    "qwen.ai",
    "qwenlm.ai",
    "tapnow.ai",
    "tripo3d.ai",
    "vidu.com",
)
# 第三方 AI 清单有时会收录整站搜索、社交、云服务或支付域名。
# 这道过滤只用于补充来源，使这些公共域名继续由原有分流处理。
AI_SHARED_DOMAINS = frozenset("""
    1e100.net 2mdn.net akamaihd.net algolia.net amazonaws.com apple.com app-measurement.com
    app-measurement.net apple-dns.net apple-relay.fastly-edge.com appcenter.ms auth0.com aws.dev awsapps.com
    awsstatic.com azure.com azureedge.net azurewebsites.net bing.com bing.net bingapis.com
    binginternal.com bingstatic.com cloudflare.com cloudflareinsights.com cn doubleclick.net
    facebook.com facebook.net fbcdn.net g.co ggpht.com github.com goo.gl google.com googleapis.com
    google-analytics.com googletagmanager.com googletagservices.com googleusercontent.com gstatic.com
    gvt0.com gvt1.com gvt2.com gvt3.com icloud.com identrust.com imgix.net intercom.io intercomcdn.com
    launchdarkly.com lcicat.org lcicollections.org live.com livekit.cloud meta.com microsoft.com
    microsoft.net microsoftapp.net modelcontextprotocol.com modelcontextprotocol.io modelcontextprotocol.net
    msn.com msftstatic.com mzstatic.com observeit.net office.com office.net pki.goog recaptcha.net
    segment.com segment.io sentry.io skk.moe statsig.com statsigapi.net stripe.com twitter.com twimg.com
    uservoice.com windows.net wp.com youtu.be youtube.com youtube-nocookie.com yt.be ytimg.com
""".split())
# 经核对的 AI 专用主机可以使用共享父域。生成时固定为精确 DOMAIN 规则。
AI_HOSTS_ON_SHARED_DOMAINS = {
    "ai.azure.com",
    "aiplatform.googleapis.com",
    "antigravity.google.com",
    "daily-cloudcode-pa.sandbox.googleapis.com",
}
# 元组下标对应 GeoSite protobuf 的 Domain.Type 枚举值。
RULE_TYPES = ("DOMAIN-KEYWORD", "DOMAIN-REGEX", "DOMAIN-SUFFIX", "DOMAIN")
DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX"}
HOSTNAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}")
CONFIG = Path(__file__).resolve().parent / "mihomo.yaml"
STRICT_CONFIG = CONFIG.with_name("mihomo-ai-strict.yaml")
AI_CONFIG = CONFIG.parent / "ruleset" / "overseas-ai.yaml"


def varint(data, offset):
    """读取 protobuf 的变长整数，返回解码值和下一个字节的偏移。"""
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
    """遍历 GeoSite 使用的整数和长度限定字段。"""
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
    """提取需要输出的分类和用于判定国产 AI 的辅助分类。"""
    wanted = {name.upper(): name for name in CATEGORIES + AI_EXCLUSION_CATEGORIES}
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
                # Loyalsoldier 的 Clash apple.txt 已覆盖 music.apple.com 及其子域名。
                if name == "APPLE-MUSIC" and rule_type in {"DOMAIN", "DOMAIN-SUFFIX"}:
                    if value == "music.apple.com" or value.endswith(".music.apple.com"):
                        continue
                rules.add(f"{rule_type},{value}")
        yield wanted[name], sorted(rules)


def domain_parents(host):
    """从完整主机名开始按 DNS 标签向上遍历，如 api.example.com、example.com、com。"""
    while host:
        yield host
        host = host.partition(".")[2]


def filter_ai_rules(rules, categories):
    """对合并后的域名规则应用国产 AI 排除分类和人工补充后缀。"""
    excluded_hosts = set()
    excluded_suffixes = set(AI_EXCLUSION_SUFFIXES)
    for name in AI_EXCLUSION_CATEGORIES:
        for rule in categories.get(name, ()):
            rule_type, host = rule.split(",", 1)
            if rule_type == "DOMAIN":
                excluded_hosts.add(host.lower().rstrip("."))
            elif rule_type == "DOMAIN-SUFFIX":
                excluded_suffixes.add(host.lower().rstrip("."))

    # 排除 api.shared.example 后，也要移除会把它重新纳入的 DOMAIN-SUFFIX,shared.example。
    # 该父域下的其他精确主机，例如 global.shared.example，仍可各自匹配。
    excluded_ancestors = {
        parent for host in excluded_hosts | excluded_suffixes for parent in domain_parents(host)
    }
    for rule in rules:
        rule_type, host = rule.split(",", 1)
        host = host.lower().rstrip(".")
        if rule_type in DOMAIN_TYPES and (
            host in excluded_hosts
            or any(parent in excluded_suffixes for parent in domain_parents(host))
            or (rule_type == "DOMAIN-SUFFIX" and host in excluded_ancestors)
        ):
            continue
        yield rule


def parse_ai_source(source, content):
    """将第三方清单里的精确域名和域名后缀转换成统一的 Mihomo 写法。"""
    if source.endswith((".yaml", ".yml")):
        # 只读取顶层 payload 下的逐行规则，遇到下一项顶层配置时结束读取。
        parts = re.split(r"^payload:[ \t]*(?:#.*)?\r?$", content, maxsplit=1, flags=re.M)
        if len(parts) != 2:
            raise ValueError("missing YAML payload")
        _, content = parts
        content = re.split(r"^[\w-]+:", content, maxsplit=1, flags=re.M)[0]

    rules = set()
    for line in content.splitlines():
        line = line.partition("#")[0].strip().removeprefix("- ").strip().strip("'\"")
        rule_type, separator, host = line.partition(",")
        if separator:
            rule_type = rule_type.strip().upper()
        elif line.startswith("+."):
            rule_type, host = "DOMAIN-SUFFIX", line[2:]
        else:
            rule_type, host = "DOMAIN", line
        # 统一大小写和尾部根域点。补充来源中的关键词、正则、IP 与进程规则不参与合并。
        host = host.strip().lower().rstrip(".")
        if rule_type not in DOMAIN_TYPES or not HOSTNAME.fullmatch(host):
            continue
        if host in AI_HOSTS_ON_SHARED_DOMAINS:
            rules.add(f"DOMAIN,{host}")
        elif AI_SHARED_DOMAINS.isdisjoint(domain_parents(host)):
            rules.add(f"{rule_type},{host}")
    return rules


def download_ai_source(source):
    """下载单个补充来源。下载失败、格式错误或空清单时记录原因并跳过。"""
    try:
        with urlopen(GITHUB_RAW + source, timeout=15) as response:
            rules = parse_ai_source(source, response.read().decode("utf-8-sig"))
        if not rules:
            raise ValueError("no usable domain rules")
    except (OSError, ValueError, HTTPException) as error:
        print(f"Skipping AI source {source}: {error}")
        return set()
    return rules


def deduplicate_ai_rules(rules):
    """移除已被域名后缀覆盖的精确规则和更窄的后缀，按固定顺序输出。"""
    suffixes = {rule.split(",", 1)[1] for rule in rules if rule.startswith("DOMAIN-SUFFIX,")}
    for rule in sorted(rules):
        rule_type, host = rule.split(",", 1)
        if rule_type in DOMAIN_TYPES:
            parents = domain_parents(host)
            if rule_type == "DOMAIN-SUFFIX":
                # 后缀规则只能被父域后缀替代，不能把它自己算成重复。
                next(parents)
            if any(parent in suffixes for parent in parents):
                continue
        yield rule


def generate_ai_config(categories, commit):
    """并发读取补充来源，合并后先过滤国产域名，再按匹配范围去重。"""
    with ThreadPoolExecutor(max_workers=8) as pool:
        sources = list(pool.map(download_ai_source, AI_SOURCES))
    # 下载失败的来源返回空集合。即使所有补充来源都失败，也能从 GeoSite 生成基础清单。
    base = set(categories[AI_CATEGORY])
    merged = base.union(*sources)
    filtered = set(filter_ai_rules(merged, categories))
    rules = list(deduplicate_ai_rules(filtered))
    header = [
        "# SPDX-License-Identifier: GPL-3.0-only",
        "# Generated by update-geosite.py. See THIRD-PARTY-NOTICES.md for attribution.",
        f"# Loyalsoldier GeoSite category-ai-!cn: {commit}",
        "# Supplemental sources used in this build:",
    ]
    # 文件头记录实际采用的 GeoSite 提交及本轮成功读取的来源，便于核对规则来源。
    header.extend(f"# {GITHUB_RAW}{source}" for source, entries in zip(AI_SOURCES, sources) if entries)
    body = [f"  - {json.dumps(rule, ensure_ascii=False)}" for rule in rules]
    successful = sum(bool(entries) for entries in sources)
    print(f"{AI_CATEGORY}: {len(rules)} rules from GeoSite and {successful}/{len(AI_SOURCES)} supplemental sources; "
          f"excluded {len(merged - filtered)} domestic rules")
    return "\n".join([*header, "payload:", *body, ""])


def refresh_inline(config, categories, names, commit):
    config, marker_count = re.subn(
        r"(?m)^# GeoSite source commit: .*$", f"# GeoSite source commit: {commit}", config
    )
    if marker_count != 1:
        raise ValueError("missing or duplicate GeoSite source commit marker")
    for name in names:
        marker = re.escape(name)
        body = "\n".join(f"      - {json.dumps(rule, ensure_ascii=False)}" for rule in categories[name])
        config, marker_count = re.subn(
            rf"(      # BEGIN GENERATED {marker}\n).*?(      # END GENERATED {marker})",
            lambda match: f"{match[1]}{body}\n{match[2]}",
            config,
            flags=re.DOTALL,
        )
        if marker_count != 1:
            raise ValueError(f"missing or duplicate YAML markers for {name}")
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geosite", type=Path, help="Loyalsoldier geosite.dat")
    parser.add_argument("commit", help="Commit of Loyalsoldier/v2ray-rules-dat that published the file")
    parser.add_argument("--ai-only", action="store_true", help="Regenerate only ruleset/overseas-ai.yaml")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("commit must be a full lowercase Git SHA")

    categories = dict(geosite_rules(args.geosite.read_bytes()))
    required = (AI_CATEGORY,) if args.ai_only else CATEGORIES
    missing = [name for name in required if not categories.get(name)]
    if missing:
        parser.error(f"missing or empty category: {', '.join(missing)}")

    if args.ai_only:
        AI_CONFIG.write_text(generate_ai_config(categories, args.commit), encoding="utf-8")
        return

    # 先校验并替换全部内联区块，再写入文件。区块边界由 BEGIN/END GENERATED 标记确定。
    config = CONFIG.read_text(encoding="utf-8")
    inline_categories = CATEGORIES if f"      # BEGIN GENERATED {AI_CATEGORY}\n" in config else INLINE_CATEGORIES
    try:
        config = refresh_inline(config, categories, inline_categories, args.commit)
        strict = refresh_inline(STRICT_CONFIG.read_text(encoding="utf-8"), categories, ("apple-music",), args.commit)
    except ValueError as error:
        parser.error(str(error))
    AI_CONFIG.write_text(generate_ai_config(categories, args.commit), encoding="utf-8")
    CONFIG.write_text(config, encoding="utf-8")
    STRICT_CONFIG.write_text(strict, encoding="utf-8")
    print(", ".join(f"{name}: {len(categories[name])}" for name in inline_categories))


if __name__ == "__main__":
    main()
