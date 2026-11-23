# Personal OS 原生合并版

1. 统一两端使用现有 FastAPI 业务和 SQLite。Android 复用 Chaquopy 桥，Windows 将 Python 与应用一起打包，并通过子进程管道调用同一 ASGI 桥。
2. 原生五页接入目标、任务、容量和百炼规划的正式接口。显示偏好沿用本地文件。新的业务库空白启动，已有后端库沿用原位置，旧演示文件保留。
3. 验证 Windows 子进程的创建、完成和重启持久化，运行后端及共享测试。分别构建 Windows 便携 ZIP 和 Android APK，检查包内运行时和可用的端到端路径。
