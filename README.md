# more-rules

适用于 3x-ui 的 Clash / Mihomo 远程路由。以 Loyalsoldier 的白名单配置为基础，提供 AI、Apple、Google、Telegram 和漏网之鱼策略组。 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)

## 在 3x-ui 中启用

1. 复制 `mihomo.yaml` 的 Raw 地址 <https://raw.githubusercontent.com/dwx5984/more-rules/main/mihomo.yaml>。
2. 在 3x-ui v3.7.0 或更新版本中，进入 **面板设置 → 订阅 → Clash / Mihomo**，开启 **启用路由**，把地址填入 **全局路由规则**并保存。订阅使用面板生成的 Mihomo YAML。 [3x-ui 远程路由说明](https://github.com/MHSanaei/3x-ui/pull/6168)
3. 在 Mihomo 客户端刷新订阅，使用 **规则（Rule）** 模式，在各服务组中选择节点。选择 `PROXY` 会跟随主代理组当前选中的节点。

## 服务策略组

| 策略组 | 默认出口 | 示例 |
| --- | --- | --- |
| PROXY | 订阅节点 | 主代理组，自动收录订阅中的全部节点 |
| AI服务 | `PROXY` | Claude、ChatGPT、Codex、Gemini、Perplexity |
| 苹果服务 | `DIRECT` | Loyalsoldier 的 `apple`、`icloud`，加上 Apple Music 的补充域名，可改选代理节点 |
| Google服务 | `PROXY` | Loyalsoldier 的 `google` 列表所覆盖的域名 |
| Telegram | `PROXY` | Loyalsoldier 的 `telegramcidr` 地址段 |
| 漏网之鱼 | `PROXY` | 未命中前面规则的流量，可改选 `DIRECT` 或任一订阅节点 |

所有 6 个策略组均配置了 Qure 彩色 PNG 图标，图标地址固定到上游提交，支持图标的客户端会在刷新订阅后显示。为给主代理组设置图标，远程路由显式定义 `PROXY` 并通过 `include-all-proxies` 收录节点，替换 3x-ui 自动生成的同名组；主组仅选择代理节点，需要直连时可在 **苹果服务** 或 **漏网之鱼** 中选择 `DIRECT`。 [Qure 图标来源及使用说明](https://github.com/Koolson/Qure)

Apple Music 的 `music.apple.com` 及其子域已经由 `apple` 覆盖。补充规则收录 Loyalsoldier GeoSite `apple-music` 中的其他域名，包括 `applemusic.com` 和 `musickit.net`，同样指向 **苹果服务**。 [原版 Apple 规则集](https://cdn.jsdelivr.net/gh/Loyalsoldier/clash-rules@release/apple.txt) · [GeoSite 上游 Apple Music 分类](https://github.com/v2fly/domain-list-community/blob/master/data/apple-music)

## 匹配顺序

1. `ai-priority` 优先匹配 Claude、ChatGPT 和 Codex 的域名，以及两篇参考资料列出的 CDN、认证、语音、客服和遥测端点。
2. 匹配 `anthropic`、`category-ntp` 和参考资料列出的 Anthropic IPv4、IPv6 网段。CIDR 只匹配已知目标 IP。为兼容 iOS 上的 Clash Mi，配置通过 CIDR 匹配 Anthropic 的 IP，省略整个 ASN 的匹配。NTP 和语音的 UDP 流量取决于选中节点的 UDP 支持。 [Clash Mi 常见问题](https://github.com/KaringX/clashmi-docu/blob/main/guide/faq.md)
3. `category-ai-!cn` 接住其他匹配该分类的 AI 服务。
4. 按原版顺序进入白名单分流，Apple、Google 和 Telegram 的原版规则分别指向对应策略组。其余流量沿用原版通用代理、直连和 IP 规则，最后由 `MATCH,漏网之鱼` 兜底，默认跟随 `PROXY`。

`ai-priority` 中的 Intercom、Persona、Sentry、Datadog、Sift 等匹配可以覆盖其他服务的共享端点。`category-ntp` 也会匹配其他应用访问的同一批时间服务器。规则按域名或 IP 匹配，因此这些流量会使用 **AI服务** 当前选择的出口。

## Clash Verge 全局扩展脚本（可选）

[`clash-verge-global.js`](clash-verge-global.js) 保存本地使用的全局扩展脚本。在 Clash Verge 的 **订阅 → 全局扩展脚本** 中粘贴文件内容并保存。脚本在客户端运行，需单独安装；更新 `mihomo.yaml` 不会自动安装或同步此脚本。

脚本要求订阅已包含 **AI服务** 策略组，否则跳过该订阅。它为 ChatGPT、Codex、Claude 的进程名和进程路径，以及列表中的补充域名生成指向 `AI服务` 的规则，例如 `PROCESS-NAME,codex,AI服务`。补充规则插在订阅开头连续的 AI 规则之后、其他分流规则之前；能够从前面的规则和内联规则集中确认已覆盖的条件会跳过。共享认证、验证和支付域名也可能匹配其他应用的访问。

当订阅名称恰好为 `3xui` 时，脚本还补充 `IP-ASN,399358,AI服务,no-resolve`，启用 Geo 数据自动更新，并在未设置更新间隔时设为 24 小时。这部分是本地客户端补充；公共 `mihomo.yaml` 仍使用兼容 Clash Mi 的 CIDR 规则。策略组、图标和最终兜底规则均由订阅提供，脚本不会重复创建或覆盖它们。

## 来源与许可

- 白名单结构和 HTTP 规则集来自 Loyalsoldier。本项目加入 AI 优先规则和服务策略组，并调整了 Apple、Google 与 Telegram 规则的出口。完整 YAML 与转换脚本按 GPL-3.0 发布。 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules) · [GPL-3.0](LICENSE)
- AI、NTP 和 Apple Music 补充域名从 Loyalsoldier 的 `geosite.dat` 转换，源提交写在 YAML 文件顶部。 [Loyalsoldier/v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat)
- GeoSite 数据基于 v2fly 社区域名列表，由 Loyalsoldier 的生成器构建。 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) · [Loyalsoldier/domain-list-custom](https://github.com/Loyalsoldier/domain-list-custom) · [第三方许可声明](THIRD-PARTY-NOTICES.md)
- Claude、ChatGPT 和 Codex 的优先规则使用 Net.Coffee 参考资料列出的域名和 IP，网站文章及示例的权利归各自权利人。 [Claude 域名说明](https://ip.net.coffee/claude/site.html) · [ChatGPT / Codex 域名说明](https://ip.net.coffee/gpt/site.html)
- 策略组图标通过远程地址引用 Koolson/Qure 的彩色图标集，版权归原作者及相应品牌所有，使用须遵守其说明。 [Koolson/Qure](https://github.com/Koolson/Qure)

## 规则更新

GitHub Actions 每日北京时间 **07:00** 验证最新公开的 Loyalsoldier `geosite.dat`，重新生成内联分类，并把上游 `direct.txt`、`proxy.txt`、`reject.txt` 转为 Mihomo 二进制规则集（MRS），降低 Clash Mi 启动时的内存占用。`mihomo.yaml` 顶部记录两份上游源码的提交。3x-ui 继续从同一个地址抓取新配置。 [规则集源文件](https://github.com/Loyalsoldier/clash-rules/tree/release) · [自动更新脚本](.github/workflows/refresh-geosite.yml) · [自动更新记录](https://github.com/dwx5984/more-rules/actions/workflows/refresh-geosite.yml)

HTTP 规则集由 Mihomo 按各自的 `interval` 更新。Net.Coffee 参考资料中的 AI 专项规则由仓库维护者维护。也可以下载新版 Loyalsoldier `geosite.dat`，用 Python 3 手动更新内联分类。

```sh
python3 update-geosite.py /path/to/geosite.dat LOYALSOLDIER_RELEASE_COMMIT_SHA
```
