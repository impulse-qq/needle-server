# Needle Server

一个给 Java 聊天机器人使用的意图识别服务。Python 服务负责把用户的自然语言解析为固定指令和参数，Java 负责权限校验、友好交互和真正执行，不在本服务中执行任何业务动作。

## 快速启动

本地运行：

```bash
python -m pip install -r requirements.txt
python -m app.main
```

Docker 运行：

```bash
docker build -t needle-server .
docker run --rm -p 9000:9000 needle-server
```

或者：

```bash
docker compose up --build
```

第一次调用需要下载并初始化 Needle 引擎。推理完成后不需要网络；Docker Compose 已配置缓存卷，容器重建时不会重复下载模型。

服务优先使用 Needle 进行语义识别；对于 `config/tools.json` 中声明的明确中文别名，服务还提供安全的配置驱动兜底匹配。这可以覆盖“同步学分 / 同步学费”等固定说法，但不会替代真实业务校验。

## HTTP API

健康检查：

```bash
curl http://127.0.0.1:9000/health
# {"status":"ok"}
```

默认工具目录调用：

```bash
curl -X POST http://127.0.0.1:9000/v1/complete \
  -H 'Content-Type: application/json' \
  -d '{"text":"同步学分到好医生","session_id":"user-123"}'
```

请求体字段：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `text` | 是 | 用户输入，长度为 1–1000 个字符。 |
| `session_id` | 否 | 调用方的会话标识，最长 128 个字符。 |
| `tools` | 否 | 本次请求使用的工具目录，最多 64 个工具。 |

未传 `tools` 时，服务使用并复用 [`config/tools.json`](config/tools.json)。传入
`tools` 时只对当前请求有效：

```bash
curl -X POST http://127.0.0.1:9000/v1/complete \
  -H 'Content-Type: application/json' \
  -d '{
    "text":"停止订单查询",
    "tools":[{
      "name":"stop_order_lookup",
      "description":"停止订单查询",
      "parameters":{"type":"object","properties":{}}
    }]
  }'
```

上例中的 `stop_order_lookup` 不在默认 `tools.json` 中；因为它随请求传入，服务
仍可识别并返回该意图。若本次推理置信度低于默认阈值 `0.75`，仍须让用户确认：

```json
{
  "intent": "stop_order_lookup",
  "arguments": {},
  "confidence": 0.6045,
  "needs_clarification": true,
  "reply": "我不太确定你的意思，可以换一种说法吗？"
}
```

`confidence` 会因模型版本和运行环境而变化；调用方必须以
`needs_clarification` 为准，不能仅因 `intent` 非空就执行操作。

工具至少需要非空 `name` 和 `parameters.properties`。例如空工具目录会被拒绝：

```bash
curl -X POST http://127.0.0.1:9000/v1/complete \
  -H 'Content-Type: application/json' \
  -d '{"text":"查订单","tools":[]}'
# HTTP 422
```

服务在同一进程内会串行执行 Needle 推理，避免不同工具目录切换时影响彼此。

缺少参数时：

```json
{
  "intent": "sync_credits",
  "arguments": {},
  "confidence": 0.86,
  "needs_clarification": true,
  "reply": "你想同步哪个平台的学分？可选平台有：好医生、医博云。",
  "raw": {}
}
```

参数齐全时：

```json
{
  "intent": "sync_credits",
  "arguments": {"doctor": "好医生"},
  "confidence": 0.91,
  "needs_clarification": false,
  "reply": null,
  "raw": {}
}
```

如果 `needs_clarification` 为 `true`，Java 应优先把 `reply` 展示给用户，不执行指令。即使返回了高置信度，也建议 Java 再校验 `intent` 白名单、参数枚举和业务权限。

## 指令配置

指令定义在 [`config/tools.json`](config/tools.json)。每条指令是 Needle 使用的 JSON Schema。添加指令时至少提供：

- 唯一的 `name`
- 面向用户语言的 `description`，包含常见说法和别名
- `parameters.properties`
- 固定选项使用 `enum`
- 数值参数使用 `minimum` / `maximum`

例如 `sync_credits` 的 `doctor` 是可选枚举字段，这是为了让服务能够先识别指令，再由应用层提示用户补充平台。真正执行前仍然必须把它当作业务必填字段处理。

## Java 调用建议

Java 只需要调用 `POST /v1/complete`，不需要引入 Python 代码。收到响应后按以下顺序处理：

1. `needs_clarification=true`：返回 `reply`，等待用户补充。
2. `intent=null`：返回服务提供的能力提示。
3. 校验 `intent` 是否在 Java 白名单中。
4. 校验参数类型、枚举和当前用户权限。
5. 通过现有 Java 业务服务执行。

推荐给 HTTP 客户端设置 5 秒连接/读取超时，并对 5xx 做有限重试；不要无限重试可能造成重复交互。

Java 11+ 的最小调用示例：

```java
var client = java.net.http.HttpClient.newBuilder()
    .connectTimeout(java.time.Duration.ofSeconds(5))
    .build();

var body = """
    {"text":"查订单","tools":[{
      "name":"lookup_order",
      "description":"查询订单状态",
      "parameters":{"type":"object","properties":{
        "order_id":{"type":"string"}
      },"required":["order_id"]}
    }]}""";

var request = java.net.http.HttpRequest.newBuilder()
    .uri(java.net.URI.create("http://127.0.0.1:9000/v1/complete"))
    .timeout(java.time.Duration.ofSeconds(5))
    .header("Content-Type", "application/json")
    .POST(java.net.http.HttpRequest.BodyPublishers.ofString(body))
    .build();

var response = client.send(
    request, java.net.http.HttpResponse.BodyHandlers.ofString());
if (response.statusCode() != 200) {
    throw new IllegalStateException("Needle request failed: " + response.body());
}
// 使用 Jackson、Gson 等解析 response.body()，再按 needs_clarification / intent 处理。
```

## 配置

可以通过环境变量覆盖默认配置：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | 监听地址 |
| `PORT` | `9000` | 监听端口 |
| `LOG_LEVEL` | `info` | Uvicorn 日志级别 |
| `NEEDLE_TELEMETRY` | `0` | 是否关闭 Needle 匿名遥测 |
| `TOOLS_PATH` | `config/tools.json` | 工具配置文件路径 |

## 测试

```bash
python -m pip install -e '.[test]'
python -m pytest -q
```

测试会 mock 模型调用，不需要下载模型。
