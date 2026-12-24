# Quantumult X 配置

自用的 Quantumult X 配置仓库，包含按服务拆分的远程分流规则、YouTube 与 Spotify 增强脚本，以及 Loyalsoldier 规则转换工具。

## 仓库结构

```
QuanX/
├── QuanX.conf                  主配置文件：DNS、分流、MITM
├── Rewrites/
│   ├── YouTube.conf            YouTube 远程重写规则
│   └── Spotify.conf            Spotify 远程重写规则
├── Rules/                      远程分流规则，按服务拆分
│   ├── WeChat.list             微信
│   ├── QQ.list                 QQ
│   ├── Taobao.list             淘宝
│   ├── AliPay.list             支付宝
│   ├── DouYin.list             抖音
│   ├── BiliBili.list           哔哩哔哩
│   ├── Apple.list              Apple 全球服务（不区分地区）/ 私有网络直连
│   ├── X.list                  X（原 Twitter）
│   ├── TikTok.list             TikTok
│   ├── Telegram.list           Telegram
│   ├── Spotify.list            Spotify
│   ├── Netflix.list            Netflix
│   ├── Instagram.list          Instagram
│   ├── ChatGPT.list            ChatGPT
│   ├── OpenAI.list             OpenAI
│   ├── Gemini.list             Gemini
│   ├── YouTube.list            YouTube
│   ├── Google.list             Google 全系服务
│   └── GFW.list                GFWList 通用代理兜底
├── Scripts/                    Quantumult X 本地重写脚本
│   ├── yt-auto-header.js       YouTube 请求头处理
│   ├── yt-auto-request.js      YouTube 请求体处理
│   ├── yt-auto-response.js     YouTube 响应体处理
│   ├── spotify-header.js       Spotify 请求头处理
│   ├── spotify-proto.js        Spotify 账户属性与广告处理
│   └── spotify-url.js          Spotify 歌手 / 专辑页参数修正
├── Tools/
│   └── convert_loyalsoldier.py Loyalsoldier Clash 规则转换为 QX 规则
├── pyproject.toml              uv 项目配置，Python >= 3.13
└── uv.lock                     uv 依赖锁文件
```

## 快速开始

### 导入主配置

仓库为公开仓库，可直接在 Quantumult X 中导入：

```text
https://raw.githubusercontent.com/rimsha-sonnet/QuantumultX/main/QuanX.conf
```

`QuanX.conf` 中的 `[filter_remote]` 已指向同一仓库的 `Rules/*.list`，无需 token。

### 配置节点

编辑 `[server_local]` 或 `[server_remote]`，添加自己的节点或机场订阅。仓库默认不包含节点、订阅地址和认证信息。

### 开启 MITM

YouTube 与 Spotify 脚本需要 MITM 才能处理请求：

1. 在 Quantumult X 中安装并信任证书。
2. 在 `[mitm]` 的 `hostname` 中保留或补充需要的域名。
3. 将证书密码和证书内容填写到 `[mitm]` 的注释位。

`QuanX.conf` 当前保留 YouTube 与 Spotify 相关 MITM 域名，其他重写和策略组已清理。

## 分流设计

规则按“具体服务优先、泛匹配兜底”排序：

1. 直连服务：微信、QQ、淘宝、支付宝、抖音、哔哩哔哩、Apple 全球（不区分地区）与私有网络。
2. 海外代理服务：X、TikTok、Telegram、Spotify、Netflix、Instagram、ChatGPT、OpenAI。
3. Google 系：Gemini、YouTube 在前，Google 泛匹配在后。
4. 本地兜底：私有 IP、YouTube 关键域名、`geoip, cn` 直连、`final, proxy`。

规则来源：

- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script)
- [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)

## TikTok 兼容说明

`TikTok.list` 已包含 `snssdk.com` 并置于抖音直连规则之后，确保 TikTok 使用到的共享 ByteDance 接口不被误直连。使用时建议：

- 选择原生、干净或明确支持 TikTok 的节点；TikTok 对数据中心 IP 检测较严格。
- 区域内容主要由出口 IP 决定，切换地区时直接切换 TikTok 使用的节点或策略组。
- 不建议对本仓库的 TikTok 规则叠加旧式改参数重写，最新版 TikTok 通常只需分流到可用节点。
- 如果同时使用抖音，抖音域名继续由 `DouYin.list` 直连；仅 TikTok 相关流量走代理。

## YouTube 增强

`Scripts/yt-auto-*.js` 通过本地重写实现：

- 拦截常见视频广告流与广告请求
- 调整播放参数以提升可用性
- 支持后台播放
- 不修改字幕与字幕翻译

重写规则集中在 `Rewrites/YouTube.conf`，由 `QuanX.conf` 的 `[rewrite_remote]` 拉取；脚本通过公开 raw 地址引用。

> 注意：新版 YouTube app 的播放流会改用 `initplayback` 的 UMP/SABR 响应，部分内容由服务端加密返回。此时脚本只能继续拦截可识别的广告端点，无法保证去除所有内嵌广告；如 app 仍保留少量广告，属于当前播放流的限制。

## Spotify 增强

`Scripts/spotify-*.js` 通过远程重写并配合 MITM 实现：

- 移除定制接口的 `If-None-Match`，避免 304 缓存导致账户属性未下发
- 修改 `bootstrap` 与 `customize` 响应中的账户属性，关闭广告并启用 Premium 能力
- 关闭随机播放相关属性，尽量启用顺序播放
- 通过 `mixing-tools` 等 Premium 属性启用播放队列编辑入口

重写规则集中在 `Rewrites/Spotify.conf`，由 `QuanX.conf` 的 `[rewrite_remote]` 拉取；脚本通过公开 raw 地址引用。

> 注意：Spotify 客户端版本更新后可能调整账户属性字段或队列入口的展示逻辑，脚本无法保证所有版本的播放队列管理都会出现；如未生效，需要结合 Spotify 抓包进一步定位。脚本仅处理 HTTP 200 的 `POST` 响应，其他请求或响应结构异常时直接透传。

## 转换工具

`Tools/convert_loyalsoldier.py` 将 Loyalsoldier 的 Clash YAML 规则转换为 Quantumult X 规则，并默认合并到现有服务文件：

| 源规则 | 目标文件 |
|--------|----------|
| `private` / `apple` / `icloud` | `Rules/Apple.list` |
| `telegramcidr` | `Rules/Telegram.list` |
| `gfw` | `Rules/GFW.list` |

使用 uv 运行：

```bash
uv sync
uv run python Tools/convert_loyalsoldier.py --source-dir /tmp
```

如果 `uv` 用户缓存不可写，可使用项目内缓存：

```bash
UV_CACHE_DIR=.uv-cache uv sync
UV_CACHE_DIR=.uv-cache uv run python Tools/convert_loyalsoldier.py --source-dir /tmp
```

也可直接使用虚拟环境：

```bash
source .venv/bin/activate
python Tools/convert_loyalsoldier.py --source-dir /tmp
```

## 配置要点

- DNS 不使用系统解析，禁用 IPv6 AAAA。
- 优先使用 DoH3，本地解析使用阿里与腾讯国内 DoH（双份冗余）。
- 默认丢弃 443 端口的 STUN 和 QUIC 包。
- `[policy]` 为空，规则统一使用 Quantumult X 内置 `direct`、`proxy`、`reject` 策略，不依赖自定义策略组。
- `excluded_routes` 排除常见私有网段，避免本地回环和局域网流量进入代理。
- `dns_exclusion_list` 对运营商认证、银行认证、mDNS 等域名禁用占位 IP（198.18.0.0/15）映射，改用真实 DNS 解析。

## 更新规则

Quantumult X 会按 `[filter_remote]` 自动更新远程规则。手动更新时，在 QX 中刷新对应规则即可。

如需修改规则：

1. 修改对应的 `Rules/*.list`。
2. 保留现有格式：规则类型,匹配值,策略。
3. 更新文件头部的 `# TOTAL`。
4. 提交并推送到 `main`。

## 隐私说明

仓库公开前已做敏感信息检查：

- 不包含节点、订阅地址、账号信息或证书内容。
- 不包含 GitHub token、API key 或 Cookie。
- 示例凭证只使用 `YOUR_SERVER_ADDRESS`、`YOUR_PASSWORD`、`YOUR_CERTIFICATE_PASSWORD` 等占位符。
- `对话记录.md` 已从 Git 索引与历史中移除，并在 `.gitignore` 中忽略。

## 免责声明

本仓库仅供学习和个人参考使用，不提供节点、订阅或其他网络服务。使用本配置产生的一切后果由使用者自行承担。

