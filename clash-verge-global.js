// 补充订阅缺少的 AI 分流规则；策略组、图标和兜底规则由订阅提供。
function main(config, profileName) {
  const target = "AI服务";
  const groups = config["proxy-groups"] || [];
  if (!groups.some(group => group.name === target)) {
    console.log("[AI routing] 缺少 AI 服务组，跳过 " + profileName);
    return config;
  }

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
