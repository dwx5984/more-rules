# more-rules

适用于 3x-ui 的 Clash / Mihomo 远程路由。以 Loyalsoldier 的白名单配置为基础，提供 AI、Apple、Google、Telegram 和漏网之鱼策略组，以及按直连／代理出口分流的加密 DNS 配置。 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)

## 在 3x-ui 中启用

1. 复制 `mihomo.yaml` 的 Raw 地址 <https://raw.githubusercontent.com/dwx5984/more-rules/main/mihomo.yaml>。
2. 在 3x-ui v3.7.0 或更新版本中，进入 **面板设置 → 订阅 → Clash / Mihomo**，开启 **启用路由**，把地址填入 **全局路由规则**并保存。订阅使用面板生成的 Mihomo YAML。 [3x-ui 远程路由说明](https://github.com/MHSanaei/3x-ui/pull/6168)
3. 在 Mihomo 客户端刷新订阅，使用 **规则（Rule）** 模式，在各服务组中选择节点。选择 `PROXY` 会跟随主代理组当前选中的节点。

**DNS 另有开关：**3x-ui **v3.11.0 起**，还需在同一页打开 **使用远程规则中的 DNS / Use DNS from remote rules**（`subClashRemoteDNS`，默认关闭）。旧版仅导入路由，不能通过更新远程地址获得 DNS 配置。这个开关导入 `dns` / `sniffer`，不导入 `tun` 和顶层 `ipv6`；客户端仍须开启 TUN 并检查运行时配置。旧版可使用下文的 Clash Verge 脚本或在客户端合并 DNS 配置。 [3x-ui 实现及开关说明](https://github.com/MHSanaei/3x-ui/pull/6868) · [v3.11.0 发布记录](https://github.com/MHSanaei/3x-ui/releases/tag/v3.11.0)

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

## Clash Verge 全局扩展脚本

[`clash-verge-global.js`](clash-verge-global.js) 保存本地使用的全局扩展脚本。在 Clash Verge 的 **订阅 → 全局扩展脚本** 中粘贴文件内容并保存。脚本在客户端运行，需单独安装；更新 `mihomo.yaml` 不会自动安装或同步此脚本。

脚本要求订阅已包含 **AI服务** 策略组，否则跳过该订阅；有 AI 组而缺少 `PROXY` 时拒绝安装。它整体替换 `dns` 为下文的隐私基线，防止旧订阅中的明文解析、系统回退和直连 DNS 策略残留，并补充 TUN 的 DNS 接管设置。没有本仓库 AI 规则集的其他订阅使用默认 `PROXY` DNS 和直连出口的国内 DoH，不引用缺失的规则集。DNS 监听、IPv6 和自定义内网解析等设置会被覆盖，需要这些功能时应调整基线后再安装。

脚本还为 ChatGPT、Codex、Claude 的进程名和进程路径，以及列表中的补充域名生成指向 `AI服务` 的规则，例如 `PROCESS-NAME,codex,AI服务`。补充规则插在订阅开头连续的 AI 规则之后、其他分流规则之前；能够从前面的规则和内联规则集中确认已覆盖的条件会跳过。共享认证、验证和支付域名也可能匹配其他应用的访问。

当订阅名称恰好为 `3xui` 时，脚本还补充 `IP-ASN,399358,AI服务,no-resolve`，启用 Geo 数据自动更新，并在未设置更新间隔时设为 24 小时。这部分是本地客户端补充；公共 `mihomo.yaml` 仍使用兼容 Clash Mi 的 CIDR 规则。策略组、图标和最终兜底规则均由订阅提供，脚本不会重复创建或覆盖它们。

## DNS 防泄漏方案

核对日期：**2026-12-01**。配置以 Mihomo 官方 DNS / TUN 文档为依据，采用 **TUN 接管 + Fake-IP + 按出口分流的 DoH + 独立节点引导解析**。配置内容在 [`mihomo.yaml`](mihomo.yaml) 的 `dns`、`tun` 和顶层 `ipv6` 中；Clash Verge 脚本安装相同 DNS 基线。此方案兼顾加密解析与本地 CDN 调度，并不保证所有平台、应用和网络下绝对零泄漏。 [Mihomo DNS 参数](https://wiki.metacubex.one/config/dns/) · [TUN 参数与平台限制](https://wiki.metacubex.one/config/inbound/tun/)

| 环节 | 本项目配置 | 作用及代价 |
| --- | --- | --- |
| 系统流量 | 开启 TUN、自动路由，`strict-route: true` | 覆盖不遵守系统代理的应用；严格路由的效果取决于操作系统 |
| 传统 DNS | `any:53`、`tcp://any:53` | 接管进入 TUN 的 UDP / TCP 53 请求；无法接管未进入 TUN 的流量 |
| 应用查询 | Fake-IP，默认 Cloudflare / Google 的 IP 地址 DoH，固定 `#PROXY` | 解析器地址本身不用先查 DNS；默认查询经代理；直连出口按下行配置重新解析 |
| AI 查询 | `rule-set:ai-priority,anthropic,category-ai-!cn` 使用同样 DoH，固定 `#AI服务` | 需要本地真实解析时跟随 AI 组；部分代理协议会直接把目标域名交给远端解析 |
| 直连网站 | `direct-nameserver` 为阿里 `223.5.5.5` / 腾讯 `1.12.12.12` 的 DoH，固定 `#DIRECT`，仍遵循 AI DNS policy | 按本地出口调度 CDN，避免直连下载使用代理侧分配的慢节点；国内解析器能看到直连域名及本机公网 IP |
| 节点引导 | `default-nameserver` / `proxy-server-nameserver` 为 `https://223.5.5.5/dns-query#DIRECT` 与 `https://1.12.12.12/dns-query#DIRECT` | 避免“连接代理需要先通过代理解析节点”的循环；这些解析器能看到节点域名及本机公网 IP |
| 失败处理 | 不配置 system / DHCP / 明文 DNS 回退，也无国内业务域名的直连 DNS policy | 配置的加密上游不可用时允许解析失败，不为恢复连接而降级明文 |
| 监听 | `127.0.0.1:1053` | DNS 只在本机监听，不为局域网提供开放解析服务 |
| IPv6 | 顶层与 DNS 均为 `false`，不返回 AAAA | 减少双栈路径差异；不等于关闭系统 IPv6，也不能阻止缓存或硬编码 IPv6 绕过 TUN |

`respect-rules: true` 与 `prefer-h3: false` 配合使用；上游的 `#PROXY`、`#AI服务`、`#DIRECT` 显式指定连接出口，比仅依靠规则匹配解析器 IP 更明确。每组 DoH 是冗余上游，不是先后优先级；可能同时查询。保留正常证书校验，不使用 `skip-cert-verify`，不主动添加携带客户端网段的 ECS。 [DNS 出口与附加参数](https://wiki.metacubex.one/config/dns/#附加参数) · [Cloudflare DoH](https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/make-api-requests/) · [Google DoH](https://developers.google.com/speed/public-dns/docs/doh)

`PROXY` 及 `AI服务` 必须最终选择可用的代理节点。不要把它们改为直连，也不要让其故障回退到 `DIRECT`。本项目的 `PROXY` 仅收录订阅节点；其他服务组仍保留原有分流选择。DNS 保护不改变网页的 DIRECT / PROXY 分流，直连网站当然仍会看到本机公网 IP。

2026-12-01 修复直连下载的 CDN 调度：旧版将 `direct-nameserver` 也送到代理 DoH，TRAE 同一安装包在这些返回节点上只有约 18–52 KB/s，国内 DoH 返回节点经 TUN 直连可达约 12.4 MB/s。更新远程模板后，已安装旧版全局脚本的 Clash Verge 还需同步更新脚本，否则会覆盖订阅中的修复。重新加载配置后，让下载重新建立连接。

### 本机 Clash Verge

1. 备份全局脚本及 TUN 设置，在 **订阅 → 全局扩展脚本** 中安装 [`clash-verge-global.js`](clash-verge-global.js)，保存后重新激活当前订阅。脚本不会随远程订阅自动同步。
2. **设置 → 虚拟网卡模式**保持开启。只开系统代理不能覆盖系统 DNS；脚本保留界面的 TUN 开关，不会在你手动关闭后强行打开。
3. **设置 → DNS 覆写**关闭，避免客户端自带 DNS 覆盖脚本。**IPv6** 关闭。TUN 设置中启用自动路由、自动检测出口、严格路由，DNS 劫持填 `any:53,tcp://any:53`。如界面与脚本冲突，以修正后的运行时配置为准。
4. 在 **订阅 → 查看运行时订阅** 检查 `dns`、`tun`：DNS 仅本机监听、无 `system` 或裸 IP 解析器，默认和 AI 上游带 `#PROXY` / `#AI服务`，直连及节点解析为国内 DoH 并带 `#DIRECT`；`tun.enable` 为 `true`，DNS 接管包含 UDP 与 TCP。不要只检查订阅原文件。
5. macOS 切换 Wi-Fi / 有线 / 热点后再验证系统 DNS。若系统恢复成路由器 DNS，重新启用 TUN 并确认恢复接管；不要仅凭 TUN 图标判断。

macOS / Windows 对发往局域网路由器的 DNS 有接管限制。Clash Verge 在本机 TUN 开启时把系统 DNS 设为公网占位地址（本次实测为 `114.114.114.114`）；查询进入 TUN 后由内置 DNS 处理，**这个占位地址不是本配置的实际 DNS 上游**。因此仅在 `scutil --dns` 中看见公网 DNS 地址，不能证明泄漏；需要结合 Fake-IP 查询和物理网卡抓包判断。 [Mihomo 平台限制](https://wiki.metacubex.one/config/inbound/tun/#dns-hijack)

### Clash Mi（Clash Mihomo）

1. 导入 **3x-ui 生成的完整 Mihomo YAML 订阅**，不要把只有规则、没有节点的本仓库模板当成完整订阅。使用规则模式，选择 `PROXY` 和 `AI服务` 的代理节点。
2. 先保证生成的订阅确实带有本仓库的 `dns` 块：3x-ui v3.11.0+ 开启远程 DNS 导入；旧版需要在 Clash Mi 的自定义 YAML 覆写中加入本仓库 `dns` 块，或者在完整本地配置中替换该块。
3. **核心设置 → DNS** 选择使用配置文件 / **不覆写**，避免应用默认 DNS 替换加密上游。不同版本名称可能为“内置-不覆写”；订阅链接也可添加 `overwrite=false`（已有查询参数时使用 `&overwrite=false`）。不要在未确认订阅含 DNS 时直接关闭所有默认覆写。
4. **核心设置 → TUN** 单独选择 **覆写 → 启用**。DNS 不覆写与 TUN 启用是两个设置；Windows 可能需要管理员权限，iOS 使用系统 VPN。确认自动路由、严格路由与 UDP / TCP 53 接管；关闭应用 IPv6。iOS 不支持的桌面 TUN 字段由客户端处理，不能以粘贴桌面配置代替 VPN 开关。
5. 若必须使用内置 DNS 覆写，按上表逐项填入全部字段；删除默认的 system、裸 IP、fallback 和旧 DNS policy，将 `direct-nameserver` 替换为上表国内 DoH。若界面无法表达完整策略，改用自定义 YAML。不要直接把 Clash Verge 的进程脚本粘入手机端。
6. 连接后查看 **运行时配置**，确认 `proxy-server-nameserver` 未被覆写成 `127.0.0.1` 的自引用解析器，DNS policy 是正常域名到服务器的映射。Android 关闭系统“私人 DNS”，避免另开 DoT 路径；关闭按应用绕过 VPN 的例外。然后按下文检查 DNS 和 IPv6。

以上依据 Clash Mi 的官方 FAQ、DNS 文档及源码；实际菜单随版本变化。Clash Mi 的内置 DNS 覆写包含多种明文和系统解析器，故本方案必须检查最终配置，而非默认值。手机端未在本次任务中实机验证。 [官方 FAQ：TUN、覆写、`overwrite=false`](https://github.com/KaringX/clashmi-docu/blob/main/guide/faq.md) · [官方 DNS 说明](https://github.com/KaringX/clashmi-docu/blob/main/wiki/dns.md) · [DNS 默认值与覆写源码](https://github.com/KaringX/clashmi/blob/main/lib/app/modules/clash_setting_manager.dart)

### Shadowrocket（小火箭）

Shadowrocket 使用自己的 `.conf` 配置语法，不能假设导入 Mihomo YAML 时完整保留 DNS / TUN 语义。以下保留的是全部业务 DNS 经代理的独立方案，不包含上述 Mihomo 直连 CDN 优化。以下是 **DNS 合并片段**，不是含节点和分流的完整配置；在 **配置 → 当前启用配置 → 编辑纯文本** 中合并到已有 `[General]`，同名键替换，保留你自己的节点和规则。保存后选中该配置并重新连接 VPN。

```ini
[General]
dns-server = https://1.1.1.1/dns-query#proxy, https://8.8.8.8/dns-query#proxy
fallback-dns-server = https://1.1.1.1/dns-query#proxy, https://8.8.8.8/dns-query#proxy
dns-direct-system = false
dns-fallback-system = false
dns-direct-fallback-proxy = true
hijack-dns = :53
ipv6 = false
prefer-ipv6 = false
udp-policy-not-supported-behaviour = REJECT
```

这里 `#proxy` 为 **Shadowrocket 自己的参数**，不要写成 Mihomo 的 `#PROXY`。主、备用都经代理 DoH；不要保留 `fallback-dns-server = system`，也不要添加不带 `#proxy` 的备用以掩盖连接失败。如果现有配置有 `direct-dns-server`，删除该键以使用主 DNS，或也改为上述带 `#proxy` 的 DoH；检查配置中的 DNS 映射、模块和场景是否覆盖了这些设置。节点域名在 VPN 建立前仍可能需要系统引导解析，不能把这段配置当作已消除所有启动查询；能固定节点 IP 时需保留节点原有 SNI / Host，避免破坏 TLS / REALITY。

首页 **全局路由**选 **配置**并开启 VPN，默认代理必须为真实可用节点；排查时可临时用“代理”模式，避免规则把查询送往直连。若版本提供 **包括所有网络 / Include All Networks**、**强制路由 / Enforce Routes** 等选项，检查其说明后按需开启；可能影响内网和网络认证。不要把用于局域网访问的广泛 `tun-excluded-routes` 当作防泄漏设置。保持系统回退关闭，不使用 `always-real-ip = *`；检查 UDP 不支持时为 REJECT，防止通过 DIRECT 补偿代理不支持的 UDP。

**证据与验证范围：**开发者的 [App Store 页面](https://apps.apple.com/us/app/shadowrocket/id932747118)及其链接的[官网](https://shadowlaunch.com/)未提供可核对全部私有键的完整公开技术手册。上述片段参照[社区作者的实际配置与参数记录](https://github.com/haritos90/shadowrocket-config-files)，属于待设备验证的操作方案，不是官方语法保证。本次没有连接你的 Shadowrocket 设备；安装后须在应用 DNS 查询记录中确认实际使用代理 DoH，若版本不支持这些键，按应用内帮助升级或调整，不能删除 `#proxy` 后声称仍具相同保护。

### 验证与边界

先重新连接客户端、关闭旧连接并清理 DNS / 浏览器缓存，再测试。以下命令用于本机 Clash Verge，`1053` 是本配置的本地监听端口：

```sh
# 本地解析与硬编码公网 DNS 的 UDP / TCP 查询都应被接管。
dig @127.0.0.1 -p 1053 example.com A +short
dig @8.8.8.8 example.com A +short
dig +tcp @8.8.8.8 example.com A +short
# 未列入 Fake-IP 排除列表的域名应返回 198.18.x.x。
dig @127.0.0.1 -p 1053 example.com AAAA +short
# 本方案下 AAAA 应无答案。Fake-IP 本身只证明接管，不证明上游安全。
scutil --dns
route -n get 8.8.8.8
```

在 Clash 的 DNS 查询工具中用 `A`、`AAAA`、`TXT` 查询进行检查；`A` 的 Fake-IP 响应不一定触发真实上游，使用 `TXT` 或直连目标访问才能进一步验证真实 DoH。代理故障测试可在隔离测试配置中把代理上游策略指向 REJECT，未缓存的代理／AI 真实解析应失败；直连出口仍使用国内 DoH，不应为代理查询增加 system 或 DIRECT 回退。

用 [DNSLeakTest 扩展测试](https://www.dnsleaktest.com/) 和 [BrowserLeaks DNS](https://browserleaks.com/dns) 复查：代理／AI 查询预期为 Cloudflare / Google 或代理服务端实际使用的递归解析器；直连网站的查询可以由阿里／腾讯 DoH 解析，不应出现未配置的本地运营商／路由器递归服务。检测网站显示的 DNS 地址通常是递归服务器出口，国家不一定与代理 IP 相同；这些网站也不能替代本机抓包。特别测试代理域名、国内直连域名、AI 域名、切网重连和 IPv6。

有管理员权限时，在当前物理出口网卡抓包（先确认接口，例如 `en0`）：

```sh
sudo tcpdump -ni en0 '(udp port 53 or tcp port 53 or port 853)'
```

发起新的查询，确认没有本机发往外部的明文 53 查询或意外的 853 连接；DNS 监听在 loopback / TUN 上看到 53 属于正常内部处理，不能据此判泄漏。DoH 是 HTTPS，单看端口抓包也不能证明每条 DoH 经哪个出口，需要结合代理连接记录。企业网络、路由器、虚拟机、其他 VPN 和浏览器自带 DoH 都要分别检查。

- **浏览器独立 DNS：**关闭 Chrome / Edge 的“使用安全 DNS”、Firefox 的 DNS over HTTPS，让它们使用受接管的系统 DNS；否则浏览器自带 DoH 是独立 HTTPS 流量，可能按普通规则直连。Android 私人 DNS、系统加密 DNS 描述文件和其他 VPN 同理。DNS 劫持无法解密 HTTPS，也不应通过安装 MITM 证书实现。
- **IPv6：**DNS 不返回 AAAA 不会清空旧缓存或禁用系统 IPv6；若有全局 IPv6，必须验证 VPN 接管 IPv6，或在操作系统 / 路由器关闭 IPv6 后再声称无 IPv6 绕行。本次本机物理网卡仅有链路本地 IPv6，无 IPv6 默认路由；其他网络需重新检查。IPv6-only / NAT64 网络可能不适合本配置。
- **内网与 CDN：**不使用系统 DNS 也意味着公司分域 DNS、NAS 的 `.lan` 名称可能失效；Fake-IP 排除只改变回答形式，不自动恢复内网解析。可在配置 `hosts` 明确映射固定地址，或为必要内网域名单独配置内网 DNS，并承认该域名会向内网解析器披露。局域网 mDNS（UDP 5353）不属于这里的公网递归 DNS。
- **失效保护：**不设置明文回退只保护此内核管理的 DNS；代理关闭、TUN 崩溃、系统绕过 VPN、已有缓存、应用硬编码 IP、WebRTC / STUN 都不能据此得到全面保护。需要断网保护时使用平台支持的按需 VPN / 始终开启 VPN 与阻止非 VPN 连接，并实际测试；`strict-route` 不是通用系统 kill switch。
- **信任边界：**DoH 保护到递归解析器之间的链路。递归服务商仍可看到查询；代理服务端也可能自行解析目标域名。直连业务和节点引导使用国内 DoH，解析器能看到这些域名及本机公网 IP；代理／AI 查询仍按对应策略使用代理 DoH。

维护脚本时可运行 `node --test tests/dns-privacy.test.cjs`，检查清除旧 DNS 回退、TUN 开关保留、重复运行和缺失依赖的行为；变更 DNS 基线时需同步更新 YAML 与全局脚本，并用目标客户端内核校验最终配置。

2026-11-30 的初始基线验证环境为 **Clash Verge 2.5.8 / Mihomo 1.19.32 / macOS**：内核配置校验、脚本 5 项测试通过；运行时 DNS 与仓库基线一致；本地与硬编码公网 DNS 的 UDP / TCP 查询均返回 Fake-IP，AAAA 无答案，普通域名及 AI 域名的 TXT 真实查询成功，直连和代理 HTTPS 访问正常。隔离内核阻断上游代理后，TXT 查询返回解析错误 / SERVFAIL，未转向可用的系统 DNS。本次没有管理员权限，未完成物理网卡抓包；未切换实际网络，手机端也未实机验证，不能将上述结果外推为所有路径均无泄漏。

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
