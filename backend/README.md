# AI Personal OS V0.1 后端

本地单用户 FastAPI 服务，使用 Python 3.12+、SQLAlchemy 同步 Session、Alembic 和 SQLite。应用内的目标、任务和容量功能可离线使用。连接百炼后可生成规划草案，正式任务只有在用户审核并成功应用草案后才会变化。

## 安装与启动

在本目录打开 PowerShell。如 Python 由 `uv` 管理，可先用 `uv python find 3.12` 找到解释器，使用它执行 `-m venv`。

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -e ".[test]"
& .\.venv\Scripts\python.exe -m app.cli migrate
& .\.venv\Scripts\python.exe -m app.cli serve
```

默认数据文件为 `%LOCALAPPDATA%\AI Personal OS\personal-os.db`。使用环境变量 `PERSONAL_OS_DB` 或在子命令之前传 `--db` 可选择独立数据库。服务只监听 `127.0.0.1:8765`，可在 `serve` 后传 `--port`。单个数据库只允许一个应用实例，应用启动时检查数据库并恢复后台队列。

交互式启动在本机终端给出两分钟内有效的一次性启动码。在另一个 PowerShell 终端兑换会话，再建立目标。使用非默认端口时，两处 Origin 都须使用实际监听地址。

```powershell
$origin = 'http://127.0.0.1:8765'
$api = "$origin/api/v1"
$startup = Read-Host '一次性启动码' -MaskInput
$session = Invoke-RestMethod -Method Post -Uri "$api/local-session" `
  -Headers @{ Origin = $origin } -ContentType 'application/json' `
  -Body (@{ startup_code = [string]$startup } | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($session.token)"; Origin = $origin }
Invoke-RestMethod -Uri "$origin/health" -Headers $headers
$goal = Invoke-RestMethod -Method Post -Uri "$api/goals" -Headers $headers `
  -ContentType 'application/json' -Body (@{ title = '学习计划' } | ConvertTo-Json)
Invoke-RestMethod -Uri "$api/goals/$($goal.id)/progress" -Headers $headers
```

交互会话八小时有效，进程重启后重新兑换。非交互启动可在进程环境中设置至少 32 个随机 ASCII 字符的 `PERSONAL_OS_SESSION_TOKEN`，并直接作为 Bearer 使用。写入必须同时带受信 Origin。已有本地开发代理可用 `--dev-origin http://127.0.0.1:5173` 配置，代理须将 Host 设置为后端监听地址并保留原始 Origin。

## API

携带 Bearer 读取 `GET /openapi.json` 可获得完整接口定义。业务端点使用 `/api/v1`，日期使用 `YYYY-MM-DD`，时间戳使用 UTC。带正文的更新传 `expected_revision`，删除在查询参数传递版本。错误响应为 `application/problem+json`，包含事件追踪用的 `request_id`。

| 路径 | 能力 |
| --- | --- |
| `/goals`、`/goals/{id}/tasks`、`/tasks/{id}` | 目标和两级任务的管理及状态命令 |
| `/goals/{id}/progress`、`/tasks/{id}/progress` | 工作量加权进度、数量完成率及估算来源 |
| `/availability/rules`、`/availability/exceptions` | 每周容量规则、日期例外 |
| `/availability/capacity?start_date=…&end_date=…` | 全局分配按查询日期筛选、未排期任务与缺口 |
| `/settings`、`/reminders` | 时区、默认估计、提醒开关和当日提醒确认 |
| `/model-connection` | 配置供应商及模型、测试连接、移除 Windows 凭据 |
| `/planning/proposals` | 入队、查询、取消、重试、丢弃和原子应用 |

完成目标或任务时，把 `confirmed: true` 与当前版本一并提交。手动变更新增或扩大容量缺口时，首次请求返回 `409 CAPACITY_EXCEEDED` 与缺口清单。确认后用同一动作及服务返回的 `confirmation_token` 重送。令牌有效期五分钟，绑定会话、动作、版本及缺口。新任务日期可只填开始或只填截止。父任务及取消任务不计入进度和分配。默认估算为 60 分钟。

## 百炼与规划

开发期在启动进程的环境中设置 `DASHSCOPE_API_KEY`。正式 Windows 环境在服务停止后，通过本机交互终端写入凭据管理器。密钥输入不回显。

```powershell
& .\.venv\Scripts\python.exe -m app.cli set-credential --model qwen3.7-plus
```

默认模型为 `qwen3.7-plus`，可在模型连接接口切换到 `qwen3.7-max` 或 `qwen3.7-flash`。`PERSONAL_OS_BAILIAN_ENDPOINT` 可设为账号对应地域的完整 HTTPS Chat Completions 地址，路径为 `/compatible-mode/v1/chat/completions`。应用侧校验严格结构化输出和业务规则。接口仅返回所选模型及凭据配置状态，费用无法估算时返回空值。 [百炼 Chat Completions](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions) · [结构化输出](https://help.aliyun.com/zh/model-studio/qwen-structured-output)

1. `POST /planning/proposals`，正文传 `goal_id`、`mode`（`decompose`、`schedule` 或 `replan`）和可选 `planning_note`，请求头传 `Idempotency-Key`。
2. 轮询 `GET /planning/proposals/{id}`，等待 `generation_status=succeeded`、`review_status=draft`。只有排队中的操作可以取消。失败或中断可用新幂等键调用 `/retry`。
3. `POST /planning/proposals/{id}/apply`，传新应用幂等键、草案 `expected_revision` 和 `decisions`。条目用 `item_id` 和 `decision` 标识。若为 `modified_accept`，同时传完整 `changes`。省略的条目视为拒绝。需要把已有进度的叶子转为父任务时，用 `parent_confirmations` 提交父任务 ID 到版本的映射。应用时重新校验依赖、版本和当前容量，失败时可用原键重试。

## 备份与恢复

停止服务后在同一本机入口运行维护命令。默认备份目录为数据库旁的 `backups`，可用 `--directory` 指定。备份生成独立 SQLite 文件和对应的 SHA-256 校验文件，保留最近七份有效的受管理备份。

```powershell
& .\.venv\Scripts\python.exe -m app.cli backup
& .\.venv\Scripts\python.exe -m app.cli restore $snapshot --sha256 $digest
```

`$snapshot` 为选中目录内的备份路径，`$digest` 为该备份的 SHA-256 值。恢复会要求键入绑定目标路径和校验值的确认文字。恢复前保留原库，恢复后重新校验，快照中的待执行及运行中规划会被标记为中断。备份只含 SQLite，Windows 凭据留在当前系统账户中。

## 测试

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
```

测试包含真实 SQLite、FastAPI 请求、并发版本冲突、容量与提醒、模型 HTTP 模拟传输、草案事务以及备份恢复。使用了回环套接字的运行环境需要允许本机回环。在线百炼及 Windows 原生凭据的验收通过真实账户环境完成，当前状态见 [重建与验收记录](REBUILD.md)。
