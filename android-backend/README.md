# AI Personal OS V0.1 Android 嵌入式后端

`backend-android` 是 Gradle 库模块。它用 Chaquopy 在 Android 应用进程内运行 Python 3.13，复用 V0.1 FastAPI 的目标、任务、容量、提醒、Qwen 规划、草案审核和 SQLite 迁移。离线可管理目标和任务。百炼连接和模型调用需要联网。

## 构建和接入

解压后让 `android-backend/` 和 `backend/` 保持相邻。从 `android-backend/` 构建需要 JDK 17、Gradle 8.13、Android SDK Platform 36、Build Tools 35.0.0 和构建机的 Python 3.13。模块声明支持 Android API 24+、`arm64-v8a` 和 `x86_64`。 [Chaquopy 安装文档](https://chaquo.com/chaquopy/doc/current/android.html) · [Android Gradle Plugin 8.13](https://developer.android.com/build/releases/agp-8-13-0-release-notes)

```powershell
gradle :backend-android:assembleDebug
# 如果 Gradle 无法自动找到 Python 3.13
gradle :backend-android:assembleDebug "-PpersonalOsBuildPython=C:/Python313/python.exe"
```

在宿主 App 的 `settings.gradle.kts` 加入模块，按实际目录调整路径。

```kotlin
include(":backend-android")
project(":backend-android").projectDir = file("../android-backend/backend-android")
```

在宿主 app 模块加入 `implementation(project(":backend-android"))`。宿主使用 `minSdk >= 24`、`compileSdk >= 36` 和一致的 ABI。AGP 统一为 8.13.2，仓库配置包含 `google()`、`mavenCentral()` 和插件仓库。Chaquopy 只在本库模块应用一次。Python 构建依赖来自 PyPI、Chaquopy 和 Flet 的 Android wheel 仓库。 [Pydantic Core wheels](https://pypi.flet.dev/pydantic-core/) · [rpds-py wheels](https://pypi.flet.dev/rpds-py/)

## Android 调用

在应用进程获取 `com.aipersonalos.backend.PersonalOsBackend.get(context)`。以下操作都从后台线程调用。可显式调用 `start()` 预热，首次请求也会启动服务。正文传 JSON 字符串，空正文传 `null`。响应包含状态码、请求 ID、媒体类型和原始正文。

```kotlin
val backend = PersonalOsBackend.get(applicationContext)
val result = JSONObject(
    backend.request("POST", "/api/v1/goals", """{"title":"学习计划"}""", null)
)
val status = result.getInt("status")
val body = result.getString("body")
```

- `request(method, path, jsonBody, idempotencyKey)` 使用 V0.1 的 API 路径、JSON 格式、revision 和幂等语义。可请求 `/openapi.json` 查看契约。业务请求使用进程内 ASGI transport，无监听端口。
- `setCredential(key, model)` 供可信的 Android 原生设置界面调用，`model` 可空。API Key 由 Android Keystore 管理的 AES-GCM 密钥加密，密文与 SQLite 分开存放。数据库备份仅包含凭据引用。 [Android Keystore](https://developer.android.com/privacy-and-security/keystore)
- `backupTo(outputStream)` 导出已校验 SQLite 快照并返回 SHA-256。`restoreFrom(inputStream, sha256, confirmed)` 校验摘要、保留原库并恢复。宿主可用系统文件选择器提供流，并负责关闭流和取得用户确认。维护结束后，下次业务调用会自动启动。
- `stop()` 关闭后端。规划队列随 App 进程运行。系统回收进程后，重新打开应用会恢复待执行请求，之前的运行中请求标记为中断，可手动重试。 [Android 进程生命周期](https://developer.android.com/guide/components/activities/process-lifecycle)

## 验收

从 `backend/` 使用装有测试依赖的 Python 执行 `python -m pytest -q tests ../android-backend/tests`。本次桌面回归 73 项通过，其中 3 项为 Android Python 桥接集成测试，覆盖进程内 API、SQLite 初始化、模型规划与审核、凭据接口以及备份恢复。使用测试凭据库和合成模型响应。

连接 Android 设备或模拟器后，从 `android-backend/` 运行 `gradle :backend-android:connectedDebugAndroidTest`。设备用例覆盖内嵌 Python 启动、创建目标及 Keystore 读写删除。当前环境缺少可用的 JDK、Gradle 和 Android SDK，AAR 构建、两种 ABI 的原生库加载以及设备测试仍待验证。
