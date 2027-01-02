## 变更说明

<!-- 简要说明这个 PR 改了什么、为什么改 -->

## 变更范围

- [ ] 规则文件 `Rules/*.list`（托管文件应改 `Tools/sources.toml` 后运行 `python3 Tools/sync_rules.py`，不要手改正文）
- [ ] 主配置 `QuanX.conf`（`[filter_local]`、`[mitm]`、`[dns]` 等）
- [ ] YouTube 重写与脚本（`Rewrites/YouTube.conf`、`Scripts/`）
- [ ] 工具 / CI / 文档（`Tools/`、`.github/`、`README.md`）

## 自查清单

- [ ] 已在本地运行 `python3 Tools/validate.py` 通过
- [ ] 已运行 `python3 -m unittest discover -s Tools/tests -v` 通过（涉及 `Tools/` 时必跑）
- [ ] 若改动托管规则文件，已先更新 `Tools/sources.toml`，正文由 `sync_rules.py` 生成且 `# TOTAL` 正确
- [ ] `filter_remote` 已有条目的 `tag` 保持不变；若删除或改名 tag，已在 PR 中说明需要在 QX App 手动删除旧条目
- [ ] 未在规则里添加 Surge 专用的 `no-resolve` 参数（Quantumult X 原生不支持）
- [ ] YouTube 重写涉及的域名均已被 `[mitm] hostname` 覆盖，且未改动字幕相关逻辑
- [ ] `QuanX.conf` 未包含真实的节点信息、订阅地址、证书 `passphrase` 或 `p12`（公开仓库安全红线）
