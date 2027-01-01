# Quantumult X 配置

自用的 Quantumult X 配置仓库，包含按服务拆分的远程分流规则、YouTube 去广告与后台播放脚本，以及规则同步与离线校验工具。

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
│   └── ClaudeBlock.list        Claude Code / Claude 服务封禁（reject，置顶优先匹配）
├── Scripts/                    Quantumult X 本地重写脚本
│   ├── yt-auto-header.js       YouTube 请求头处理
│   ├── yt-auto-request.js      YouTube 请求体处理
│   └── yt-auto-response.js     YouTube 响应体处理
├── Tools/
│   ├── sources.toml            上游来源与本地补丁声明（同步唯一数据源）
│   ├── sync_rules.py           按 sources.toml 同步生成 Rules/*.list
│   ├── validate.py             离线一致性、安全与 MITM 覆盖校验
│   ├── open_sync_pr.sh         把规则变更推到固定分支并创建/更新 PR（绝不直推 main）
│   ├── convert_loyalsoldier.py 独立导出 Loyalsoldier 规则到指定目录（不修改 Rules/）
│   └── tests/                  纯离线单元测试（同步、转换与 PR 脚本）
├── .github/workflows/
│   ├── validate.yml            push / PR 时自动运行离线校验与工具测试（不联网）
│   └── sync-upstream.yml       每周定时（及手动）同步上游规则并自动开 PR
├── pyproject.toml              uv 项目配置，Python >= 3.13
└── uv.lock                     uv 依赖锁文件
```

## 快速开始

### 导入主配置

仓库为公开仓库，可直接在 Quantumult X 中导入：

```text
https://raw.githubusercontent.com/rimsha-sonnet/quanx-config/main/QuanX.conf
```

`QuanX.conf` 中的 `[filter_remote]` 已指向同一仓库的 `Rules/*.list`，无需 token。

### 配置节点

编辑 `[server_local]` 或 `[server_remote]`，添加自己的节点或机场订阅。仓库默认不包含节点、订阅地址和认证信息。

### 开启 MITM

YouTube 脚本需要 MITM 才能处理请求：

1. 在 Quantumult X 中安装并信任证书。
2. 在 `[mitm]` 的 `hostname` 中保留或补充需要的域名。
3. 将证书密码和证书内容填写到 `[mitm]` 的注释位。

`QuanX.conf` 当前只保留 YouTube 相关 MITM 域名，其他重写和策略组已清理。

## 分流设计

规则按“封禁优先、具体服务次之、泛匹配兜底”排序：

0. 封禁：`ClaudeBlock.list` 置顶，拦截 Claude Code 核心 API、登录与更新域名及 Anthropic 自有 IP（AS399358）。
1. 直连服务：微信、腾讯全系（Tencent）、阿里全系（Alibaba）、支付宝、抖音、哔哩哔哩、Apple 全球（不区分地区）与私有网络，以及 `[filter_local]` 中的国内常用域名。
2. 海外代理服务：X、TikTok、Telegram、Spotify、Netflix、Instagram、ChatGPT、OpenAI、Muse，以及 `[filter_local]` 中的常用海外域名（维基百科、Reddit、GitHub、StackOverflow、Discord 等）。
3. Google 系：Gemini、YouTube 在前，Google 泛匹配在后。
4. 本地兜底：本地/保留网段 IP（127/8、169.254/16、224/4 及对应 IPv6 段）直连、`browserleaks` 测试域名代理 → 国内常用域名直连（百度、网易、微博、知乎、小红书等 41 个后缀）→ 常用海外域名代理（24 个后缀）→ `geoip, cn` 国内 IP 直连 → `final, proxy` 其余走代理。常用海外域名在域名层直接走代理，不再先向国内 DoH 查询 IP 做 `geoip` 判断，避免额外解析延迟与 DNS 污染干扰；未命中任何域名规则的其余站点继续按 `geoip, cn` → `final, proxy` 处理。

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

`Scripts/yt-auto-*.js` 通过本地重写实现：

- 拦截常见视频广告流与广告请求
- 调整播放参数以提升可用性
- 支持后台播放
- 不修改字幕与字幕翻译

重写规则集中在 `Rewrites/YouTube.conf`，由 `QuanX.conf` 的 `[rewrite_remote]` 拉取；脚本通过公开 raw 地址引用。

> 注意：新版 YouTube app 的播放流会改用 `initplayback` 的 UMP/SABR 响应，部分内容由服务端加密返回。此时脚本只能继续拦截可识别的广告端点，无法保证去除所有内嵌广告；如 app 仍保留少量广告，属于当前播放流的限制。

## 规则来源与自动同步

分流规则分为两类维护方式，归属声明在 [`Tools/sources.toml`](Tools/sources.toml) 中：

- **托管同步规则**（`[[list]]` 中的 18 个文件）：由 `Tools/sync_rules.py` 按声明从上游生成，并在生成时合并本地补丁。**不要直接手改这些文件的正文**，否则下次同步会被覆盖。
  - `extra`：本地固定追加的规则（写 `"规则类型,匹配值"`，不写策略列），例如抖音的图片 CDN / `zijieapi.com`、X 的 SpaceX / SpaceXSI / Cursor 域名与 ASN 网段。
  - `exclude`：强制排除的上游规则（例如 `Apple.list` 排除 `akadns.net`、`TikTok.list` 排除 `snssdk.com`）。
  - `exclude_from`：从本文件中减去另一个 `.list` 的条目（例如 `OpenAI.list` 自动减去 `ChatGPT.list`）。
  - 策略统一取该条目声明的 `policy`，所有 `IP-CIDR` / `IP6-CIDR` / `IP-ASN` 自动生成时带 `no-resolve`，`# TOTAL` 自动计算，同文件内被父后缀覆盖的冗余子域自动去重。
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

### 首次启用前需要勾选一项 GitHub 仓库设置

GitHub 仓库**默认可能关闭**“允许 Actions 创建 PR”选项。为了让每周同步机器人能自动开 PR，请确认勾选一次：

1. 打开仓库页面 **`Settings` → `Actions` → `General`**（直达链接：`https://github.com/rimsha-sonnet/quanx-config/settings/actions`）。
2. 找到 **`Workflow permissions`** 区域。
3. 勾选 **`Allow GitHub Actions to create and approve pull requests`**，点击 **`Save`** 保存。
4. 同一区域的默认权限保持 **`Read repository contents and packages permissions`** 即可——本仓库两个工作流都在各自 YAML 内显式声明了最小 `permissions`。

> 如果未勾选该选项，同步脚本仍会把结果推送到 `auto/sync-upstream` 分支，随后在创建 PR 步骤报错退出，并在日志中打印上述设置路径；你也可以手动用该分支发 PR。
> 机器人使用的是每次运行临时签发的 `GITHUB_TOKEN`，**不需要**你额外创建或配置个人访问令牌（PAT）。

## 配置要点

- DNS 不使用系统解析，禁用 IPv6 AAAA。
- 优先使用 DoH3，本地解析使用阿里与腾讯国内 DoH（双份冗余）。
- 默认丢弃 443 端口的 STUN 和 QUIC 包。
- `[policy]` 为空，规则统一使用 Quantumult X 内置 `direct`、`proxy`、`reject` 策略，不依赖自定义策略组。
- `excluded_routes` 排除常见私有网段，避免本地回环和局域网流量进入代理。
- `dns_exclusion_list` 对运营商认证、银行认证、mDNS 等域名禁用占位 IP（198.18.0.0/15）映射，改用真实 DNS 解析。

## 更新规则与手机端生效

### 仓库侧怎么改

1. **更新上游分流规则**：跑 `python3 Tools/sync_rules.py`（或先 `--check` 预览），然后 `python3 Tools/validate.py` 确认全绿。
2. **调整某个服务的本地补充/排除域名**：编辑 `Tools/sources.toml` 中对应条目的 `extra` / `exclude`，再跑 `python3 Tools/sync_rules.py` 生成正文。
3. **修改人工维护内容**（`Muse.list`、`ClaudeBlock.list`、`QuanX.conf` 的 `[filter_local]`、`Rewrites/YouTube.conf` 与 `Scripts/`）：直接改对应文件；修改 `.list` 时注意保持 `IP-CIDR` 带 `no-resolve` 并同步 `# TOTAL`（`validate.py` 会检查）。
4. **校验与提交**：运行 `python3 Tools/validate.py` 通过后提交并推送到 `main`（`QuanX.conf` 须保持不含真实节点、订阅地址与证书）。建议把“上游规则同步”与“YouTube 脚本改动”分成不同的提交，出问题时可以单独 `git revert`。

### 手机端生效清单

仓库推送后，手机上的 Quantumult X 不会立刻变化，按改动范围操作：

1. **只改了 `Rules/*.list`**：进入 QX 过滤器/远程资源列表，手动刷新对应的 tag（如 `DouYin`、`X`）。默认自动更新间隔为 24 小时，手动刷新可立即生效。
2. **改了 `QuanX.conf`（新增/删除/排序远程引用、`[filter_local]`、`[mitm]` 等）**：
   - 在 QX 中更新远程配置（拉取最新 `QuanX.conf`）。
   - **删除远程引用需手动清理旧条目**：从 `QuanX.conf` 移除某个远程规则后，已添加进 QX 列表的旧 tag 不会自动消失，需在过滤器列表手动左滑删除。
   - **不要随意修改已有 `tag` 名**：修改 tag 会导致 QX 新增一个新条目并残留旧条目。`Tools/validate.py` 会检查 `tag` 与 `sources.toml` 保持一致。
   - 改动 `[mitm] hostname` 后，如证书已安装信任，重开 QX 开关即可。
3. **改了 `Rewrites/YouTube.conf` 或 `Scripts/yt-auto-*.js`**：刷新 QX 里的 `YouTube` 远程重写；如改了 `QuanX.conf` 中的 `rewrite_remote` 配置需更新主配置；然后把 YouTube App 从后台彻底划掉重新打开（脚本配置与播放会话有缓存）。

## 隐私说明

仓库公开前已做敏感信息检查：

- 不包含节点、订阅地址、账号信息或证书内容。
- 不包含 GitHub token、API key 或 Cookie。
- 示例凭证只使用 `YOUR_SERVER_ADDRESS`、`YOUR_PASSWORD`、`YOUR_CERTIFICATE_PASSWORD` 等占位符。
- `对话记录.md` 已从 Git 索引与历史中移除，并在 `.gitignore` 中忽略。

## 免责声明

本仓库仅供学习和个人参考使用，不提供节点、订阅或其他网络服务。使用本配置产生的一切后果由使用者自行承担。

