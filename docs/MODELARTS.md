# ModelArts 部署（可选加分项）

> 目标：把检测引擎作为独立推理服务部署到华为云 ModelArts；后端 `DETECTOR_MODE=remote` 时可调用，
> 超时/失败自动降级回本地 `local`，且**降级结果不得进入高置信可疑**。默认仍为 `local`，主链路行为不变、可回退。

## 1. 服务说明（`inference/`）
- 独立 FastAPI 服务，复用后端 `stats_detector` / `fusion` / `routing`（以及可选 LLM）纯逻辑。
- 接口：
  - `GET /healthz` → `{"status":"ok","service":"wenjing-inference","version":"0.1.0"}`
  - `POST /predict` `{ "text": "..." }` → `{final_score, risk_level, route_tier, confidence, abstain, features, paragraphs, degraded, stat_score, llm_score, mock, latency_ms}`
- 无 LLM 配置时自动 Mock 降级（`degraded=true`），路由弃权，不会包装成高置信。

## 2. 本地构建与运行
```bash
# 在仓库根目录构建（构建上下文为仓库根，复用 backend 依赖与 app 代码）
docker build -f inference/Dockerfile -t wenjing-inference:0.1.0 .

docker run --rm -p 8080:8080 wenjing-inference:0.1.0

# 健康检查
curl -s http://127.0.0.1:8080/healthz

# 预测
curl -s -X POST http://127.0.0.1:8080/predict \
  -H 'Content-Type: application/json' \
  -d '{"text":"首先，人工智能技术正在推动教育变革。其次，智能工具正在提升教学效率。此外，数字资源正在拓展学习边界。综上所述，技术正在重塑学习方式。"}'
```
> 镜像为非 root 用户、监听 8080、HEALTHCHECK 调 `/healthz`。若本机 Docker 不可用，可先用
> `PYTHONPATH=backend uvicorn main:app --app-dir inference --port 8080` 做等价验证。

## 3. 上传镜像到华为云 SWR
```bash
docker tag wenjing-inference:0.1.0 swr.cn-<region>.myhuaweicloud.com/<namespace>/wenjing-inference:0.1.0
docker login swr.cn-<region>.myhuaweicloud.com
docker push swr.cn-<region>.myhuaweicloud.com/<namespace>/wenjing-inference:0.1.0
```
记录镜像 **tag 与 digest**（用于版本追溯）。

## 4. 创建 ModelArts 在线服务（自定义镜像）
1. ModelArts 控制台 → 模型管理 → 自定义镜像：选择上一步 SWR 镜像。
2. 部署 → 在线服务 → 新建：
   - 镜像：上述自定义镜像
   - 端口：**8080**
   - 健康检查：路径 `/healthz`，就绪等待 / 启动超时适当放宽（冷启动）
   - 实例数：1（演示）；规格按 QPS 评估
   - 内网访问：开启（后端在 VPC 内调用）
3. 部署完成后获取**内网访问地址**（形如 `http://<service>.internal:8080`）。

## 5. 后端切换到 remote（可回退）
在 `deploy/.env` / `backend/.env` 设置：
```env
DETECTOR_MODE=remote
MODELARTS_ENDPOINT=http://<modelarts-service>.internal:8080
MODELARTS_TIMEOUT=10
```
重启后端。验证：
```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/submissions ...   # 正常提交
# 或直接看检测结果 engine_versions 是否含 remote=modelarts-inference@1
```
回退：将 `DETECTOR_MODE=local` 即可，无需改代码。

## 6. 降级策略（安全）
- remote 调用超时/失败 → 自动降级回 **local** 检测。
- 降级时检测结果强制 `degraded=true`、`route_tier=INSUFFICIENT_EVIDENCE`、`abstain=true`；
  **绝不进入 `HIGH_CONFIDENCE_SUSPICIOUS`**。
- remote 返回 `degraded=true` 时，后端同样兜底为弃权。
- 不改动本地检测逻辑；默认 `local` 与之前完全一致。

## 7. 成本与冷启动
- 在线服务按实例规格/时长计费；建议先小规格 1 实例压测，再按 P95 扩容。
- 冷启动：自定义镜像首次拉取 + 进程启动较慢，健康检查 `start_period` 建议 ≥30s；演示前预热一次。
- 推理服务无状态、可水平扩展；后端已设 `MODELARTS_TIMEOUT` 防止长时间阻塞。
- 若并发高，建议在 ModelArts 侧增加实例并配合后端限流，避免成本失控。

## 8. 模型/版本记录
- 检测结果与证据包记录 `engine_versions`（含 `remote` 版本标识）、`threshold_snapshot`、`llm_model`、`mock/degraded`。
- 每次发布记录：镜像 tag、digest、服务名、实例规格、部署时间、变更说明。
- 复现结论时以证据包中的版本与阈值快照为准。

## 9. 验收
- `curl /predict` 返回包含 `final_score/risk_level/route_tier/confidence/abstain/features/paragraphs/degraded` 的 JSON。
- 后端 remote 模式下，断网/超时应降级为 `INSUFFICIENT_EVIDENCE`，不得出现高置信可疑。