# 长缨辅学 · 国内云服务器一键部署指南（腾讯云 / 阿里云 Ubuntu）

## 1. 服务器准备
- 推荐规格：腾讯云轻量应用服务器（Lighthouse）**4核8G（或 2核4G）+ Ubuntu 24.04 LTS**。
- 防火墙放行端口：`22`（SSH）、`8000`（备案前过渡访问）、`80`/`443`（备案后正式域名访问）。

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
# 编辑 .env，务必修改 POSTGRES_PASSWORD 和 JWT_SECRET（可用 openssl rand -hex 32 生成）
nano .env

# 如需真实 AI 参与模拟课堂，先批准教师教案与演练对话外发，再将
# TEACHING_DOCUMENT_AI_EGRESS_APPROVED 改为 1；默认值 0 会阻止外部 AI 调用
docker compose up -d --build
docker compose ps
```
启动后访问 `http://<公网IP>:8000/health`，看到 `200 OK` 即上线成功。

## 5. 配置每日自动备份（凌晨 3:30）
```bash
chmod +x /opt/changying/app/deploy/cn-cloud/backup_db.sh
(crontab -l 2>/dev/null; echo "30 3 * * * /opt/changying/app/deploy/cn-cloud/backup_db.sh >> /var/log/changying-backup.log 2>&1") | crontab -
```
