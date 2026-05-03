# 真实宠物医院部署方案

本地 Docker Compose 只用于开发和演示。真实投入宠物医院使用时，推荐云上托管部署。

## 单店生产部署

```text
用户 / 前台 / 医生
  -> HTTPS
CDN / WAF / 负载均衡
  -> Vue 静态前端：对象存储 + CDN
  -> /api
FastAPI 后端：云服务器 / 容器服务
  -> 托管 MySQL / RDS

FastAPI 后端
  -> Dify 服务 / Dify Cloud / 独立 Dify
  -> RagFlow / 向量库 / 大模型服务
```

推荐配置：

- 前端：对象存储 + CDN。
- 后端：云服务器或轻量容器服务，FastAPI 无状态部署。
- 数据库：云数据库 MySQL / RDS，开启自动备份、监控和白名单。
- 文件：宠物图片、附件放对象存储。
- 网关：HTTPS、WAF、反向代理、访问日志。
- Agent：Dify/RagFlow 独立部署或托管，通过 API 接入主系统。

## Dify 生产配置

后端通过环境变量选择分诊 provider：

```env
AGENT_PROVIDER=dify
DIFY_API_BASE_URL=https://api.dify.ai/v1
DIFY_API_KEY=替换为 workflow API key
```

配置要求：

- `DIFY_API_BASE_URL` 不要包含尾部 `/workflows/run`，后端会自动拼接。
- `DIFY_API_KEY` 只放在服务端环境变量或密钥管理服务里，不写入代码、前端或仓库。
- Dify workflow 使用 blocking 模式返回，输出字段按 `docs/dify-tools.md` 的 provider 契约配置。
- Dify 请求失败、配置缺失或输出结构异常时，后端会回退到内置规则分诊，并在响应里返回 `source=dify_fallback`。
- 生产监控里要关注 `source=dify_fallback` 的比例；持续升高通常表示 Dify 服务、API key、workflow 输出或网络配置有问题。

## 连锁门店部署

当服务多个医院或多个门店时再升级：

- 容器服务或 Kubernetes。
- RDS 高可用版。
- Redis 缓存。
- 消息队列和异步任务。
- 多租户数据隔离。
- 统一日志、监控、告警和审计。

## 不优先本地机房

除非医院明确要求数据完全内网，并且具备机房、备份、网络和运维能力，否则不建议部署在医院本地服务器。

主要原因：

- 宠物医院通常没有专业运维。
- 停电、断网、硬盘损坏会直接影响接待。
- 数据备份和灾难恢复难以保证。
- 小程序、公众号、短信、远程预约更适合云上部署。

## 生产前必须补齐

- 服务端 RBAC：主人、前台、医生、管理员严格分权。
- 审计日志：记录查看、修改、导出等关键操作。
- 数据备份：RDS 自动备份至少保留 7-30 天。
- 数据恢复：定期做恢复演练。
- HTTPS：全站强制 HTTPS。
- 密钥管理：不把 Token、模型 Key、数据库密码写进代码。
- 隐私保护：手机号、地址、聊天记录限制访问。
- 健康检查：`/api/health`。
- 监控告警：API 错误率、响应时间、数据库连接、CPU、内存、磁盘。
- Agent 安全：不确诊、不提供药物剂量，高风险症状提示就医。
- 合规文案：隐私政策、用户授权、免责声明、删除和导出机制。

## 发布流程建议

1. PR 合并到 `dev`，跑本地或 CI 验证。
2. 阶段稳定后从 `dev` 合并到 `main`。
3. GitHub Actions 构建前端静态文件和后端镜像。
4. 前端上传对象存储并刷新 CDN。
5. 后端部署到云服务器或容器服务。
6. 执行数据库迁移。
7. 检查健康接口和核心业务接口。
