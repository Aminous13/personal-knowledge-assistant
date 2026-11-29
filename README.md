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

- TXT、Markdown、文字型 PDF 和笔记资料管理，本地关键词检索。
- 向量检索与基于引用的问答，向量、问答和规划模型集中管理、独立配置 Key，支持 qwen3.8-flash 问答和规划。
- 目标与规划整合、AI 草案审核、日程和临期气泡。
- Windows 托盘提醒及 Android 系统提醒。
- 数据备份导出、校验恢复，以及暖白、明黄、玻璃三种主题。

知识图谱和双向链接暂未加入。各端独立保存数据，暂不提供自动跨端同步。API Key 在客户端系统凭据通道保存，不应提交到仓库。

## 验证状态

0.5.0 前端 76 项测试通过且可构建，后端完整回归 92 项通过。Windows 打包、Android 构建和签名、两端前端资源一致性检查通过。真实百炼调用、Android 设备运行和系统通知送达仍需实机验收。当前没有应用内自动更新功能。

## 第三方内容

第三方许可及素材说明保留在各子项目的 LICENSE、NOTICE 和 THIRD_PARTY_NOTICES 文件中。请在分发前阅读对应许可。
