# 长缨辅学国内云迁移与 5 分钟回滚 SOP（Render 新加坡 → 阿里云 / 腾讯云）

> **适用阶段**：第二阶段（取得国内公司主体、域名与 ICP 备案筹备就绪后执行）
> **目标架构**：国内区 ECS Docker（Uvicorn/Gunicorn）+ RDS PostgreSQL 16 + OSS/COS 静态与课件包存储 + CDN + HTTPS 证书

---

## 一、割接前准备（T-7 天至 T-1 天）

1. **基础设施就绪**：
   - 开通阿里云华东/华南区（或腾讯云上海/广州区）ECS（2C4G 起步）+ RDS PostgreSQL 16 + OSS Bucket（私有读写/CDN 加速）。
   - 配置国内区环境变量：
     - `DATABASE_URL`：指向国内 RDS PostgreSQL 内网连接串
     - `PLATFORM_AI_ENABLED=1`、`PLATFORM_AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1`、`PLATFORM_AI_MODEL=qwen-plus`、`PLATFORM_AI_API_KEY`（国内已备案大模型）
     - `ICP_FILING_NO`、`PSB_FILING_NO`、`EDU_APP_FILING_NO`（自动点亮全站页脚备案号）
     - `MINOR_CURFEW_ENABLED=1`、`PUBLIC_COMPLIANCE_COPY_MODE=1`
     - `OSS_ENDPOINT`、`OSS_BUCKET`、`OSS_CDN_BASE_URL`
2. **DNS 预降 TTL**：将生产域名 DNS 解析 TTL 提前 24 小时降至 `60s`，确保割接与回滚可在 1–5 分钟内生效。
3. **预演数据同步**：使用 `pg_dump --format=custom --no-owner --no-acl` 从 Render 新加坡 PG 导出一次全量快照，导入国内 RDS 验证表结构、扩展与行数一致。

---

## 二、凌晨低峰正式割接窗口（建议 02:00–03:00 CST）

1. **进入只读维护窗口（约 5–10 分钟）**：
   - 在 Render 节点开启只读公告或短暂停写，确保无新写入遗漏。
2. **终量备份与恢复**：
   ```bash
   # 1. 从 Render 导出最终全量快照
   pg_dump "$RENDER_DATABASE_URL" --format=custom --no-owner --no-acl -f changying_final.dump

   # 2. 导入国内云 RDS PostgreSQL
   pg_restore --dbname="$CHINA_RDS_DATABASE_URL" --clean --if-exists --no-owner --no-acl changying_final.dump
   ```
3. **核心表行数与关键能力核验**：
   - 核验 `schools`、`users`、`battle_matches`、`redeem_codes`、`school_ai_credit_wallets`、`guardian_ai_consents` 行数与源库完全一致。
   - 启动国内 ECS 容器，访问内网 `/healthz`、`/welcome`、`/public/compliance-meta`、`/public/storefront/catalog`、`/v1/knowledge-battle` 均返回 `200 OK`。
4. **切流上线**：
   - 将域名 DNS A/CNAME 记录切换至国内云 SLB/CDN；
   - 观察 15 分钟日志与 P99 延迟（目标首屏 LCP ≤ 1.5s，5xx = 0）。

---

## 三、5 分钟紧急回滚预案

若割接后 30 分钟内出现严重数据库异常、登录失败或大面积 5xx：
1. **立即切回 DNS**（TTL=60s）：将域名解析指回 Render 新加坡节点（原库在割接期间保持冻结未删，可直接恢复服务）。
2. **增量差异补偿**：如有少量割接后新写入的卡密核销或注册数据，从国内 RDS 导出对应时间戳后的记录，按主键幂等补录。
3. **保留 Render 节点热备 14 天**：确认国内云稳定运行满 14 天且完成合规数据彻底销毁后再下线 Render 实例。
