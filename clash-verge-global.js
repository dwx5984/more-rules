// 安装 DNS 防泄漏基线并补充 AI 分流；策略组、图标和兜底规则由订阅提供。
function main(config, profileName) {
  const target = "AI服务";
  const groups = config["proxy-groups"] || [];
  if (!groups.some(group => group.name === target)) {
    console.log("[AI routing] 缺少 AI 服务组，跳过 " + profileName);
    return config;
  }
  if (!groups.some(group => group.name === "PROXY")) {
    throw new Error("[DNS privacy] 缺少 PROXY 组，无法安全安装加密 DNS");
  }

  // 与 mihomo.yaml 的 DNS 基线一致。整体替换，清除订阅遗留的 system、
  // 明文 fallback、直连 nameserver-policy 和 proxy-server-nameserver-policy。
  const proxyDoh = [
    "https://1.1.1.1/dns-query#PROXY",
    "https://8.8.8.8/dns-query#PROXY"
  ];
  config.dns = {
    enable: true,
    listen: "127.0.0.1:1053",
    ipv6: false,
    "enhanced-mode": "fake-ip",
    "fake-ip-range": "198.18.0.1/16",
    "fake-ip-filter-mode": "blacklist",
    "fake-ip-filter": [
      "localhost", "+.localhost", "+.lan", "+.local", "+.home.arpa",
      "localhost.ptlogin2.qq.com", "+.msftncsi.com", "+.msftconnecttest.com"
    ],
    "use-hosts": true,
    "use-system-hosts": false,
    "prefer-h3": false,
    "respect-rules": true,
    "default-nameserver": [
      "https://223.5.5.5/dns-query#DIRECT",
      "https://1.12.12.12/dns-query#DIRECT"
    ],
    "proxy-server-nameserver": [
      "https://223.5.5.5/dns-query#DIRECT",
      "https://1.12.12.12/dns-query#DIRECT"
    ],
    nameserver: proxyDoh.slice(),
    // 直连出口使用国内加密解析，避免代理侧 DNS 把下载调度到远端 CDN。
    "direct-nameserver": [
      "https://223.5.5.5/dns-query#DIRECT",
      "https://1.12.12.12/dns-query#DIRECT"
    ],
    "direct-nameserver-follow-policy": true,
    "nameserver-policy": {
      "rule-set:ai-priority,anthropic,category-ai-!cn": [
        "https://1.1.1.1/dns-query#AI服务",
        "https://8.8.8.8/dns-query#AI服务"
      ]
    },
    fallback: []
  };
  // 某些其他订阅有 AI 组但缺少本仓库的内联规则集，不引用不存在的规则集。
  if (!["ai-priority", "anthropic", "category-ai-!cn"].every(
    name => config["rule-providers"] && config["rule-providers"][name])) {
    config.dns["nameserver-policy"] = {};
  }
  config.ipv6 = false;
  config.tun = Object.assign({}, config.tun, {
    "auto-route": true,
    "auto-detect-interface": true,
    "strict-route": true,
    "dns-hijack": ["any:53", "tcp://any:53"]
  });
  // 不设置 tun.enable：虚拟网卡开关仍由客户端界面控制。

  const desired = [
    "PROCESS-NAME,ChatGPT",
    "PROCESS-PATH-REGEX,/ChatGPT[.]app/Contents/",
    "PROCESS-NAME,codex",
    "PROCESS-PATH-REGEX,/(?:Codex|CodexCLI|Codex Computer Use)[.]app/Contents/",
    // 产物运行时与 Chrome 扩展宿主是 ChatGPT 应用包之外的可执行文件。
    "PROCESS-PATH-REGEX,/Library/Application Support/Codex/",
    "PROCESS-PATH-REGEX,/[.]codex/plugins/cache/openai-bundled/chrome/[^/]+/extension-host/",
    "PROCESS-NAME,Claude",
    "PROCESS-PATH-REGEX,/Claude[.]app/Contents/",
    "PROCESS-PATH-REGEX,/Library/Application Support/Claude/",
    "PROCESS-PATH-REGEX,/[.]local/share/claude/versions/",
    "DOMAIN-SUFFIX,openaimerge.com",
    "DOMAIN-SUFFIX,ct.sendgrid.net",
    "DOMAIN,cdn.workos.com",
    "DOMAIN,challenges.cloudflare.com",
    "DOMAIN,forwarder.workos.com",
    "DOMAIN,frontend-apps-multi-region.workos.com",
    "DOMAIN,humb.apple.com",
    "DOMAIN,images.workoscdn.com",
    "DOMAIN,js.stripe.com",
    "DOMAIN,setup.workos.com",
    "DOMAIN,workos.imgix.net"
  ];

  const rules = Array.isArray(config.rules) ? config.rules : [];
  const providers = config["rule-providers"] || {};
  const covered = {
    DOMAIN: new Set(),
    "DOMAIN-SUFFIX": new Set(),
    "DOMAIN-KEYWORD": new Set(),
    "PROCESS-NAME": new Set(),
    "PROCESS-PATH-REGEX": new Set()
  };

  function remember(type, value) {
    if (!Object.prototype.hasOwnProperty.call(covered, type) || !value) return;
    covered[type].add(type === "PROCESS-PATH-REGEX" ? value : value.toLowerCase());
  }

  // 只依赖排在补充规则前面的 AI 规则，避免被中间的直连或其他组抢先匹配。
  // HTTP / file 规则集由 Mihomo 在这里优先匹配，脚本只读取配置内的 payload。
  let insertAt = 0;
  for (const rule of rules) {
    if (typeof rule !== "string") break;
    const line = rule.trim();
    if (/^SUB-RULE\s*,/.test(line) ||
        !/,\s*AI服务\s*(?:,\s*(?:no-resolve|src)\s*)*$/.test(line)) break;
    insertAt++;
    if (/^MATCH\s*,/.test(line)) return config;

    // 仅展开可直接比较的简单条件。逻辑表达式仍由内核按原顺序判断。
    const match = /^([^,]+?)\s*,\s*([^,]+?)\s*,\s*AI服务$/.exec(line);
    if (!match) continue;
    const [, type, value] = match;
    if (type !== "RULE-SET") {
      remember(type, value);
      continue;
    }

    const provider = providers[value];
    if (!provider || provider.type !== "inline" || !Array.isArray(provider.payload)) continue;
    for (const entry of provider.payload) {
      if (typeof entry !== "string") continue;
      if (provider.behavior === "classical") {
        const condition = /^([^,]+?)\s*,\s*([^,]+?)$/.exec(entry.trim());
        if (condition) remember(condition[1], condition[2]);
      } else if (provider.behavior === "domain") {
        const condition = /^(\+\.)?([a-z0-9_-]+(?:\.[a-z0-9_-]+)*)$/i.exec(entry.trim());
        if (condition) remember(condition[1] ? "DOMAIN-SUFFIX" : "DOMAIN", condition[2]);
      }
    }
  }

  const additions = [];
  for (const condition of desired) {
    const [type, value] = condition.split(",");
    const key = type === "PROCESS-PATH-REGEX" ? value : value.toLowerCase();
    if (covered[type].has(key)) continue;
    if (type === "DOMAIN" || type === "DOMAIN-SUFFIX") {
      const suffixes = covered["DOMAIN-SUFFIX"];
      const keywords = covered["DOMAIN-KEYWORD"];
      if ([...suffixes].some(suffix => key === suffix || key.endsWith("." + suffix)) ||
          [...keywords].some(keyword => key.includes(keyword))) continue;
    }
    additions.push(condition + "," + target);
    remember(type, value);
  }

  if (config["find-process-mode"] === "off") config["find-process-mode"] = "strict";
  config.rules = rules.slice(0, insertAt).concat(additions, rules.slice(insertAt));

  if (profileName === "3xui") {
    // 固定网段先匹配，数据库补上 Anthropic 后续新增的网段。
    const hasAnthropicAsn = rules.some(rule => typeof rule === "string" &&
      /^\s*IP-ASN\s*,\s*399358\s*,\s*AI服务\s*(?:,\s*no-resolve\s*)?$/i.test(rule));
    if (!hasAnthropicAsn) {
      config.rules.splice(insertAt, 0, "IP-ASN,399358," + target + ",no-resolve");
    }
    config["geo-auto-update"] = true;
    if (config["geo-update-interval"] == null) config["geo-update-interval"] = 24;
  }

  console.log("[AI routing] 已覆盖 " + (desired.length - additions.length) +
    " 条，补充 " + additions.length + " 条。");
  return config;
}
