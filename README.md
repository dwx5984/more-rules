# more-rules

适用于 3x-ui 的 Clash / Mihomo 远程路由。以 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules) 的白名单配置为基础，新增一个可独立选节点的 **AI服务** 策略组。

## 在 3x-ui 中启用

1. 打开 [mihomo.yaml](mihomo.yaml)，点 **Raw**，复制 HTTPS 地址。
2. 在 3x-ui v3.7.0 或更新版本中，进入 **面板设置 → 订阅 → Clash / Mihomo**，开启 **启用路由**，把地址填入 **全局路由规则**并保存。订阅使用面板生成的 Mihomo YAML。 [3x-ui 远程路由说明](https://github.com/MHSanaei/3x-ui/pull/6168)
3. 在 Mihomo 客户端刷新订阅，使用 **规则（Rule）** 模式，在 **AI服务** 中选择节点。选择 `PROXY` 会跟随面板默认组当前选中的出口。

## 匹配顺序

1. `ai-priority` 优先匹配 Claude、ChatGPT 和 Codex 的域名，以及两篇参考资料列出的 CDN、认证、语音、客服和遥测端点。
2. 匹配 `anthropic`、`category-ntp` 和参考资料列出的 Anthropic IPv4、IPv6 与 ASN。CIDR 和 ASN 只匹配已知目标 IP。NTP 和语音的 UDP 流量取决于选中节点的 UDP 支持。
3. `category-ai-!cn` 接住其他匹配该分类的 AI 服务。三个 GeoSite 分类以 Mihomo 内联规则集提供，随远程配置一起下发。
4. 进入 Loyalsoldier 白名单分流，最后由 `MATCH,PROXY` 兜底。

`ai-priority` 中的 Intercom、Persona、Sentry、Datadog、Sift 等匹配可以覆盖其他服务的共享端点。`category-ntp` 也会匹配其他应用访问的同一批时间服务器。规则按域名或 IP 匹配，因此这些流量会使用 **AI服务** 当前选择的出口。

## 来源与许可

- 白名单结构、规则集地址和原有规则顺序基于 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)。本项目保留上游署名，在白名单之前加入 AI 分类和策略组，完整 YAML 与转换脚本根据 [GPL-3.0](LICENSE) 发布。
- 内联的 `anthropic`、`category-ntp` 和 `category-ai-!cn` 从 [Loyalsoldier/v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat) 的 `geosite.dat` 转换而来，源提交写在 YAML 文件顶部。该数据基于 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)，由 [Loyalsoldier/domain-list-custom](https://github.com/Loyalsoldier/domain-list-custom) 生成。相关 MIT 许可和版权声明见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。
- Claude、ChatGPT 和 Codex 的优先规则参考 Net.Coffee 的 [Claude 域名说明](https://ip.net.coffee/claude/site.html) 和 [ChatGPT / Codex 域名说明](https://ip.net.coffee/gpt/site.html)。配置使用这些页面列出的域名、IP 和 ASN 信息，网站文章及示例的权利归各自权利人。

白名单的 HTTP 规则集由 Mihomo 按各自的 `interval` 更新。内联 GeoSite 分类固定在已发布的快照。下载新版 `geosite.dat` 后，可以用 Python 3 刷新内联分类，再提交更新后的 `mihomo.yaml`。

```sh
python3 update-geosite.py /path/to/geosite.dat LOYALSOLDIER_RELEASE_COMMIT_SHA
```
