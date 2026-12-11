# 长缨辅学 · 国内云服务器一键部署指南（腾讯云 / 阿里云 Ubuntu）

## 1. 服务器准备
- 推荐规格：腾讯云轻量应用服务器（Lighthouse）**4核8G（或 2核4G）+ Ubuntu 24.04 LTS**。
- SSH `22` 只允许维护者固定来源地址访问。正式入口只开放域名所需的 `80`/`443`；不要把应用端口 `8000` 暴露到公网。
- `8000` 只可用于受限的临时迁移检查；正式账号登录前必须配置有效域名证书并验证 HTTPS。

## 2. 安装 Docker & Docker Compose
```bash
curl -fsSL https://get.docker.com | sh
sudo systemctl enable --now docker
```

## 3. 拉取代码并准备课程包目录
```bash
sudo mkdir -p /opt/changying /data/changying_packs
cd /opt/changying
git clone https://github.com/liveeon8635-crypto/-primary-school-quiz-v7.git app
# 将仓库内置或本地 D:\changying_packs 下的课程包同步到 /data/changying_packs
cp -r /opt/changying/app/changying/courseware_packs/* /data/changying_packs/
```

## 4. 配置环境变量并一键启动
```bash
cd /opt/changying/app/deploy/cn-cloud
cp .env.example .env
chmod 600 .env
# 编辑 .env，务必修改 POSTGRES_PASSWORD 和 JWT_SECRET（可用 openssl rand -hex 32 生成）
nano .env

# 如需真实 AI 参与模拟课堂，先批准教师教案与演练对话外发，再将
# TEACHING_DOCUMENT_AI_EGRESS_APPROVED 改为 1；默认值 0 会阻止外部 AI 调用
docker compose up -d --build
docker compose ps
```

Compose 也会把 `.env` 加载到 app 容器，使其中列出的 AI 配置和授权开关可供应用读取。该文件含数据库凭据和 API 密钥，权限保持 `0600`，不要提交或分享。保留生产环境中用于注入独立设置的 `docker-compose.override.yml`。

新的部署使用 `.env.example` 中明确列出的功能开关值。现有腾讯云生产的作业助手和知识地图已启用，平台 AI 未启用；Compose 仅在 `.env` 未列出开关时保留这一组现行状态，避免重建应用时意外关闭功能。
`POSTGRES_PASSWORD` 会直接拼入应用的 PostgreSQL 连接地址，请使用 `openssl rand -hex 32` 生成的十六进制密码；不要使用未做 URL 编码的 `@`、`:`、`/`、`#` 或 `?` 等字符。

Compose 会用 `/health/db` 检查应用到 PostgreSQL 的连通性，并限制每个容器最多保留 3 个、每个 10 MB 的 Docker 日志文件。`/health` 只表示进程能响应，不能单独作为数据库验收。

首次检查请确认 `docker compose ps` 中 `db` 与 `app` 均为 `healthy`，并在服务器本机分别请求 `/health`、`/health/db` 和 `/v1`。HTTP 临时检查不代表正式验收通过。

### 配置 HTTPS

1. 将域名解析到服务器，并在服务器证书目录 `deploy/cn-cloud/certs/` 放置 `changyingfuxue.cn_bundle.crt` 与 `changyingfuxue.cn.key`。
2. 先备份当前 Nginx 配置，再按 `nginx.https.conf.template` 更新 `nginx.conf`；模板证书路径与 Compose 的 `./certs:/etc/nginx/certs:ro` 挂载一致。
3. 将本机 `.env` 的 `HTTP_PORT` 设为 `80`，确认域名 HTTPS 的证书、登录、图片上传和 API 均正常后，再从云防火墙关闭公网 `8000`。
4. 确认 HTTP 只跳转到 HTTPS，证书续期任务已配置且续期后会重载 Nginx。

## 5. 配置每日自动备份（凌晨 3:30）
```bash
chmod +x /opt/changying/app/deploy/cn-cloud/backup_db.sh
sudo chmod +x /opt/changying/app/deploy/cn-cloud/install_backup_cron.sh
sudo /opt/changying/app/deploy/cn-cloud/install_backup_cron.sh
```
安装脚本写入 root 的 crontab，便于访问 Docker 并写入 `/var/log/changying-backup.log`。重复运行会保留单条备份任务。备份先写入临时文件、校验 gzip 完整性后再改为正式文件名；失败时不会留下看似成功的备份。

当前脚本仍把备份保存在同一台服务器。正式验收前还要配置异地副本，并在隔离数据库完成一次恢复演练；本机文件不能作为灾难恢复副本。
