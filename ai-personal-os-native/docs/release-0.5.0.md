# Personal OS 0.5.0

个人知识助手，提供 Windows x64 和 Android 客户端。

## 本次功能

- 资料库、关键词和向量混合检索、带原文引用的 AI 问答。
- 支持 TXT、Markdown、文字型 PDF 和手写笔记；扫描 PDF 暂不支持 OCR。
- 合并目标与 AI 规划，规划草案审核后可加入任务清单。
- 任务、日程、临期提醒，以及数据备份和恢复。
- 暖白、明黄和玻璃三种主题，统一二级界面动画及导航选中图标。
- 集中管理向量、问答和规划模型及 API Key，支持 qwen3.8-flash 问答和规划。规划未单独配置时沿用问答配置。
- 修复关键词检索把 C++ 识别成 C，进而误匹配 SVG 路径指令的问题。

## 下载与升级

- Windows：下载 PersonalOS-Windows-0.5.0.zip，完整解压后运行顶层 PersonalOS.exe。需安装 Microsoft Edge WebView2 Runtime。升级前关闭应用，再覆盖原程序目录。
- Android：下载 PersonalOS-0.5.0-debug.apk，直接覆盖安装。调试签名版本，最低 Android 8.0；不要先卸载旧版。内部版本号 13。
- 源码：PersonalOS-Native-Source-0.5.0.zip。
- SHA256SUMS-0.5.0.txt 可用于核对附件完整性。

## 当前边界与验证

- 各端数据独立保存，暂不支持自动跨端同步和应用内 OTA 更新。
- AI 使用用户自行配置的百炼 API Key；实际调用取决于模型权限、额度及网络。
- Windows 系统提醒需要应用保持运行，Android 提醒可能受系统省电策略影响。
- 前端 76 项测试、后端 92 项测试通过。两端构建、包内前端资源一致性及 Android 签名验证通过。
- 尚未完成本次版本的 Android 设备验收或真实模型联网验收。
