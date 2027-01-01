#!/usr/bin/env bash
# 将 sync_rules.py 产生的 Rules/*.list 变更推送到固定远端分支并创建/更新 PR。
# 绝不直接推送到 BASE_BRANCH，不切换本地分支，也绝不提交 Rules/ 以外的文件。
#
# 前置条件：
#   已在本地完成 python3 Tools/sync_rules.py 与 python3 Tools/validate.py。
#
# 环境变量：
#   GH_TOKEN         GitHub token（gh CLI 使用；DRY_RUN=1 时可省略）
#   SYNC_BRANCH      PR 源分支，默认 auto/sync-upstream（专用分支，会被强制覆盖以保持干净）
#   BASE_BRANCH      PR 目标分支，默认 main
#   REMOTE           git 远端名，默认 origin
#   SYNC_TITLE       PR 标题
#   DRY_RUN          设为 1 时只打印将提交的内容摘要，不 fetch、不 commit、不 push、不调用 gh

set -euo pipefail

SYNC_BRANCH="${SYNC_BRANCH:-auto/sync-upstream}"
BASE_BRANCH="${BASE_BRANCH:-main}"
REMOTE="${REMOTE:-origin}"
SYNC_TITLE="${SYNC_TITLE:-chore(rules): 同步上游分流规则}"
DRY_RUN="${DRY_RUN:-0}"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "[ERROR] 当前目录不是 git 仓库" >&2
  exit 1
fi

if [[ "$DRY_RUN" != "1" && -z "${GH_TOKEN:-}" ]]; then
  echo "[ERROR] 缺少环境变量 GH_TOKEN" >&2
  exit 1
fi

if [[ "$SYNC_BRANCH" == "$BASE_BRANCH" ]]; then
  echo "[ERROR] SYNC_BRANCH 不能与 BASE_BRANCH 相同" >&2
  exit 1
fi

for br in "$SYNC_BRANCH" "$BASE_BRANCH"; do
  if [[ ! "$br" =~ ^[A-Za-z0-9][A-Za-z0-9._/-]*$ ]]; then
    echo "[ERROR] 非法分支名: $br" >&2
    exit 1
  fi
done

# 只暂存规则目录下的变更，避免误带其他本地修改
git add -- Rules/

if git diff --cached --quiet -- Rules/; then
  echo "Rules/ 无变更，不创建或更新 PR。"
  exit 0
fi

DIFF_STAT="$(git diff --cached --stat -- Rules/)"

if [[ "$DRY_RUN" == "1" ]]; then
  echo "[DRY_RUN] 将把以下 Rules/ 变更提交并推送到 ${REMOTE} 的分支 ${SYNC_BRANCH}（目标 ${BASE_BRANCH}）："
  echo "$DIFF_STAT"
  exit 0
fi

# 确保分支基于最新的远端目标分支，避免把过期 base 或本地其他提交带进 PR
git fetch "$REMOTE" "$BASE_BRANCH"
BASE_REF="$(git rev-parse FETCH_HEAD)"
if ! git merge-base --is-ancestor "$BASE_REF" HEAD; then
  echo "[ERROR] 当前 HEAD 未基于最新的 ${REMOTE}/${BASE_BRANCH}，请切到最新 ${BASE_BRANCH} 重新同步后再运行。" >&2
  exit 1
fi

BODY_FILE="$(mktemp "${TMPDIR:-/tmp}/qx-sync-pr-body.XXXXXX")"
trap 'rm -f "$BODY_FILE"' EXIT

RUN_LINE=""
if [[ -n "${GITHUB_SERVER_URL:-}" && -n "${GITHUB_REPOSITORY:-}" && -n "${GITHUB_RUN_ID:-}" ]]; then
  RUN_LINE="- 本次同步由 GitHub Actions 自动触发：${GITHUB_SERVER_URL}/${GITHUB_REPOSITORY}/actions/runs/${GITHUB_RUN_ID}"
fi

cat > "$BODY_FILE" <<EOF
## 变更内容

本 PR 由 \`Tools/sync_rules.py\` 按 \`Tools/sources.toml\` 自动同步上游规则生成，并已通过 \`python3 Tools/validate.py\` 离线校验与单元测试。

\`\`\`text
${DIFF_STAT}
\`\`\`
${RUN_LINE}

## 合并前请确认

- 查看上方变更统计与各文件 diff 中的样例行，确认新增/移除的域名属于预期上游调整。
- 本次未触发“非冗余规则减少超 50%”的保护（若触发，同步脚本会直接中止，不会走到本 PR）。

## 合并后手机端生效

- 本次只改动 \`Rules/*.list\`，未改动 \`QuanX.conf\` 的 \`tag\`：在 Quantumult X 中手动刷新对应远程规则 tag 即可立即生效（默认也会在 24 小时内自动更新）。

## 回滚方式

如上游本次调整引入异常域名，直接 Revert 本 PR；如需永久排除个别上游域名，请在 \`Tools/sources.toml\` 对应条目的 \`exclude\` 中加入后重新同步，避免下次自动同步再次带回。
EOF

git -c commit.gpgsign=false -c gpg.format=openpgp \
  -c user.name="github-actions[bot]" \
  -c user.email="github-actions[bot]@users.noreply.github.com" \
  commit -m "$SYNC_TITLE" -- Rules/

# 只推送 HEAD 到固定的机器人专用分支；绝不 push 到 BASE_BRANCH
git push --force "${REMOTE}" "HEAD:refs/heads/${SYNC_BRANCH}"

# 查找该 head 分支当前已打开的 PR（按 headRefName 匹配，兼容 gh 各版本 jq 上下文）
EXISTING_PR="$(gh pr list --base "$BASE_BRANCH" --state open --limit 100 \
  --json number,headRefName \
  --jq "[.[] | select(.headRefName == \"${SYNC_BRANCH}\")][0].number // empty")"

if [[ -n "$EXISTING_PR" ]]; then
  echo "更新已存在的 PR #$EXISTING_PR"
  gh pr edit "$EXISTING_PR" --title "$SYNC_TITLE" --body-file "$BODY_FILE"
  gh pr comment "$EXISTING_PR" --body "已基于最新 \`${BASE_BRANCH}\` 重新同步上游规则并刷新本 PR 的提交。"
  PR_NUMBER="$EXISTING_PR"
else
  echo "创建新 PR: ${SYNC_BRANCH} -> ${BASE_BRANCH}"
  if ! gh pr create --base "$BASE_BRANCH" --head "$SYNC_BRANCH" \
    --title "$SYNC_TITLE" --body-file "$BODY_FILE"; then
    cat >&2 <<'EOF'
[ERROR] 创建 PR 失败。若提示 "GitHub Actions is not permitted to create or approve pull requests"：
请在 GitHub 仓库页面打开 Settings -> Actions -> General -> Workflow permissions，
勾选 "Allow GitHub Actions to create and approve pull requests" 并保存后重新运行本工作流。
（本次同步结果已推送到远端分支，也可手动基于该分支创建 PR。）
EOF
    exit 1
  fi
  PR_NUMBER="$(gh pr list --base "$BASE_BRANCH" --state open --limit 100 \
    --json number,headRefName \
    --jq "[.[] | select(.headRefName == \"${SYNC_BRANCH}\")][0].number // empty")"
fi

# GITHUB_TOKEN 推送不会自动触发 push/pull_request 事件，但 workflow_dispatch 一定会触发。
# 显式在同步分支上调度 validate.yml，使校验结果关联到 PR 的最新提交。
if gh workflow run validate.yml --ref "$SYNC_BRANCH"; then
  echo "已请求在分支 ${SYNC_BRANCH} 上运行 validate.yml（workflow_dispatch）。"
else
  echo "WARN: 自动触发 validate.yml 失败（需确认工作流具备 actions: write 权限），可在 Actions 页面手动运行 Validate。" >&2
fi

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  {
    echo "### 上游规则同步"
    echo ""
    echo "已推送分支 \`${SYNC_BRANCH}\` 并创建/更新 PR #${PR_NUMBER:-未知}（目标分支 \`${BASE_BRANCH}\`）。"
  } >> "$GITHUB_STEP_SUMMARY"
fi
