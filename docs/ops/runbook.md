# 长缨辅学生产运维手册

> 腾讯云是当前生产环境，Render 为历史环境。老师、学生、家长和旧 iPad 使用的正式网址仍待维护者确认；本文不表示迁移或切流验收通过。
> 工程规则以 [`AGENTS.md`](../../AGENTS.md) 为准；当前工程断点以 GitHub Issue #174 为准。

## 0. 当前环境快照

腾讯云复核时间：2026-12-12 05:25–08:02（Asia/Shanghai）。07:49 `uptime` load 为 `0.02, 0.03, 0.00`，根盘使用率 42%（可用 39G），内存可用 2.5GiB；Docker 服务 active。07:35 本机 HTTPS/SNI 下 `/health`、`/health/db`、`/v1` 均为 200，TLS 校验结果为 0；07:49 `ss -ltnp` 仅见 22/80/443。08:02 `docker ps` 显示 app/db healthy、Nginx running；app 镜像标签对应 main `bf4fbea395ee7c8ac8322790bb645315421b9949`，app 只有容器内 8000/tcp，数据库只有容器内 5432/tcp，Nginx 发布 IPv4/IPv6 80/443。主机没有独立 `nginx.service`，Nginx 通过 Docker 提供。Docker 日志在 06:30–06:36 记录临时恢复核验容器删除进行中的错误；08:02 业务容器 healthy，继续观察后续日志。腾讯云安全组规则仍未从控制面读回。

| 环境 | 已核实状态 | 运维判断 |
|---|---|---|
| 腾讯云 Lighthouse | 07:49 主机在线，load `0.02, 0.03, 0.00`；根盘 42%、可用 39G；内存可用 2.5GiB；Docker active。08:02 app/db healthy，Nginx running，app 镜像标签对应 main | 07:35 HTTPS `/health`、`/health/db`、`/v1` 均为 200，TLS 校验为 0；07:49 主机 Nginx systemd 单元不存在，Nginx 由 Docker 提供；Docker 日志有临时恢复核验容器删除进行中的错误，08:02 业务容器正常，继续观察 |
| 腾讯云监听与 Compose | 07:49 `ss -ltnp` 仅见 22/80/443；08:02 Docker 状态显示 app 只有容器内 8000/tcp、db 只有 5432/tcp，Nginx 发布 IPv4/IPv6 的 80/443。发现并中和额外的 `cn-cloud-public8000.override.yml` | 主机未监听 8000；腾讯云安全组规则仍未核实 |
| 腾讯云功能配置 | 运行容器状态：`HOMEWORK_ASSISTANT`、`KNOWLEDGE_MAP` 和 `TEACHING_DOCUMENT_AI_EGRESS_APPROVED` 已启用；`PLATFORM_AI_ENABLED` 关闭；识图四项变量已配置；`AI_CONFIG_SECRET` 未设置，`JWT_SECRET` 已设置 | 未读取任何值。学校 AI Key 解密、真实调用和家长授权流程仍待验；候选 Compose 部署前须保留已启用功能及外发边界 |
| 腾讯云 HTTPS | 05:25–05:37 服务器本机域名 SNI 下 `/health`、`/health/db`、`/v1` 和 `www` 的 `/health` 均为 200；HTTP `/health` 曾返回 301 | 本机 HTTPS 与数据库探针通过；主域解析到 `139.199.210.135`，`www` DNS 无结果，公网安全组仍待核 |
| 腾讯云备份 | `changying_20261212_033001.sql.gz` 为 142,450,243 bytes、权限 `0600`；备份目录为 `0700`；`gzip -t` 通过 | 当日本机备份通过；无异地副本，本轮未重做隔离恢复 |
| 腾讯云课件目录 | 课程包及多个年级学科目录存在；`g5-fall-math`、`g5-spring-math` 显示为 `0777` | 内容与应用读取结果未核实；两处目录权限需评估 |
| Render | 维护者已确认腾讯云是当前生产；Render 作为历史环境处理。其最近一次详细状态见 2026-12-11 记录，本轮未重新读取 | 不将历史 Render 状态当成腾讯云当前故障或验收证据 |

**验收结论：未通过。** 主机端口映射已收口且本机 HTTPS 正常；在腾讯云安全组、异地备份、源/目标数据对照、AI 与用户角色流程、旧 iPad、`www` DNS 和证书续期完成前，不切换正式入口，也不下线 Render。

## 1. Render 环境拓扑

| 组件 | 配置 | 备注 |
|---|---|---|
| Web Service | `primary-school-quiz-v7`，python，plan `starter`，region `singapore` | 仍公开并自动部署 `main`；不代表当前唯一正式入口 |
| 健康检查 | `healthCheckPath: /health` | `/health` 只检查进程响应；另用 `/health/db` 检查数据库连通性 |
| 数据库 | `primary-school-quiz-v7-db`，PostgreSQL 18，plan `basic-256mb`，region `singapore` | 当前暂停；不要按正常服务处理 |
| 环境变量 | `DATABASE_URL` / `JWT_SECRET`（自动生成）/ `ACCESS_TOKEN_HOURS=12` / `REMEMBER_TOKEN_DAYS=30` | **改环境变量属高风险动作，见 §6** |
| 代码入口 | `app.py` → `changying.production` → `changying.compat.legacy` → `app_v924.py` | `app.py` 保持极薄 |

定义文件：[`render.yaml`](../../render.yaml)（**受保护路径，不要随意修改**）。

腾讯云 Compose 拓扑和现场核验步骤见 [`国内云迁移与回滚 SOP`](domestic_cloud_migration_sop.md) 与 [`腾讯云部署说明`](../../deploy/cn-cloud/README.md)。腾讯云的代码发布不由 Render 自动部署替代。

## 2. Render 部署与验收

**路径**：PR → CI 绿 → 合并 `main` → Render **自动部署**。

合并后只做观察，**不要手动再触发同一 commit 的第二次部署**（`AGENTS.md` §2）。

Render 验收：

1. 对应 commit 的 deploy = `live`；
2. `GET /health` → 200；
3. `GET /health/db` → 200；
4. `GET /v1` → 200。

> `/v1` 页面里带 `build-sha` meta，可直接核对线上跑的是哪个 commit。

## 3. Render 应用回滚

**触发条件**：合并后发现线上行为异常，且无法在几分钟内前向修复。

步骤：

1. 记录当前线上 commit（`/v1` 的 `build-sha`）与异常现象；
2. Render Dashboard → 该服务 → **Deploys** → 找到上一个确认正常的 deploy；
3. 对其执行 **Rollback / Redeploy**（Render 会按该 deploy 的 commit 重新部署）；
4. 回滚后复验：deploy = `live`、`/health` 200、`/health/db` 200、`/v1` 200、`build-sha` 等于目标 commit；
5. 在 Issue #174 记录：异常、回滚到的 commit、回滚时间、后续修复计划。

注意：

- 回滚只改变**运行代码**，不改变数据库 schema；若本次发布含 schema 变更，见 §4。
- 回滚后不要让 `main` 与线上 commit 长期分叉，尽快提修复 PR 恢复到 `main`。

## 4. 数据变更回滚

迁移类改动必须**先可回滚再上线**。仓库已有工具：

| 文件 | 用途 |
|---|---|
| [`scripts/m1_rollback.sql`](../../scripts/m1_rollback.sql) | 仅删除 M1（晚托作业助手）新增的三张表：`help_requests`、`homework_recipients`、`homework_notices`，子表优先 |
| [`scripts/m1_verify_counts.sql`](../../scripts/m1_verify_counts.sql) | **只读**核心表行数，用于生产与恢复库对比 |

关键顺序（`m1_rollback.sql` 头部已注明）：

1. 先在 **scratch 库**演练一遍；
2. 回滚应用代码（revert 对应 PR 的合并提交）；
3. 再执行 schema 回滚 SQL。

> 只执行 SQL 而不回滚代码是无效的：应用下次启动会 `create_all` 把空表重新建出来。

## 5. 备份与恢复

### 5.1 Render 平台备份

Render 的 Postgres 实例当前处于暂停状态，不能假定自动备份或连接可用。恢复操作前，先由维护者确认服务状态、备份可用性与数据保留策略。

如果 Render 数据库恢复可用，仍须以 Render Dashboard → 数据库 → Backups 页面确认实际备份与保留时间。

### 5.2 手工逻辑备份

需要临近时间点的快照时：

```bash
pg_dump "$DATABASE_URL" -Fc -f changying-$(date +%Y%m%d-%H%M).dump
```

- 只在受控终端执行，`DATABASE_URL` 从对应环境的受控配置读取，**不要写进仓库、Issue、聊天或日志**；
- 备份文件不要提交到 git。

腾讯云目前仅确认服务器本机有备份文件；尚无异地副本和隔离恢复证据。该文件不能替代灾难恢复副本。

### 5.3 恢复演练（必须定期做）

1. 新建一个 **scratch 数据库**（不要用生产库）；
2. `pg_restore -d <scratch_url> --no-owner changying-*.dump`；
3. 对 scratch 库跑 [`scripts/m1_verify_counts.sql`](../../scripts/m1_verify_counts.sql)；
4. 与生产同一脚本的结果对比：行数应一致，差异应是备份之后新增的行，且能解释；
5. 记录演练时间、备份文件、比对结论。

> 没有演练过的备份不算备份。

## 6. 禁止事项（对齐 `AGENTS.md` §2 / §6）

- ❌ 对同一 commit 重复手动触发部署；
- ❌ 修改 `render.yaml`、`changying/production.py`、Secrets、环境变量（须单独识别并授权）；
- ❌ 让测试连接生产 PostgreSQL；
- ❌ 在生产库上跑 DDL 演练、批量写入或不可逆操作；
- ❌ 把任何密钥、连接串、恢复码写进 Issue / PR / 测试 / 日志 / 聊天。

## 7. 故障处理清单

按顺序排查，每步都记录证据（时间、日志片段、commit）。

| 现象 | 先看什么 | 常见原因 |
|---|---|---|
| 部署后实例起不来 | Deploy logs | 依赖安装失败、`DATABASE_URL` 缺失/失效、启动期异常 |
| `/health` 非 200 | 实例日志 + 数据库状态 | 应用未监听、DB 不可连、健康检查超时 |
| `/v1` 5xx 上升 | error/critical 日志 | 代码缺陷、DB 连接耗尽、慢查询 |
| 数据库连接失败 | Render 数据库状态页 | 实例维护、连接数上限、网络 |
| 页面能开但数据不对 | 只读核对 `m1_verify_counts.sql` | 数据问题 → 走 §5.3 对比备份 |

升级路径：**先止损**（回滚，§3）→ 再定位 → 再前向修复。不要在故障中同时改代码和改 schema。

## 8. 变更前检查清单

- [ ] 改动是否触及受保护路径？（`.github/**`、`GOVERNANCE.md`、`docs/adr/**`、`render.yaml`、`Dockerfile`、数据库迁移、环境变量）
- [ ] 是否含 schema 变更？若有，回滚 SQL 是否已写好并在 scratch 库演练？
- [ ] 上线前是否确认过最近一次备份可用？
- [ ] 验收三件套是否明确（deploy live、`/health`、`/v1`）？
- [ ] 是否已在本 Issue #174 记录 baseline / PR / 预期部署 commit？
