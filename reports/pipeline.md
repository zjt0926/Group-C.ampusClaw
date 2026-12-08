# 流水线：推送即构建 · 交付验证阶段

> 记录日期：2026-12-08
> 仓库：https://github.com/zjt0926/Group-C.ampusClaw
> 推送：`70913ff..7ed553e main -> main`
> 工作流运行：https://github.com/zjt0926/Group-C.ampusClaw/actions/runs/48063342722

## 一、运行结果

| 项 | 值 |
| --- | --- |
| 运行编号 | `48063342722` |
| 触发方式 | push 到 `main` |
| 运行提交 | `7ed553eb95cabdddab0a98791b073468b8bf71ae` |
| 工作流 | `.github/workflows/ci.yml` |
| 结论 | `success`（check 与 build-image 两个 job 均 success） |

`check` job（job id `147466829979`）步骤全部 success：

```
Set up job → checkout → setup-python → Create clean environment
→ Unit and injection tests（make check）→ Secret scan and dependency audit（make check-security）
```

`build-image` job（job id `147467433522`）步骤全部 success：

```
checkout → setup-buildx → Log in to GHCR
→ Build image tagged by commit SHA
→ Smoke test image without source
→ Reverse lookup revision label
```

GitHub 对匿名请求不开放 job 日志下载（`403 Must have admin rights`），因此本记录以 API 返回的步骤状态为准；步骤本身是可点开的公开运行页面。

## 二、镜像与提交的反查链

- 镜像：`ghcr.io/zjt0926/campusclaw:7ed553eb95cabdddab0a98791b073468b8bf71ae`
- 构建参数：`GIT_SHA=7ed553eb95cabdddab0a98791b073468b8bf71ae`
- 标签：`org.opencontainers.image.revision=7ed553eb95cabdddab0a98791b073468b8bf71ae`
- 冒烟：`docker run --entrypoint python <image> -c "import app"` 输出 `image ok`
- 反查：`docker image inspect <image> --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'` 输出上述提交 SHA

本地同规则验证（实现提交 `7ac41f6`）：

```
$ docker inspect --format '{{json .Config.Labels}}' campusclaw-web:7ac41f68b91d
{"org.opencontainers.image.revision":"7ac41f68b91d", ...}
```

即“镜像编号 → 提交 SHA → 代码”的链路在两个环境都成立。

## 三、与本地同一条命令

CI 的 check job 执行：

```
make check PYTHON=.venv/bin/python
PYTHON=.venv/bin/python make check-security
```

与本地 `make check` / `make check-security` 是同一份 Makefile 与同一份 `scripts/check_security.sh`，没有另写一套 CI 专用脚本。

## 四、门禁先红后绿与主干保护

- 先红后绿：`reports/gate-red-green.md` 第 4 节记录了故意改坏期望值后 `1 failed, 50 passed`、退出码 1，以及恢复后 `51 passed`、退出码 0。
- 主干保护：本次未在 GitHub 仓库设置 `main` 的分支保护规则（需要仓库管理员权限）。因此“红灯推送必被 GitHub 拒绝”这一层尚未配置；CI 会在红灯时失败，但不能阻止管理员直接合入。报告第 5 节如实保留这一层缺口。

## 五、复跑

```bash
git push origin main          # 触发 ci
# 打开 https://github.com/zjt0926/Group-C.ampusClaw/actions 查看最新运行
docker image inspect ghcr.io/zjt0926/campusclaw:<commit> \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
```
