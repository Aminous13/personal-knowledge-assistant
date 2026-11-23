# Personal Knowledge Assistant

个人知识助手：资料检索、RAG 问答、目标规划、任务管理和提醒，共用玻璃风格前端，支持网页、Windows 和 Android。

## 项目结构

- `ai-personal-os-demo/`：Vue 3 + TypeScript 网页前端。
- `backend/`：FastAPI 后端、百炼模型通道和规划能力。
- `android-backend/`：Android 内嵌 Python 后端。
- `ai-personal-os-native/`：Windows 和 Android 客户端、构建与打包脚本。

## 网页开发

```sh
cd ai-personal-os-demo
npm ci
npm run dev
```

检查与构建：`npm test`、`npm run build`。

后端安装和启动见 [backend/README.md](backend/README.md)。原生构建见 [客户端说明](ai-personal-os-native/docs/knowledge-apps.md) 与 [Android 后端说明](android-backend/README.md)。SDK、JDK、Python 和 WebView2 依赖需按对应说明配置，构建缓存及安装包不随源码提交。

## 当前功能

- TXT、Markdown 和笔记资料管理，本地关键词检索。
- 向量检索与基于引用的问答，向量和问答模型独立配置 Key。
- 目标与任务、AI 规划草案审核、日程容量和临期气泡。
- Windows 托盘提醒及 Android 系统提醒。
- 数据备份导出、校验恢复和外观设置。

知识图谱和双向链接暂未加入。各端独立保存数据，暂不提供自动跨端同步。API Key 在客户端系统凭据通道保存，不应提交到仓库。

## 验证状态

当前前端 47 项测试通过且可构建；后端最近完整回归 88 项通过，Android 桥接 3 项通过。Windows 启动检查和 Android 构建、签名检查已通过；真实百炼调用与手机系统通知送达仍需实机验收。源码包含安装包发布后的页面切换动画修复。

## 第三方内容

第三方许可及素材说明保留在各子项目的 LICENSE、NOTICE 和 THIRD_PARTY_NOTICES 文件中。请在分发前阅读对应许可。
