# 文镜（WenJing）安全说明（SECURITY）

> 合规底线：本平台**不自动裁决学术不端**、**不输出单一确定 AI 率作为事实**、
> **不替代师生沟通**、**不把检测结果直接用于惩罚**。检测分数仅为复核参考线索。

## 1. 威胁模型（STRIDE 简表）

| 威胁 | 场景 | 缓解措施 |
|---|---|---|
| Spoofing 仿冒 | 冒用他人账号/令牌 | JWT 鉴权、refresh 旋转与吊销、登录失败锁定、限流 |
| Tampering 篡改 | 修改证据/审计/密文 | AES-256-GCM（AAD=表:字段:记录ID）、审计哈希链、证据快照不可变 |
| Repudiation 抵赖 | 否认操作 | audit_logs 哈希链 + 结构化访问日志（request_id） |
| Information Disclosure 泄露 | 越权读取正文/证据/过程 | 对象级权限、字段加密、导出权限校验、日志不含正文/密钥 |
| Denial of Service 拒绝服务 | 刷接口/大文件/zip 炸弹 | /auth 10/min、提交类 20/min、10MB 上限、docx 解压上限 |
| Elevation of Privilege 提权 | 学生读教师/他人物 | RBAC + 对象级校验 + 列表接口按角色过滤 |

## 2. 密钥管理
- 字段加密：AES-256-GCM，密钥 `APP_MASTER_KEY`（Base64 32 字节），仅经环境变量/.env 注入，禁止硬编码与提交。
- 当前密钥版本：`APP_KEY_VERSION`（默认 1），写入密文首字节。
- 历史版本：`APP_MASTER_KEY_LEGACY` 或 `register_key_version()`，用于轮换期解密旧密文。
- JWT：`JWT_SECRET` 环境变量；生产必须强随机。
- 生成命令：`python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"`

## 3. 密钥轮换步骤
1. 备份数据库。
2. 生成新密钥（32 字节 Base64）。
3. 执行轮换脚本（会按 AAD 重新加密并写入新版本号，只打印条数、不打印明文）：
   ```
   cd backend
   ROTATE_OLD_KEY=<旧> ROTATE_NEW_KEY=<新> ROTATE_OLD_VERSION=1 ROTATE_NEW_VERSION=2 \
   python scripts/rotate_key.py
   ```
4. 更新环境变量：`APP_MASTER_KEY=<新>`、`APP_KEY_VERSION=2`。
5. 重启应用，验证证据/答案/申诉可正常解密。
6. 确认无旧版本密文后移除 `APP_MASTER_KEY_LEGACY`（可保留用于回滚窗口）。
7. 轮换操作必须记录到审计与变更单。

## 4. 数据保留与删除
- 正文、答案、参考答案、证据引文、过程留痕、AI 日志、申诉理由/快照均加密存储。
- 建议保留策略：作业结课后保留一个学期用于复核与申诉；到期后按课程/学期批量删除密文与关联审计（审计可保留哈希与元数据）。
- 删除请求需经教师/管理员审批并写审计；删除为物理删除密文列，不保留明文副本。
- 日志仅保留请求元数据（路径、状态、request_id、耗时），不保留正文/答案/提示/回复/密码/密钥。

## 5. 事件响应
1. 发现疑似泄露/越权：立即冻结相关账号（`is_active=false`，写审计）。
2. 轮换 `JWT_SECRET` 使现存令牌失效；必要时轮换 `APP_MASTER_KEY`（见上）。
3. 导出并校验审计哈希链（`GET /api/v1/admin/audit/verify`），定位断链与异常操作。
4. 保留证据快照（不可变）用于调查；对外沟通以"复核线索"表述，不作学术不端定性。
5. 修复后复盘：补充测试用例、收紧阈值/限流、更新本文档。

## 6. 其它控制
- CORS 白名单来自环境变量 `CORS_ORIGINS`。
- 认证使用 Authorization 头；放置的标记 Cookie 明确 `SameSite=Lax`、`HttpOnly`。
- 生产（`ENV=prod`）关闭 `/docs`、`/redoc`、`/openapi.json`。
- 上传：扩展名白名单 + magic number + 10MB + docx 解压总量/条目上限。
- 前端可疑句高亮仅文本插值，禁用 `innerHTML`。