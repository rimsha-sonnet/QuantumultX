# quanx-config（Quantumult X 配置）

自用的 Quantumult X 配置仓库，包含按服务拆分的远程分流规则、YouTube 去广告与后台播放脚本，以及上游定时同步、自动开 PR、离线校验和工具单元测试。

仓库名说明：本仓库已更名为 `quanx-config`（原名 `QuantumultX`）。旧仓库名的 Git 与 raw 链接目前仍由 GitHub 跳转兼容，但手机端建议改用下面的新地址；请勿再新建名为 `QuantumultX` 的同名仓库，否则旧路径跳转将失效。

## 仓库结构

```
quanx-config/
├── QuanX.conf                  主配置文件：DNS、分流、MITM
├── Rewrites/
│   └── YouTube.conf            YouTube 远程重写规则
├── Rules/                      远程分流规则，按服务拆分
│   ├── WeChat.list             微信
│   ├── QQ.list                 腾讯 / QQ（上游 Tencent.list 全量）
│   ├── Taobao.list             淘宝 / 阿里（上游 Alibaba.list 全量）
│   ├── AliPay.list             支付宝
│   ├── DouYin.list             抖音
│   ├── BiliBili.list           哔哩哔哩
│   ├── Apple.list              Apple 全球服务（不区分地区）/ 私有网络直连
│   ├── X.list                  X（原 Twitter）/ SpaceXSI（原 xAI、Grok）/ SpaceX / Starlink
│   ├── TikTok.list             TikTok
│   ├── Telegram.list           Telegram
│   ├── Spotify.list            Spotify
│   ├── Netflix.list            Netflix
│   ├── Instagram.list          Instagram
│   ├── ChatGPT.list            ChatGPT
│   ├── OpenAI.list             OpenAI
│   ├── Muse.list               Muse（Meta AI 智能体，muse.ai）
│   ├── Gemini.list             Gemini
│   ├── YouTube.list            YouTube
│   ├── Google.list             Google 全系服务
│   ├── ProxyExtra.list         海外代理补盲（上游 Proxy 纯域名后缀，只接管未被上述列表覆盖的域名）
│   ├── ChinaExtra.list         国内直连补盲（上游 China 纯域名后缀，只接管未被上述与海外规则覆盖的域名）
│   └── ClaudeBlock.list        Claude Code / Claude 服务封禁（reject，置顶优先匹配）
├── Scripts/                    由 YouTube.conf 通过远程 raw 地址引用的重写脚本
│   ├── yt-auto-header.js       YouTube 请求头处理（log_event）
│   ├── yt-auto-request.js      YouTube 请求体处理（player / initplayback / videoplayback）
│   └── yt-auto-response.js     YouTube 响应体处理（去广告、后台播放与清晰度协商）
├── Tools/
│   ├── sources.toml            上游来源与本地补丁声明（同步唯一数据源）
│   ├── sync_rules.py           按 sources.toml 同步生成 Rules/*.list
│   ├── validate.py             离线一致性、安全与 MITM 覆盖校验
│   ├── open_sync_pr.sh         把规则变更推到固定分支并创建/更新 PR（绝不直推 main）
│   ├── convert_loyalsoldier.py 独立导出 Loyalsoldier 规则到指定目录（不修改 Rules/）
│   └── tests/                  纯离线单元测试（同步、转换与 PR 脚本）
├── .github/
│   ├── pull_request_template.md PR 描述模板
│   └── workflows/
│       ├── validate.yml        push / PR 时自动运行离线校验与工具测试（不联网）
│       └── sync-upstream.yml   每周定时（及手动）同步上游规则并自动开 PR
├── pyproject.toml              uv 项目配置，Python >= 3.13
└── uv.lock                     uv 依赖锁文件
```

## 快速开始

### 导入主配置

仓库为公开仓库，可直接在 Quantumult X 中导入：

```text
https://raw.githubusercontent.com/rimsha-sonnet/quanx-config/main/QuanX.conf
```

`QuanX.conf` 中的 `[filter_remote]` 与 `[rewrite_remote]` 已指向同一仓库的远程地址，无需 token。

> **注意区分两种方式**：「从 URL 导入远程配置」后，你在本机修改节点、证书等属于本地配置，不会被推送。若你改为在电脑上编辑本仓库的 `QuanX.conf` 再推回 GitHub，请务必遵守下面的安全红线。

### 配置节点（安全红线）

仓库公开，**绝不能把真实的节点信息或订阅地址提交并推送到本仓库**（`validate.py` 会拦截非注释的 `[server_local]` / `[server_remote]` 行以及常见订阅/凭证特征，但 CI 兜底不如一开始不写进仓库文件）。推荐做法：

- **导入远程 `QuanX.conf` 后，在 Quantumult X App 内本地添加节点或订阅**：节点或订阅保存在手机本地配置中，公开仓库文件保持干净。
- **如果你希望节点也走配置下发**：请 fork 成**私有仓库**（或改用私有订阅转换），在自己仓库的 `[server_remote]`（订阅 URL）或 `[server_local]`（单节点）里填写。
- `QuanX.conf` 里的 `;` 注释行只是 Quantumult X 自带模板示例（`example.com` 等占位地址），不会被 App 加载。

### 开启 MITM

`Rewrites/YouTube.conf` 中的响应体修改脚本需要 MITM 才能生效：

1. 在 Quantumult X App 中生成、安装并信任 CA 证书（在 App 的 MITM 证书管理界面操作）。
2. 确认 App 当前生效配置的 `[mitm]` 中启用了仓库提供的 `hostname`（`*.googlevideo.com`、`www.youtube.com`、`m.youtube.com`、`s.youtube.com`、`youtubei.googleapis.com`）。
3. 证书密码（`passphrase`）和证书内容（`p12`）请在 Quantumult X App 本地的 MITM 设置里填写，或在本地配置的非注释行填写；**不要提交回公开仓库**（`QuanX.conf` 里的 `;passphrase =` 与 `;p12 =` 只是注释示例，`validate.py` 也只拦截非注释的非空值）。

`QuanX.conf` 当前只保留上述 YouTube 相关 MITM 域名，其他重写和策略组已清理。

#### 重要：更新主配置时 MITM 证书的处理（避免证书“失效”）

本仓库的 `QuanX.conf` **不包含你的私人证书内容**（`p12` 和 `passphrase` 都是注释或空值，不能把私钥推到公开仓库）。Quantumult X 加载一份配置时，HTTPS 解密所用的 CA 以**当前生效配置里 `[mitm]` 的 `p12` / `passphrase`** 为准，**不会自动沿用另一份配置里填过的证书**（[社区 QX 模板审计](https://github.com/braver-braver/QxRuleSet/pull/40) 同样指出：`[mitm]` 缺少 `passphrase` / `p12` 时 HTTPS 解密不会生效）。

因此分三种情况：

1. **只是让仓库里的 `Rules/*.list` 或 `YouTube.conf` 更新生效（日常最常见）**：
   不要去「配置 → 更新」重拉整个远程 `QuanX.conf`。直接在 QX 的「过滤器 → 远程资源」和「重写 → 远程重写」里手动刷新对应 tag 即可，**本机证书完全不受影响**。
2. **仓库改了 `QuanX.conf` 本体（比如这次新增 `ProxyExtra` / `ChinaExtra`），需要把改动合进你手机上的配置**：
   - 如果你平时使用的是**本地副本配置**（推荐）：不要重新导入远程 URL 覆盖本地配置。只需对照新 `QuanX.conf` 手动改动的几行（例如新增的那两行 `ProxyExtra`、`ChinaExtra`）加到你本地配置对应位置，或者直接按下面第 3 条「手动添加过滤器」单独补齐，**原有的证书和节点一行都不用动**。
   - 如果你用的是 **URL 订阅远程主配置**（点了「配置 → 从 URL 下载/更新」或勾选了自动更新远程主配置）：更新后 QX 会加载仓库版的 `[mitm]`（其中没有 `p12`/`passphrase`）。你需要在更新完成后，进 QX 的 **「设置 → 更多设置 → MitM / HTTPS 解密」**（或当前配置编辑页的 MitM 部分）重新「生成新证书」或「从文件导入已有 p12 证书」，并确保描述文件已在 **iOS 系统「设置 → 通用 → VPN 与设备管理」安装、且在「设置 → 通用 → 关于本机 → 证书信任设置」开启完全信任**。
   - **如果你曾经在 iOS 里信任过的那张 CA 证书还在系统里**（没有重新生成新 CA，只是重新填入了原 `p12` 和原密码），iOS 描述文件不需要重装，重开一次 QX 开关即可恢复解密。
3. **想彻底不受远程主配置覆盖 MITM 影响（最省心）**：
   以本仓库 `QuanX.conf` 为底本，在 QX 里「保存为本地配置」（或导出到「我的 iPhone」编辑），之后节点订阅、证书都在这份本地配置里维护。上游仓库的改动只需查看提交 diff 后手动合并需要的部分（`[filter_remote]` 新增的 `.list` URL 本身也可以随时在 QX 过滤器列表里手动添加，**不依赖更新整个主配置**）。


## 分流设计

分流规则围绕“封禁置顶、具体服务在前、泛匹配与 `geoip` 兜底在后”组织。`[filter_remote]` 从上到下的配置顺序如下：

0. 封禁：`ClaudeBlock.list`（`tag=ClaudeBlock`）置顶，拦截 Claude Code / Claude 核心 API、登录、更新、遥测域名及 Anthropic 自有 ASN（`399358`）与自有 IP 前缀（避开 Cloudflare / Google Cloud 共享 IP，防误伤）。
   - 紧随其后是两个 QX 内置资源：`FILTER_REGION, tag=CN, force-policy=direct`（中国区域 IP 规则，强制直连）与 `FILTER_LAN, tag=LAN, force-policy=direct`（局域网规则，强制直连）。
1. 直连服务远程规则：微信、腾讯全系（Tencent）、阿里全系（Alibaba）、支付宝、抖音、哔哩哔哩、Apple 全球（不区分地区，含私有网络后缀）。
2. 海外代理服务远程规则：X（含 SpaceX / SpaceXSI / Cursor 补充）、TikTok、Telegram、Spotify、Netflix、Instagram、ChatGPT、OpenAI、Muse。
3. Google 系远程规则：Gemini、YouTube 在前，Google 泛匹配在后。
4. 泛域名补盲规则：`ProxyExtra.list`（海外代理后缀补盲）在前，`ChinaExtra.list`（国内直连后缀补盲）在后。两个列表只取 `HOST` 与 `HOST-SUFFIX`（去掉上游的模糊 `HOST-KEYWORD` 和 `USER-AGENT`），并由 `sync_rules.py` 自动剔除与以上所有列表重叠的条目（排除裸 `cn`/`ms` 后缀），因此只接管前面规则都未命中的域名，不抢占任何已有规则。抽样常见中外网站中，域名规则直接命中率从 54/127 提升到 114/127，减少未收录域名先去国内 DoH 查 IP 再猜 `geoip` 的比例。

`[filter_local]` 中的规则按从上到下顺序为：

- 本地/保留网段 IP 直连（7 条 `ip-cidr` / `ip6-cidr`：127/8、169.254/16、224/4 及对应 IPv6 段等）。
- 海外代理域名补充（共 27 个 `host-suffix ... proxy`，含 `browserleaks.com/org/net` 3 个泄露测试域名，以及维基百科、Reddit、GitHub、StackOverflow、Medium、Discord、Pixiv、Hugging Face 等 24 个常用海外后缀）。常用海外站点在域名层直接命中代理，无需先向国内 DoH 解析 IP 再做 `geoip` 判断，减少解析延迟和 DNS 污染干扰。
- 国内常用域名补充（38 个 `host-suffix ... direct`：百度、网易、微博、知乎、小红书等），让这些已知国内域名直接在域名层命中直连（优酷 `youku.com`、虎牙 `huya.com`、斗鱼 `douyu.com` 已由 `Taobao` 和 `QQ` 远程直连列表覆盖，不重复写入）。注意这里**刻意不加裸 `cn` 后缀**，以免与 `Google.list` / `YouTube.list` 中的 `google.cn`、`gstatic.cn`、`ggpht.cn` 代理规则冲突。
- 最后依次是 `geoip, cn, direct` 和 `final, proxy`。

以上本地域名与全部远程规则的策略重叠冲突（含后缀覆盖判定）经实测为 **0**；此外 `validate.py` 会在 CI 中自动拦截新增的跨 `.list` 文件相同规则的精确策略冲突。

关于未命中任何域名规则的陌生域名：它们不会直接落入 `final, proxy`，而是会先经本地配置的 DoH 解析出 IP 后参与 IP 类规则（如 `geoip, cn`）匹配，未判为国内 IP 的才最终进入 `final, proxy` 走代理。因此陌生海外域名会多一次国内 DoH 查询，且理论上存在被污染解析为国内 IP 而直连的小概率风险；常见站点已通过上面的本地后缀覆盖。

规则来源：

- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script)（`QQ.list` 同步自上游 `Tencent`、`Taobao.list` 同步自上游 `Alibaba`，`Apple.list` 与 `Google.list` 为上游全量加私有网络/本地补充域名）
- [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules)

## TikTok 兼容说明

`snssdk.com` 是抖音与 TikTok 共用的字节跳动 SDK 域名，已统一由 `DouYin.list` 直连，并从 `TikTok.list` 中移除同名 `proxy` 后缀规则，避免两份规则互相冲突。TikTok 自身的专属域名（`tiktok.com`、`tiktokv.com`、`musical.ly`、`isnssdk.com` 等）仍由 `TikTok.list` 走代理。使用时建议：

- 选择原生、干净或明确支持 TikTok 的节点；TikTok 对数据中心 IP 检测较严格。
- 区域内容主要由出口 IP 决定，切换地区时直接切换 TikTok 使用的节点或策略组。
- 不建议对本仓库的 TikTok 规则叠加旧式改参数重写，最新版 TikTok 通常只需分流到可用节点。
- 如果同时使用抖音，抖音域名继续由 `DouYin.list` 直连；仅 TikTok 相关流量走代理。

## YouTube 增强

`Rewrites/YouTube.conf` 配合 `Scripts/yt-auto-*.js` 实现（脚本由公开 raw 地址远程加载，需开启 MITM）：

- 去除视频流 `ctier=L` 广告参数，拦截 `oad`、广告统计、`pagead`、`ad_break` 等广告端点
- 修改播放器响应中的广告位与播放配置（含 `removeShortsAds` 去除 Shorts 信息流广告；`blockShorts` 开关默认关闭，不移除 Shorts 功能入口）
- 修改播放配置开启后台播放能力（`backgroundAbility.active` 等），实际能否后台播放仍受 YouTube 账号与客户端策略影响
- 支持 `autoHd` 最高清晰度协商（默认请求脚本启用）与离线缓存参数处理
- 不修改字幕与字幕翻译，不默认隐藏 Shorts 底部入口

重写规则集中在 `Rewrites/YouTube.conf`，由 `QuanX.conf` 的 `[rewrite_remote]` 拉取；脚本通过公开 raw 地址引用。

> 注意：新版 YouTube app 的播放流会改用 `initplayback` 的 UMP/SABR 响应，部分内容由服务端加密返回。此时脚本只能继续拦截可识别的广告端点，无法保证去除所有内嵌广告；如 app 仍保留少量广告，属于当前播放流的限制。

## 规则来源与自动同步

分流规则分为两类维护方式，归属声明在 [`Tools/sources.toml`](Tools/sources.toml) 中：

- **托管同步规则**（`[[list]]` 中的 20 个文件）：由 `Tools/sync_rules.py` 按声明从上游生成，并在生成时合并本地补丁。**不要直接手改这些文件的正文**，否则下次同步会被覆盖。
  - `extra`：本地固定追加的规则（写 `"规则类型,匹配值"`，不写策略列），例如抖音的图片 CDN / `zijieapi.com`、X 的 SpaceX / SpaceXSI / Cursor 域名与 ASN 网段。
  - `exclude`：强制排除的上游规则（例如 `Apple.list` 排除 `akadns.net`、`TikTok.list` 排除 `snssdk.com`）。
  - `exclude_from`：从本文件中减去另一个 `.list` 的条目（例如 `OpenAI.list` 自动减去 `ChatGPT.list`）。
  - `allow_types`：只保留指定规则类型（例如 `ProxyExtra` 和 `ChinaExtra` 只保留 `HOST` 与 `HOST-SUFFIX`，排除模糊关键词和 UA）。
  - `exclude_overlaps_from`：剔除与参照列表存在域名交集的条目（含父后缀/子后缀、精确主机落在后缀内等重叠关系）；写 `"@filter_local"` 时额外参照 `QuanX.conf` 的 `[filter_local]` 域名规则，保证补盲列表与现有配置零重叠。
  - 策略统一取该条目声明的 `policy`，**不输出 Surge 专用的 `no-resolve` 参数**（Quantumult X 原生不支持 `no-resolve`，上游 `blackmatrix7` QX 原生列表均为 `类型,值,策略` 三列），`# TOTAL` 自动计算，同文件内被父后缀覆盖的冗余子域自动去重。
  - `tag` 与 `QuanX.conf` 中的远程引用保持一致，修改规则时请保持 `tag` 不变（见下方说明）。
- **人工维护规则**（`unmanaged_files`）：`Muse.list` 与 `ClaudeBlock.list` 完全手工维护，同步脚本永远不会改动它们。另外 `ChatGPT.list` 在 `[[list]]` 中通过固定 `extra` 维护 5 条专用子集（上游无独立 ChatGPT 目录）。

常用命令（Python >= 3.13，只用标准库，无需安装依赖）：

```bash
# 1. 预览上游最新规则带来的变化（不修改任何文件）
python3 Tools/sync_rules.py --check

# 2. 执行同步，写入 Rules/*.list
python3 Tools/sync_rules.py

# 3. 只同步指定的某几个文件（支持 tag 或文件名）
python3 Tools/sync_rules.py --only DouYin,X

# 4. 离线重放（从本地目录读取上游缓存，用于测试或离线环境）
#    目录结构为 DIR/bm7/<上游名>/<上游名>.list 与 DIR/ls/<规则名>.txt
python3 Tools/sync_rules.py --source-dir /path/to/sources

# 5. 离线全量校验（每次修改后、提交前必跑）
python3 Tools/validate.py

# 6. 运行工具离线单元测试（不联网、不修改仓库 Rules/）
python3 -m unittest discover -s Tools/tests -v
```

**安全保护机制**：
- 上游文件拉取失败、HTTP 非 200、解析出 0 条规则时立即中止，不修改任何文件。
- 单个文件的“非冗余规则减少超过 50%”时中止并提示（防止上游异常删减直接推上手机），如确认上游属正常大幅清理，人工核实后再加 `--allow-shrink` 执行。
- 脚本是幂等的：上游未变化时重复执行 `sync_rules.py` 不会产生任何 diff。

### 独立导出 Loyalsoldier 规则（辅助排查用）

`Tools/convert_loyalsoldier.py` 只把 Loyalsoldier 规则**独立导出到指定目录**，不会写入或合并到 `Rules/`（避免污染已生成的规则文件）：

```bash
python3 Tools/convert_loyalsoldier.py --only private,telegramcidr --out-dir /tmp/qx-ls-export
```

## 自动校验与定时上游同步（GitHub Actions）

仓库配了两个互不依赖的 workflow：

### 1. `Validate`（`.github/workflows/validate.yml`）

- **触发时机**：推送到 `main`、任何 Pull Request、或在 Actions 页面手动触发。
- **做什么**：在 Python 3.13 环境下运行 `python3 Tools/validate.py`、`python3 -m unittest discover -s Tools/tests -v` 以及 `bash -n Tools/open_sync_pr.sh`。
- **特点**：`permissions: contents: read` 只读权限，全程不访问上游规则网站，即使第三方上游故障也不影响校验结果。
- 改 `tag`、删漏 `# TOTAL`、IP 规则漏 `no-resolve`、跨文件策略冲突、MITM 漏配、误提交订阅/证书凭证等问题都会被直接拦下。

### 2. `Sync Upstream Rules`（`.github/workflows/sync-upstream.yml`）

- **触发时机**：每周一北京时间 **10:23**（UTC `02:23`）自动运行；也可随时在 GitHub 网页 **Actions → Sync Upstream Rules → Run workflow** 手动触发。
- **执行流程**：
  1. 在默认分支 `main` 最新代码上运行 `python3 Tools/sync_rules.py`。
  2. 依次跑离线校验 `validate.py` 和工具单元测试——如果生成结果有问题，工作流直接失败，**不会创建 PR**。
  3. 由 `Tools/open_sync_pr.sh` 把变更推送到固定分支 `auto/sync-upstream`，并用 `GITHUB_TOKEN` 创建（或原地更新已存在的）Pull Request 到 `main`。
- **安全约束**：
  - **绝不直接推送到 `main`**，只写入专用的 `auto/sync-upstream` 分支。
  - **只提交 `Rules/` 下的变更**（脚本有分支名校验、禁止 `SYNC_BRANCH == BASE_BRANCH`、只 `commit -- Rules/` 多重限制）。
  - **上游没变化时完全静默**：不推空提交、不开空 PR。
  - **未合并的 PR 不堆积**：下周同步时直接强制刷新 `auto/sync-upstream` 分支并更新原 PR，不会每周新建一堆分支和 PR。
  - **防误删保护**：若某文件非冗余规则减少超 50%，同步直接中止，不会生成 PR；确认上游属正常大清理时，手动运行工作流可勾选 `allow_shrink` 输入项。
  - **PR 上的 CI 检查**：因为 GitHub 默认限制 `GITHUB_TOKEN` 推送后自动触发其他事件，机器人开完 PR 后会显式通过 `workflow_dispatch` 触发一次 `Validate`，让离线校验结果出现在 PR 的检查记录里。
- **合并与回滚**：
  - 人工查看 PR 里的 `diff` 和变更统计（`+新增 / -移除` 及样例行）确认无误后再合并；合并后按「手机端生效清单」刷新对应远程规则即可。
  - 如果上游某次更新带入了不想要的新域名，想永久排除：在 `Tools/sources.toml` 对应条目的 `exclude` 里加一行再同步，不要只改 `.list` 正文（否则下次同步还会拉回来）。

### GitHub 仓库权限设置（本仓库已开启）

同步机器人依赖仓库的 `Settings` → `Actions` → `General` → `Workflow permissions` 设置（直达链接：`https://github.com/rimsha-sonnet/quanx-config/settings/actions`）：

- **`Allow GitHub Actions to create and approve pull requests`**：本仓库**已勾选**（`can_approve_pull_request_reviews: true`）。
- **默认权限**：保持 **`Read repository contents and packages permissions`**（`default_workflow_permissions: read`）不变，本仓库两个工作流都在各自 YAML 内显式声明了最小 `permissions`。
- 如果你 fork 后复制了本套工作流，需要在自己的仓库里手动勾选一次上面那项开关。
- 若未开启该开关，同步脚本仍会把结果推送到 `auto/sync-upstream` 分支，随后在创建 PR 步骤报错退出并在日志中打印设置路径；也可手动基于该分支发 PR。
- 机器人使用每次运行临时签发的 `GITHUB_TOKEN`，**不需要**额外配置个人访问令牌（PAT）。

## 配置要点

- DNS 不使用系统解析，禁用 IPv6 AAAA。
- 优先使用 DoH3，本地解析使用阿里与腾讯国内 DoH（双份冗余）。
- 默认丢弃 443 端口的 STUN 和 QUIC 包。
- `[policy]` 为空，规则统一使用 Quantumult X 内置 `direct`、`proxy`、`reject` 策略，不依赖自定义策略组。
- 所有本仓库的 `[filter_remote]` URL 显式声明 `opt-parser=false`，直接按 Quantumult X 原生三列格式读取，不经过外部订阅解析器二次转换。
- `excluded_routes` 排除常见私有网段，避免本地回环和局域网流量进入代理。
- `dns_exclusion_list` 对运营商认证、银行认证、mDNS 等域名禁用占位 IP（198.18.0.0/15）映射，改用真实 DNS 解析。

## 更新规则与手机端生效

### 仓库侧怎么改

1. **更新上游分流规则**：跑 `python3 Tools/sync_rules.py`（或先 `--check` 预览），然后 `python3 Tools/validate.py` 确认全绿。
2. **调整某个服务的本地补充/排除域名**：编辑 `Tools/sources.toml` 中对应条目的 `extra` / `exclude`，再跑 `python3 Tools/sync_rules.py` 生成正文。
3. **修改人工维护内容**（`Muse.list`、`ClaudeBlock.list`、`QuanX.conf` 的 `[filter_local]`、`Rewrites/YouTube.conf` 与 `Scripts/`）：直接改对应文件；修改 `.list` 时注意保持 `IP-CIDR` 带 `no-resolve` 并同步 `# TOTAL`（`validate.py` 会检查）。
4. **校验与提交**：运行 `python3 Tools/validate.py` 和 `python3 -m unittest discover -s Tools/tests -v` 通过后提交（会触发 `Validate` 工作流）。建议把“上游规则同步”与“YouTube 脚本改动”分成不同的提交，出问题时可以单独 `git revert`。

### 手机端生效清单

仓库推送后，手机上的 Quantumult X 不会立刻变化，按改动范围操作：

1. **只改了 `Rules/*.list`**：进入 QX 过滤器/远程资源列表，手动刷新对应的 tag（如 `DouYin`、`X`）。默认自动更新间隔为 24 小时，手动刷新可立即生效。
2. **改了 `QuanX.conf`（新增/删除/排序远程引用、`[filter_local]`、`[mitm]` 等）**：
   - **注意先读上文「重要：更新主配置时 MITM 证书的处理」**：重拉远程 `QuanX.conf` 会让仓库版 `[mitm]`（无私人证书）成为当前配置，需要你随后在本机 MITM 设置里重新填入/导入自己的 `p12` 与密码。
   - 如果不想动现有证书，建议**不要整体重拉主配置**，只对照 `QuanX.conf` diff 修改你需要的那几行（或者只用下方的「手动添加过滤器」补齐新增列表）。若你确实使用远程主配置更新，更新完成后在 QX 的 MitM 设置中重新导入本机证书。
   - **本次新增了两个远程列表 `tag=ProxyExtra`（海外代理补盲）和 `tag=ChinaExtra`（国内直连补盲）**：最省心的生效方式是不更新整个主配置，直接在 QX 的「过滤器 → 远程资源 → 右上角添加」里手动添加下面两个 URL（添加时不要勾选「强制单策略替换」/ 不设置强制策略，让 `.list` 内自带的 `proxy` 或 `direct` 策略生效）：
     - `https://raw.githubusercontent.com/rimsha-sonnet/quanx-config/main/Rules/ProxyExtra.list`（`tag` 填 `ProxyExtra`）
     - `https://raw.githubusercontent.com/rimsha-sonnet/quanx-config/main/Rules/ChinaExtra.list`（`tag` 填 `ChinaExtra`）
   - 原有的 20 个 tag 未变，不会残留。手动添加后把顺序排在现有 `Google` 列表之后即可（补盲规则只接管前面规则未覆盖的域名）。
   - **删除远程引用需手动清理旧条目**：从 `QuanX.conf` 移除某个远程规则后，已添加进 QX 列表的旧 tag 不会自动消失，需在过滤器列表手动左滑删除。
   - **不要随意修改已有 `tag` 名**：修改 tag 会导致 QX 新增一个新条目并残留旧条目。`Tools/validate.py` 会检查 `tag` 与 `sources.toml` 保持一致。
   - 改动 `[mitm] hostname` 后，如证书已安装信任，重开 QX 开关即可。
3. **改了 `Rewrites/YouTube.conf` 或 `Scripts/yt-auto-*.js`**：刷新 QX 里的 `YouTube` 远程重写；如改了 `QuanX.conf` 中的 `rewrite_remote` 配置需更新主配置；然后把 YouTube App 从后台彻底划掉重新打开（脚本配置与播放会话有缓存）。

## 隐私说明

本仓库为公开仓库，当前保持以下约束并由 `Tools/validate.py` 自动检查：

- 已跟踪文件中不包含真实节点、订阅地址、账号信息或证书内容；`[server_local]`、`[server_remote]` 均无启用的配置行，`[mitm]` 的 `passphrase` 与 `p12` 均为空注释。
- 规则与重写文件正文不包含订阅凭证特征（如 `ss://`、`trojan://`、`Cookie:`、`sessionid=` 等）。
- 配置模板里的示例地址使用 `example.com` 等 QX 模板自带的占位域名，不含私人域名。
- `.gitignore` 已忽略 `.venv/`、`.uv-cache/`、`__pycache__/`、`.DS_Store`、`.claude/` 以及本地笔记文件 `对话记录.md`（该文件未被 Git 跟踪，仅存在于本地工作目录）。

## 免责声明

本仓库仅供学习和个人参考使用，不提供节点、订阅或其他网络服务。使用本配置产生的一切后果由使用者自行承担。

