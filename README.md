# more-rules

适用于 3x-ui 的 Clash / Mihomo 远程路由。以 Loyalsoldier 的白名单配置为基础，为 AI、流媒体、Telegram、Google、Apple、Microsoft 和游戏平台提供可独立选节点的策略组。 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)

## 在 3x-ui 中启用

1. 打开 [mihomo.yaml](mihomo.yaml)，点 **Raw**，复制 HTTPS 地址。
2. 在 3x-ui v3.7.0 或更新版本中，进入 **面板设置 → 订阅 → Clash / Mihomo**，开启 **启用路由**，把地址填入 **全局路由规则**并保存。订阅使用面板生成的 Mihomo YAML。 [3x-ui 远程路由说明](https://github.com/MHSanaei/3x-ui/pull/6168)
3. 在 Mihomo 客户端刷新订阅，使用 **规则（Rule）** 模式，在各服务组中选择节点。选择 `PROXY` 会跟随面板默认组当前选中的出口。

## 服务策略组

| 策略组 | 默认出口 | 示例 |
| --- | --- | --- |
| AI服务 | `PROXY` | Claude、ChatGPT、Codex、Gemini、Perplexity |
| 流媒体 | `PROXY` | YouTube、Netflix、Disney+、Prime Video、Spotify、Apple TV+、Apple Music、TikTok、Twitch |
| Telegram | `PROXY` | Telegram 域名及已知 IP 段 |
| Google服务 | `PROXY` | Google 搜索、Gmail、Google Play |
| 苹果服务 | `DIRECT` | iCloud、App Store、Apple 系统服务，可改选代理节点 |
| 微软服务 | `PROXY` | Microsoft 365、OneDrive、Azure、GitHub，也可选择 `DIRECT` |
| 游戏平台 | `PROXY` | Steam、Epic、PlayStation、Nintendo、Xbox，也可选择 `DIRECT` |

## 匹配顺序

1. `ai-priority` 优先匹配 Claude、ChatGPT 和 Codex 的域名，以及两篇参考资料列出的 CDN、认证、语音、客服和遥测端点。
2. 匹配 `anthropic`、`category-ntp` 和参考资料列出的 Anthropic IPv4、IPv6 与 ASN。CIDR 和 ASN 只匹配已知目标 IP。NTP 和语音的 UDP 流量取决于选中节点的 UDP 支持。
3. `category-ai-!cn` 接住其他匹配该分类的 AI 服务。
4. 在原有的私有域名直连和广告拦截规则后，匹配流媒体、Telegram、游戏平台、Apple、Google 和 Microsoft。YouTube 和 Apple TV+ 归流媒体组，Xbox 归游戏平台。上游 `category-games@cn` 标记的游戏下载和中国大陆接入点先直连。
5. 其余流量沿用 Loyalsoldier 的通用代理、直连和 IP 规则，最后由 `MATCH,PROXY` 兜底。

`ai-priority` 中的 Intercom、Persona、Sentry、Datadog、Sift 等匹配可以覆盖其他服务的共享端点。`category-ntp` 也会匹配其他应用访问的同一批时间服务器。规则按域名或 IP 匹配，因此这些流量会使用 **AI服务** 当前选择的出口。

## 来源与许可

- 白名单结构和 HTTP 规则集来自 Loyalsoldier。本项目加入 AI 优先规则和服务策略组，并调整了 Apple、Google 与 Telegram 规则的出口。完整 YAML 与转换脚本按 GPL-3.0 发布。 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules) · [GPL-3.0](LICENSE)
- 服务分组参考 Hrules、ACL4SSR 和 blackmatrix7 的分类思路。各服务的内联域名从 Loyalsoldier 的 `geosite.dat` 转换，源提交写在 YAML 文件顶部。 [Hrules](https://github.com/hcloudlab/Hrules/blob/main/docs/kernels/mihomo.md) · [ACL4SSR](https://github.com/ACL4SSR/ACL4SSR/blob/master/Clash/config/ACL4SSR_Online_Full.ini) · [blackmatrix7](https://github.com/blackmatrix7/ios_rule_script) · [Loyalsoldier/v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat)
- GeoSite 数据基于 v2fly 社区域名列表，由 Loyalsoldier 的生成器构建。 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) · [Loyalsoldier/domain-list-custom](https://github.com/Loyalsoldier/domain-list-custom) · [第三方许可声明](THIRD-PARTY-NOTICES.md)
- Claude、ChatGPT 和 Codex 的优先规则参考 Net.Coffee 的 [Claude 域名说明](https://ip.net.coffee/claude/site.html) 和 [ChatGPT / Codex 域名说明](https://ip.net.coffee/gpt/site.html)。配置使用这些页面列出的域名、IP 和 ASN 信息，网站文章及示例的权利归各自权利人。

## 规则更新

GitHub Actions 每日北京时间 **07:00** 检查 Loyalsoldier 最新发布的 `geosite.dat`，核对 SHA-256、重新生成内联分类，并将变更提交到 `main`。3x-ui 继续从同一个地址抓取新配置。 [自动更新记录](https://github.com/dwx5984/more-rules/actions/workflows/refresh-geosite.yml)

白名单的 HTTP 规则集由 Mihomo 按各自的 `interval` 更新。Net.Coffee 参考资料中的 AI 专项规则由仓库维护者维护。也可以下载新版 Loyalsoldier `geosite.dat`，用 Python 3 手动更新内联分类。

```sh
python3 update-geosite.py /path/to/geosite.dat LOYALSOLDIER_RELEASE_COMMIT_SHA
```
