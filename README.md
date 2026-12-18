# more-rules

适用于 3x-ui / Mihomo 和 Shadowrocket 的分流规则。日常使用优先选择各客户端对应的 **AI 严格规则**。

| 推荐 | 配置 | 用法 |
| --- | --- | --- |
| **首选 · Mihomo AI 严格规则** | [mihomo-ai-strict.yaml](mihomo-ai-strict.yaml) | 填入 3x-ui 的远程路由设置，再导入面板生成的 Mihomo 订阅 |
| **首选 · Shadowrocket AI 严格规则** | [shadowrocket-ai-strict.conf](shadowrocket-ai-strict.conf) | 在小火箭的「配置」页导入，搭配已有节点订阅 |
| **备选 · Mihomo 简单规则** | [mihomo.yaml](mihomo.yaml) | 使用同样的 3x-ui 安装方式，适合只需要基础分流或手动选择默认节点的场景 |

## 配置地址

每个代码块都可以单独复制。CDN 使用 jsDelivr，仓库更新后可能需要等缓存刷新。

### Mihomo AI 严格规则

**Raw**

```text
https://raw.githubusercontent.com/dwx5984/more-rules/main/mihomo-ai-strict.yaml
```

**CDN**

```text
https://cdn.jsdelivr.net/gh/dwx5984/more-rules@main/mihomo-ai-strict.yaml
```

### Shadowrocket AI 严格规则

**Raw**

```text
https://raw.githubusercontent.com/dwx5984/more-rules/main/shadowrocket-ai-strict.conf
```

**CDN**

```text
https://cdn.jsdelivr.net/gh/dwx5984/more-rules@main/shadowrocket-ai-strict.conf
```

### Mihomo 简单规则

**Raw**

```text
https://raw.githubusercontent.com/dwx5984/more-rules/main/mihomo.yaml
```

**CDN**

```text
https://cdn.jsdelivr.net/gh/dwx5984/more-rules@main/mihomo.yaml
```

## Mihomo AI 严格规则

在 **3x-ui v3.7.0+ → 面板设置 → 订阅 → Clash / Mihomo** 开启「启用路由」。复制上方 Mihomo AI 严格规则的 Raw 或 CDN 地址，填入「全局路由规则」并保存。刷新客户端中由面板生成的完整 Mihomo 订阅，再切换到「规则（Rule）」模式。节点由 3x-ui 面板提供。 [3x-ui 远程路由说明](https://github.com/MHSanaei/3x-ui/pull/6168)

3x-ui **v3.11.0+** 支持「使用远程规则中的 DNS」，需要在同一页单独开启。该选项可导入远程 `dns` / `sniffer` 配置。客户端仍需启用 TUN / VPN，并检查运行时的 TUN、DNS 与 IPv6 设置。旧版面板可在客户端覆写中合并 YAML 的 `dns` 段。 [3x-ui DNS 导入说明](https://github.com/MHSanaei/3x-ui/pull/6868) · [v3.11.0 发布记录](https://github.com/MHSanaei/3x-ui/releases/tag/v3.11.0)

### 匹配顺序与出口

1. 优先匹配 macOS 上的 ChatGPT、Codex、Claude、Gemini、Antigravity、Muse、Grok、Perplexity、Cursor、Windsurf、OpenCode、Kiro 和 Orca 等 AI 应用进程及已收录的辅助程序。内核可以识别进程时，同一进程访问的共享 CDN、认证、遥测或其他域名也会进入 `AI服务`。
2. 再匹配 [海外 AI 域名集](ruleset/overseas-ai.yaml)。规则生成时排除已识别的国产 AI 域名及其子域名，未命中进程规则的请求继续按后续规则分流。
3. `apple.com` 及其子域、CloudKit（含 `api.apple-cloudkit.com`）、iCloud、Apple Music，以及实况照片、地图、CDN 和 App Store 的专用域名进入 `苹果服务`，默认直连，可选择随主代理组。随后按 MetaCubeX 域名集处理 `google`、`github`、`telegram`、`twitter`、`facebook`。Instagram 共用 `facebook`，Docker、Hugging Face 和 Reddit 进入主代理组。 [Apple 企业网络域名](https://support.apple.com/en-us/101555)
4. 局域网、国内域名白名单和中国 IP 段直连。IP / GeoIP 规则带 `no-resolve`，只根据已有的目标 IP 匹配。其余流量进入 `PROXY`。

`PROXY` 是自动收录订阅节点的 `fallback` 组，每小时发起一次健康检查，使用 `https://www.gstatic.com/generate_204` 并期待 HTTP 204。健康节点优先，空组或全失效时使用 `REJECT`。对指定的 AI、Google、Facebook 和 Instagram 规则还保留拒绝规则，防止代理策略因 UDP 能力不足被跳过后落入直连。进程优先依赖客户端平台与内核的进程识别能力。

## Shadowrocket AI 严格规则

1. 先在小火箭中导入可用的节点订阅，并在首页选中一个节点。
2. 打开 **配置 → ＋**，粘贴上方 Shadowrocket AI 严格规则的 Raw 或 CDN 地址，下载并启用。也可通过 iCloud Drive 导入本地 `.conf`。 [Shadowrocket 导入说明](https://apps.apple.com/us/app/shadowrocket/id932747118)
3. 在首页选择 **全局路由 → 配置**，开启或重新连接 VPN。日常更新在「配置」页刷新这份远程配置。

海外 AI 按域名优先代理，随后匹配 Apple 和各海外服务组，再应用局域网与国内直连白名单，剩余流量走 `代理节点` 组。苹果服务默认直连，可切换为代理。节点检查与失效切换按 Shadowrocket 的 `fallback` 策略执行；无法转发的 UDP 设为拒绝。该版本的 AI 识别覆盖域名规则，ChatGPT Web PubSub 使用域名通配符。

海外 DoH 主、备解析器带 `#proxy`，跟随首页默认节点。命中直连域名的查询及节点域名引导分别由 `direct-dns-server`、`proxy-dns-server` 使用阿里和腾讯的 DoH。配置接管 53 端口、关闭 IPv6 选项，系统 DNS 回退设为关闭。导入后可在小火箭的连接与 DNS 记录中分别查看 AI、Apple、国内直连与普通海外流量的实际出口。 [Shadowrocket 配置参数参考](https://github.com/haritos90/shadowrocket-config-files)

## Mihomo 简单规则

复制上方 Mihomo 简单规则的 Raw 或 CDN 地址，填入同一处 3x-ui「全局路由规则」。它提供 `AI服务`、`苹果服务`、`Google服务`、`Telegram` 和 `漏网之鱼`，以及以 Loyalsoldier 为基础的广告拦截、代理和直连白名单。主代理组为手动选择，`漏网之鱼` 默认跟随代理，也可手动选直连。

AI 分流包含 ChatGPT、Codex 与 Claude 相关域名和 IP 段、Anthropic 与 NTP 规则，以及共享的海外 AI 域名集。部分认证、遥测和 NTP 端点也会被其他应用访问，命中后同样进入 `AI服务`。

## DNS 与客户端设置

| 环节 | Mihomo 严格规则 | Shadowrocket 严格规则 |
| --- | --- | --- |
| 应用查询 | 本地 Fake-IP，默认由 `#PROXY` 连接 Cloudflare / Google DoH | Cloudflare / Google DoH 的主、备地址均带 `#proxy` |
| 直连与节点引导 | 直连目标重新解析，节点域名使用独立引导。均通过阿里 / 腾讯 DoH 直连 | 直连域名与节点域名均配置阿里 / 腾讯 DoH |
| 隧道与失败处理 | TUN 严格路由，接管 UDP / TCP 53，关闭配置内 IPv6，DNS 上游全部使用 DoH | TUN 模式，接管 53，关闭配置内 IPv6 和系统 DNS 回退 |

简单规则额外对 `ai-priority`、`anthropic` 和 `category-ai-!cn` 应用 `#AI服务` 的 DNS 策略。直连和节点引导所用的递归服务可看到对应域名及本机公网 IP；部分代理协议会在远端解析目标域名。客户端的 DNS 覆写、系统或浏览器独立 DNS、VPN 绕过例外、IPv6 和切网重连都可能影响实际结果。请按当前设备的运行时配置与连接日志验证。 [Mihomo DNS 文档](https://wiki.metacubex.one/config/dns/) · [Mihomo TUN 文档](https://wiki.metacubex.one/config/inbound/tun/)

### Clash Verge 与 Clash Mi

- **Clash Verge** 在「设置」中启用虚拟网卡，关闭会替换订阅的 DNS 覆写，并在「查看运行时订阅」核对 `dns`、`tun` 和 `find-process-mode`。需要本地 DNS 覆写或额外的 ChatGPT、Codex、Claude 规则时，可在「订阅 → 全局扩展脚本」手动安装 [clash-verge-global.js](clash-verge-global.js)。脚本会整体替换 DNS，并保留界面的 TUN 开关。其 DNS 策略在简单规则所需的三个规则集都存在时启用；订阅名为 `3xui` 时会补充 Anthropic ASN 和 Geo 数据更新设置。
- **Clash Mi** 导入面板生成的完整订阅。确认已有所需的 `dns` 段后，在「核心设置 → DNS」选择使用配置文件或「不覆写」，再单独启用「核心设置 → TUN」。检查运行时的 DNS 上游与 IPv6，确保节点域名解析器没有指回本机的 DNS 监听地址。 [Clash Mi 官方 FAQ](https://github.com/KaringX/clashmi-docu/blob/main/guide/faq.md)

### 检查实际分流

重新连接后用连接日志分别检查 AI、Apple、国内直连和普通海外域名。Mihomo 本机可用 `dig @127.0.0.1 -p 1053 example.com A +short` 检查 Fake-IP；使用 `TXT` 查询和内核日志可以进一步检查真实上游。也可在切换 Wi-Fi、热点或有线网络后复测，并在有权限时用物理网卡抓包检查意外的明文 53 或独立的 853 连接。Fake-IP 结果说明 DNS 请求已由该监听处理，HTTPS 端口抓包需结合日志判断 DoH 的实际出口。

## 每日规则更新

[Refresh Loyalsoldier rules](https://github.com/dwx5984/more-rules/actions/workflows/refresh-geosite.yml) 每天北京时间 **07:00** 在 `main` 运行，也可通过 Actions 手动触发。有变更时，Mihomo 规则及 Shadowrocket 的内嵌规则在同一次提交发布。 [工作流定义](.github/workflows/refresh-geosite.yml)

- 校验最新 Loyalsoldier `geosite.dat`，刷新两份 Mihomo 模板的 GeoSite 内联规则，并从 `category-ai-!cn` 与 15 个补充来源生成海外 AI 域名集。补充列表会排除过宽的公共域名及已识别的国产 AI 域名，个别补充来源失败时继续使用基础 GeoSite。 [GeoSite 生成脚本](update-geosite.py)
- 用同一个 Loyalsoldier Clash 提交生成直连、代理和拦截 MRS，并在严格版 YAML 中将 Loyalsoldier 和 MetaCubeX 的规则地址固定到本轮提交。本仓库的海外 AI YAML 和直连 MRS 与两份严格配置一并发布。
- [mihomo-ai-strict.yaml](mihomo-ai-strict.yaml) 是两份严格配置的分流来源。转换器直接读取它的策略组、规则顺序、兜底和规则集地址，生成小火箭的 `[Proxy Group]` 和 `[Rule]` 生成段。小火箭的 `[General]` 保留客户端专用设置。请在 YAML 中修改两端共用的策略。 [Shadowrocket 更新脚本](update-shadowrocket.py)
- 两端各自执行 GeoIP、DNS 和节点故障切换。小火箭省略进程匹配，并用域名通配符适配 ChatGPT Web PubSub。要使用同一轮快照，请分别刷新 3x-ui 生成的 Mihomo 订阅和小火箭配置。客户端可能短暂使用已有的规则缓存。

维护时可用 `node --test tests/dns-privacy.test.cjs` 检查 Clash Verge 覆写，用装有 PyYAML 6.0.3 的 Python 运行 `python3 -B -m unittest discover -s tests` 检查 GeoSite 生成和 Shadowrocket 转换。下面的命令仅重新生成海外 AI 清单。

```sh
python3 update-geosite.py /path/to/geosite.dat LOYALSOLDIER_RELEASE_COMMIT_SHA --ai-only
```

## 来源与许可

- Loyalsoldier 提供白名单、反广告规则及 GeoSite 基础数据，MetaCubeX 提供服务域名集。 [Clash 规则](https://github.com/Loyalsoldier/clash-rules) · [Loyalsoldier GeoSite](https://github.com/Loyalsoldier/v2ray-rules-dat) · [MetaCubeX 规则库](https://github.com/MetaCubeX/meta-rules-dat)
- 海外 AI 补充来源与 GeoSite 上游的许可记录在仓库中。简单规则中的 Claude、ChatGPT、Codex 专项规则参考 Net.Coffee，Mihomo 策略组图标来自 Qure。 [第三方许可](THIRD-PARTY-NOTICES.md) · [Claude 资料](https://ip.net.coffee/claude/site.html) · [ChatGPT / Codex 资料](https://ip.net.coffee/gpt/site.html) · [Qure](https://github.com/Koolson/Qure)
- 仓库配置及转换脚本按 [GPL-3.0](LICENSE) 发布。
