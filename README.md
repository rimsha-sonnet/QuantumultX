# Quantumult X 自用懒人配置

个人自用的 Quantumult X 一站式配置，开箱即用，持续维护。

## 📁 仓库结构

```
QuanX/
├── README.md              # 本文件
├── QuanX.conf             # 主配置文件（策略组 + 分流 + 重写 + DNS + 定时任务）
├── Rules/
│   ├── Google.list        # Google 全系服务
│   ├── Gemini.list        # Google Gemini / Bard / DeepMind
│   ├── YouTube.list       # YouTube / YouTube Music / googlevideo
│   ├── WeChat.list        # 微信
│   ├── QQ.list            # QQ / QQ 邮箱 / Qzone
│   ├── Taobao.list        # 淘宝 / 天猫
│   ├── AliPay.list        # 支付宝
│   ├── DouYin.list        # 抖音
│   ├── AppleChina.list    # Apple 中国服务
│   ├── X.list             # X（原 Twitter）
│   ├── BiliBili.list      # 哔哩哔哩
│   ├── TikTok.list        # TikTok
│   ├── Telegram.list      # Telegram
│   ├── Spotify.list       # Spotify
│   ├── Netflix.list       # Netflix
│   ├── Instagram.list     # Instagram
│   ├── ChatGPT.list       # ChatGPT 专用域名
│   └── OpenAI.list        # OpenAI API / 平台
├── Tools/
│   └── convert_loyalsoldier.py # Loyalsoldier Clash 规则转 QX 规则（默认合并）
└── Scripts/
    ├── IP_API.js          # geo_location_checker 脚本（ip-api.com 地理位置解析）
    ├── yt-auto-header.js  # YouTube 请求头处理（log_event）
    ├── yt-auto-request.js # YouTube 请求体处理（去广告/解锁 key/最高画质）
    └── yt-auto-response.js# YouTube 响应体处理（去广告/后台播放/PiP）
```

## ✨ 主要特性

### 🔧 完整配置
- **智能分流**：国内直连、国外代理、流媒体、社交等智能分类
- **地区策略**：香港、台湾、日本、新加坡、美国、韩国等节点智能分配
- **策略优选**：支持手动选择、自动延迟测试
- **DNS 优化**：预配置阿里/腾讯/百度 DNS，支持 DoH3，指定域名走指定 DNS
- **IPv6 禁用**：默认禁用 IPv6 避免泄漏

### 📋 规则集成
- **国内规则**：国内 CDN、金融银行、社交直连
- **国际规则**：Google、Google Voice、Apple
- **流媒体**：Emby、YouTube、Spotify、哔哩哔哩（Netflix / Disney+ 默认关闭）
- **AI 服务**：OpenAI、Claude 等全覆盖，美国优先
- **广告拦截**：多个高质量广告过滤规则（Cats-Team + blackmatrix7 + AWAvenue）

### 🔄 重写规则
- YouTube 去广告/后台播放/画中画（字幕与翻译保持原版，不做改动）
- 番茄小说广告净化
- X 网页去广告
- 闲鱼、网易云、百度地图、百度网盘去广告
- Reddit / Turrit / SubStore 功能增强
- Spotify 音乐 VIP 解锁
- 微信解锁被屏蔽 URL
- Safari 超级搜索 / Google 重定向优化

---

### 策略组一览

| 分类 | 策略组 | 类型 | 状态 | 说明 |
|------|--------|------|------|------|
| | 全球加速 | static | ✅ | 自动选择 / 香港 / 台湾 / 日本 / 狮城 / 美国 / 韩国 / 手动选择 / proxy / direct |
| **特殊服务** | AI服务 | static | ✅ | 美国优先，支持手动选地区（OpenAI / Claude / ChatGPT 等） |
| **社交媒体** | Telegram | static | ✅ | 港/台/日/坡/美/韩 + 手动选择 |
| | Twitter | static | ✅ | 港/台/日/坡/美/韩 + 手动选择 |
| | Instagram | static | ✅ | 港/台/日/坡/美/韩 + 手动选择 |
| **流媒体** | Spotify | static | ✅ | 港/台/日/坡/美/韩 + 手动选择 |
| | YouTube | static | ✅ | 港/台/日/坡/美/韩 + 手动选择 |
| | Netflix | static | ⏸️ | 港/台/日/坡/美/韩 + 手动选择（默认关闭） |
| | Disney+ | static | ⏸️ | 港/台/日/坡/美/韩 + 手动选择（默认关闭） |
| | 流媒体 | static | ✅ | 港/台/日/坡/美/韩 + 手动选择（其他流媒体兜底） |
| **Google & Apple** | Google | static | ✅ | 港/台/日/坡/美/韩 + 手动选择 |
| | Apple | static | ✅ | 手动选择 / proxy / direct |
| **金融** | PayPal | static | ⏸️ | 港/台/日/坡/美/韩 + 手动选择（默认关闭） |
| **游戏** | 游戏平台 | static | ⏸️ | 港/台/日/坡/美/韩 + 手动选择（默认关闭） |
| **去广告** | AdBlock | static | ✅ | reject + direct |
| **兜底** | Final | static | ✅ | 全球加速 / 手动选择 / proxy / direct |
| **手动挡** | 全球手动 | static | ✅ | 正则过滤广告/售后/官方群等节点 |
| **地区节点** | 自动选择 | url-latency-benchmark | ✅ | 自动选择最低延迟节点，1200s 检测，50ms 容差 |
| | 香港节点 | url-latency-benchmark | ✅ | 港节点自动选优 |
| | 台湾节点 | url-latency-benchmark | ✅ | 台节点自动选优 |
| | 日本节点 | url-latency-benchmark | ✅ | 日节点自动选优 |
| | 狮城节点 | url-latency-benchmark | ✅ | 新加坡节点自动选优 |
| | 美国节点 | url-latency-benchmark | ✅ | 美节点自动选优 |
| | 韩国节点 | url-latency-benchmark | ✅ | 韩节点自动选优 |
| | 其他节点 | url-latency-benchmark | ✅ | 未匹配地区的节点兜底 |

---

### 分流规则

远程分流规则位于 `Rules/`，按服务拆分，每个文件只保存一个服务；`[filter_remote]` 中具体服务排在 Google 泛匹配之前：

| 规则文件 | 策略 | 说明 |
|------|------|------|
| `Rules/Gemini.list` | proxy | Gemini / Bard / DeepMind / Generative Language |
| `Rules/YouTube.list` | proxy | YouTube / YouTube Music / googlevideo / ytimg |
| `Rules/Google.list` | proxy | Google 全系服务 + GFWList 泛代理兜底 |
| `Rules/WeChat.list` | direct | 微信 / Weixin / WeChat |
| `Rules/QQ.list` | direct | QQ / QQ 邮箱 / Qzone |
| `Rules/Taobao.list` | direct | 淘宝 / 天猫 |
| `Rules/AliPay.list` | direct | 支付宝 / Alipay |
| `Rules/DouYin.list` | direct | 抖音 / 字节跳动国内服务 |
| `Rules/BiliBili.list` | direct | 哔哩哔哩 / Bilibili |
| `Rules/AppleChina.list` | direct | Apple 中国服务 + 私有网络 + Apple/iCloud 直连 |
| `Rules/X.list` | proxy | X（原 Twitter）/ x.com / t.co / twimg |
| `Rules/TikTok.list` | proxy | TikTok / CapCut / ByteDance 国际服务 |
| `Rules/Telegram.list` | proxy | Telegram 客户端 / MTProto / CDN + IP 段 |
| `Rules/Spotify.list` | proxy | Spotify 音乐流媒体 |
| `Rules/Netflix.list` | proxy | Netflix 流媒体 |
| `Rules/Instagram.list` | proxy | Instagram |
| `Rules/ChatGPT.list` | proxy | ChatGPT 专用域名（chatgpt.com / oaistatic / oaiusercontent） |
| `Rules/OpenAI.list` | proxy | OpenAI API / 平台 / 认证与依赖域名 |

规则来源：[blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) 的 Quantumult X 规则集，以及 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)。Loyalsoldier 原始文件是 Clash YAML 格式，已通过 `Tools/convert_loyalsoldier.py` 转换为 QX 规则并直接合并进对应服务文件：`private` / `apple` / `icloud` → `AppleChina.list`，`telegramcidr` → `Telegram.list`，`gfw` → `Google.list`。合并去重，不再保留独立的 `Rules/Loyalsoldier/` 目录。

以下为历史远程规则分组（当前 `[filter_remote]` 已精简为上述按服务拆分的规则）：

| 分类 | 规则 | 策略 | 状态 | 说明 |
|------|------|------|------|------|
| **规则修正** | 规则修正 | direct | ✅ | 防止被后续规则误代理的修正规则 |
| | 微信直连 | direct | ✅ | 微信相关域名强制直连 |
| **广告拦截** | 系统更新屏蔽 | reject | ⏸️ | 屏蔽 iOS/macOS 系统 OTA 更新（默认关闭） |
| | 广告拦截补充 | AdBlock (reject) | ✅ | AWAvenue 广告规则 |
| | 广告拦截Lite | AdBlock (reject) | ✅ | blackmatrix7 广告规则轻量版 |
| | 广告拦截全 | AdBlock (reject) | ⏸️ | blackmatrix7 广告规则全量（默认关闭） |
| **AI 服务** | Claude | AI服务 | ✅ | Anthropic Claude 相关域名 |
| | OpenAI | AI服务 | ✅ | OpenAI / ChatGPT 相关域名 |
| | AI服务 | AI服务 | ✅ | 其他 AI 服务域名补充 |
| **社交媒体** | Telegram | Telegram | ✅ | Telegram 相关域名 |
| | Twitter | Twitter | ✅ | Twitter/X 相关域名 |
| | Instagram | Instagram | ✅ | Instagram 相关域名 |
| **金融** | Crypto | 韩国节点 | ✅ | 加密货币相关域名 |
| | PayPal | PayPal | ⏸️ | PayPal 金融服务（默认关闭） |
| **流媒体** | Emby | 流媒体 | ✅ | 自定义 Emby 规则集，集中维护 Emby 相关域名 |
| | 哔哩哔哩 | 台湾节点 | ⏸️ | B站走台湾节点（默认关闭） |
| | Netflix | Netflix | ⏸️ | Netflix 流媒体（默认关闭） |
| | Spotify | Spotify | ✅ | Spotify 音乐流媒体 |
| | YouTube | YouTube | ✅ | YouTube 流媒体 |
| | Disney+ | Disney+ | ⏸️ | Disney+ 流媒体（默认关闭） |
| | 流媒体 | 流媒体 | ✅ | 其他流媒体兜底 |
| **Google & Apple** | Google Voice | 美国节点 | ✅ | Google Voice 专用（直接走美国节点） |
| | Google 服务 | Google | ✅ | Google 全系服务 |
| | Apple 服务 | Apple | ✅ | Apple 全系服务 |
| **游戏平台** | Steam | 游戏平台 | ⏸️ | Steam 游戏平台（默认关闭） |
| **国内直连** | 国内网站 | direct | ✅ | 国内域名/IP 直连（China + ChinaIPs + ChinaASN） |
| **全球代理兜底** | 国外网站 | 全球加速 | ✅ | 其他未匹配流量走代理 |

#### 本地分流规则（filter_local）

| 分类 | 规则 | 策略 | 说明 |
|------|------|------|------|
| **国内服务** | 12306 广告 | direct | ad.12306.cn |
| | 微博 SDK | direct | sdkapp.uve.weibo.com |
| **版权保护** | 迅雷相关域名 | reject | hub5idx / hub5emu / hub5btmain 等 |
| **金融银行** | 工商/农业/招商/建设/交通/邮储/民生/光大/中信/浦发/平安 | direct | 国内银行强制直连 |
| **DIY** | cc.cd / linux.do | proxy | 自定义代理规则 |
| **私有 IP** | 10/127/172.16/192.168/17/100.64 等网段 | direct | 局域网直连 |
| **中国 IP** | geoip, cn | direct | GeoIP 中国 IP 直连 |
| **兜底** | final | Final | 兜底策略 |

---

### 重写规则

#### 远程重写（rewrite_remote）

| 分类 | 规则 | 状态 | 说明 |
|------|------|------|------|
| **广告净化** | 番茄小说 | ✅ | 番茄小说去广告 |
| | AdUltraPlus | ⏸️ | 广告深度净化（默认关闭） |
| | 墨鱼去开屏 2.0 | ✅ | 去除 APP 开屏广告 |
| | 哔哩广告净化 Lite | ✅ | B站去广告 Lite 版 |
| | 百度地图去广告 | ✅ | 百度地图净化 |
| | 百度网盘净化 | ✅ | 百度网盘去广告 |
| | 网易云净化 | ✅ | 网易云音乐去广告 |
| | 闲鱼净化 | ✅ | 闲鱼去广告（需卸载重装） |
| | 油管去广告 | ✅ | YouTube 去广告 |
| | X 网页去广告 | ✅ | X/Twitter 网页端广告过滤 |
| **会员解锁** | Spotify 音乐 VIP | ✅ | 音质≤高的会员解锁 |
| | 极简汇率会员解锁 | ✅ | 汇率应用 VIP |
| | Nicegram 会员解锁 | ⏸️ | Nicegram VIP 功能（默认关闭） |
| **网页优化** | Safari 超级搜索 | ⏸️ | Safari 搜索增强（默认关闭） |
| | Google 重定向 | ✅ | Google 搜索重定向优化 |
| | YouTube 增强 | ⏸️ | YouTube 整体体验优化（默认关闭） |
| **功能增强** | 微信解锁被屏蔽 URL | ✅ | 解除微信内链接屏蔽 |
| | Reddit 功能增强 | ⏸️ | Reddit 体验优化（默认关闭） |
| | Turrit 功能增强 | ✅ | Turrit 增强 |
| | WeatherKit 增强 | ✅ | Apple WeatherKit 功能 |
| | SubStore 增强 | ✅ | 订阅管理工具增强 |

#### 定时任务（task_local）

| 任务 | 说明 |
|------|------|
| 流媒体解锁查询 | 检测当前节点支持的流媒体服务 |
| GeoIP 查询 | 查询当前节点 IP 地理位置 |
| 网络信息查询 | 查询当前网络环境信息 |
| 节点纯净度详情 | 检测节点 IP 是否干净 |

---

## 🚀 快速开始

### 1. 导入配置

仓库为私有仓库，Quantumult X 拉取 raw 文件需要 GitHub 认证。`QuanX.conf` 中的规则地址使用 `GITHUB_TOKEN` 占位符：

```text
https://GITHUB_TOKEN@raw.githubusercontent.com/rimsha-sonnet/QuantumultX/main/Rules/WeChat.list
```

将 `GITHUB_TOKEN` 替换为具有私有仓库 `Contents: Read` 权限的 GitHub Fine-grained PAT（或 classic PAT 的 `repo` 权限）。建议只给该 token 最小读取权限，不要提交到仓库。

在 Quantumult X 中导入主配置：

```
https://GITHUB_TOKEN@raw.githubusercontent.com/rimsha-sonnet/QuantumultX/main/QuanX.conf
```

### 2. 配置订阅

编辑 `[server_remote]` 部分添加你的机场订阅链接。

### 使用 uv 运行工具脚本

项目使用 `uv` 管理 Python 虚拟环境，首次使用执行：

```bash
uv sync
uv run python Tools/convert_loyalsoldier.py --source-dir /tmp
```

如果环境限制 `uv` 写入用户缓存，可把缓存放在项目内：

```bash
UV_CACHE_DIR=.uv-cache uv sync
UV_CACHE_DIR=.uv-cache uv run python Tools/convert_loyalsoldier.py --source-dir /tmp
```

也可以激活虚拟环境后直接运行：

```bash
source .venv/bin/activate
python Tools/convert_loyalsoldier.py --source-dir /tmp
```

### 3. MITM 证书

部分重写规则需要 MITM 证书才能工作：
1. 在 Quantumult X 中开启 MITM
2. 安装并信任证书

### 4. 按需调整

以下策略组/分流规则为历史配置，当前 `[policy]` 与 `[filter_remote]` 已精简；如需恢复，可参考对应规则源：
- 策略组：Netflix / Disney+ / PayPal / 游戏平台
- 分流：系统更新屏蔽 / 规则修正 / Cats-Team 广告拦截 / 哔哩哔哩 / Netflix / Disney+ / PayPal / Steam / 国内网站(ChinaMax) / 国内网站(ASN)
- 重写：AdUltraPlus / Nicegram 会员解锁 / Safari 超级搜索 / YouTube 增强 / Reddit 功能增强

---

## 🔐 隐私与安全

- ✅ 所有规则和脚本链接都是公开的
- ✅ MITM 证书信息已使用占位符替换
- ✅ 个人订阅 Token 需自行添加

## 🤝 相关资源

- [iOS 规则脚本库 - blackmatrix7](https://github.com/blackmatrix7/ios_rule_script)
- [通用分流规则 - Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)
- [资源解析与脚本 - KOP-XIAO](https://github.com/KOP-XIAO/QuantumultX)
- [广告规则 - AWAvenue](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)
- [重写规则 - ddgksf2013](https://github.com/ddgksf2013/Rewrite)
- [策略图标 - Koolson/Qure](https://github.com/Koolson/Qure)

## ⚠️ 免责声明
QuanX
本仓库提供的配置仅供学习参考使用，用户需自行承担使用本配置的一切后果。

---

**最后更新**: 2026-07-17
