# 开源参考与第三方声明

本 Demo 的 Vue 业务组件、CSS、中文模拟内容和 49 条问候语为本任务原创实现。没有拼接或复制以下参考项目的业务源码，没有使用 Linear / Notion 的商业素材、图标或语录。

## 设计参考（不作为代码依赖）

| 来源 | 参考范围 | 核查的许可证 / 使用边界 |
|---|---|---|
| [Naive UI Admin](https://github.com/jekip/naive-ui-admin) | 侧栏、布局、表单与主题组织 | [MIT](https://github.com/jekip/naive-ui-admin/blob/main/LICENSE)，未复制源码，不包含登录与权限系统 |
| [Linear](https://linear.app/) | 任务密度、详情抽屉与信息层级 | 商业产品，仅视觉交互参考 |
| [Plane](https://github.com/makeplane/plane) | 筛选、分组、进度与详情 | [AGPL-3.0](https://github.com/makeplane/plane/blob/preview/LICENSE.txt)，未复制、导入或修改其代码 |
| [Super Productivity](https://github.com/super-productivity/super-productivity) | 今日执行、完成反馈 | [MIT](https://github.com/super-productivity/super-productivity/blob/master/LICENSE)，未复制源码 |
| [AppFlowy](https://github.com/AppFlowy-IO/AppFlowy) / [Notion](https://www.notion.com/) | 目标内容组织、留白与卡片 | [AppFlowy AGPL-3.0](https://github.com/AppFlowy-IO/AppFlowy/blob/main/LICENSE)；Notion 为商业产品，均仅参考设计 |
| [Frappe Gantt](https://github.com/frappe/gantt) | 日期时间线 | [MIT](https://github.com/frappe/gantt/blob/master/license.txt)，未安装；时间线原创实现 |
| [Lucide](https://github.com/lucide-icons/lucide) | 全局图标 | 通过 lucide-vue-next 正式依赖引入，保留其许可证 |

参考仓库核查日期：2026-11-18；上游后续可能调整。依赖的具体许可证以本次安装包及锁文件对应版本为准。

## 实际引入的依赖

- Vue、Vue Router：MIT。
- Naive UI：MIT。
- Lucide Vue Next：ISC；部分来源于 Feather 的图标包含 MIT 声明，完整原文随包保留。
- Inter：SIL Open Font License 1.1，字体本地打包，中文使用系统字体。
- Vite、@vitejs/plugin-vue、Vitest、vue-tsc：MIT。
- TypeScript：Apache-2.0。

精确版本见 [直接依赖列表](docs/direct-dependencies.md) 和 package-lock.json。直接与传递依赖的安装清单见 [dependency-licenses.json](docs/dependency-licenses.json)。依赖包提供的 LICENSE / NOTICE / OFL 原文副本位于 [docs/licenses](docs/licenses/)。这些原文声明保留原著作权人、授权条件及免责声明；不会被本 Demo 的原创部分取代。

未集成 Pinia、TanStack Query、甘特图库、分析追踪或真实 AI SDK。开发服务器的 Vite HMR WebSocket 仅用于本地开发，不是业务后端。

## 补充设计参考

[VoltAgent awesome-design-md 的 Linear 分析](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/linear.app/DESIGN.md)，仓库声明为 [MIT](https://github.com/VoltAgent/awesome-design-md/blob/main/LICENSE)。参考其设计原则，由本项目原创实现浅色工作台组件；未引入其源码、字体或图片。项目实施约束见根目录 DESIGN.md。

## 液态玻璃依赖

实际安装 glassy-liquid 0.1.0，MIT，Copyright (c) 2026 thirtynine。来源：https://github.com/9und30/glassy-liquid 。使用其原版发布包公开 API，不复制或重写其滤镜引擎。许可证已保存在 docs/licenses/glassy-liquid--LICENSE；依赖清单及锁文件已更新。此前“CSS 为原创”的说明仅针对业务布局，不包括此新增库提供的材质及引擎样式。

## SoftGlass 源码适配声明

本轮改用 HaoZai000/softglass 的静态壁纸着色器 WebGL 移植，固定提交 ec6a3436b63efae8e1e10b85b4b08d4aba79b775。原始源文件与 Apache-2.0 许可证保存在 docs/softglass-upstream；衍生文件为 src/softglass/body.glsl、math.ts、wallpaper.ts、tokens.json 及 renderer.ts 的对应计算与 uniform 绑定。Web/Vue 适配及修改日期：2026-11-19。glassy-liquid 已从运行依赖移除，早先的 MIT 依赖说明仅为历史记录。完整移植边界见 docs/softglass-adapter.md。

## NexioUI 导航图标

主导航、外观入口、搜索和新增使用 NexioUI 0.1.1 的十个矢量路径，固定源码提交 499fc1e318cd5fc82aa5709b9ef42655b547d549。路径、视口、填充规则和坐标方向转换为 SVG，保存于 src/assets/nexio-icons.json。源文件声明 Copyright 2025, compose-miuix-ui contributors，许可证为 Apache-2.0。完整原文保存在 docs/licenses/NexioUI-0.1.1--LICENSE。语义映射与 Vue 组件为 Personal OS 实现。

## PDF 正文提取

使用 Mozilla PDF.js（pdfjs-dist 5.7.284，Apache-2.0）在本地提取 PDF 文字。构建同时打包解析工作线程、CMap、标准字体和相关资源，不依赖在线 CDN。许可证保存于 docs/licenses/pdfjs-dist--LICENSE，各资源目录中的附带许可随资源一同保留。

## 默认网页壁纸

山岚照片由 Willian Justen de Vasconcellos 摄于巴西彼得罗波利斯，来源为 https://unsplash.com/photos/landscape-photography-of-mountains-with-fog-_MMP5j_fCqw 。个人知识助手采用 Unsplash License（https://unsplash.com/license）提供的资源，保存为 src/assets/mountain-fog.jpg。页面根据屏幕比例实时裁切，并用同一份纹理绘制背景和玻璃。

### 网页外观预览的备选壁纸

下列照片均来自 Unsplash，并按 [Unsplash License](https://unsplash.com/license) 使用。网页安装后从本地载入照片。

- 暖金沙丘，Arno Moller，[原图](https://unsplash.com/photos/a-group-of-sand-dunes-in-the-desert-dDnd4PVmg9Q)。
- 蓝紫暮色，Mikhail Repin，[原图](https://unsplash.com/photos/purple-and-blue-twilight-sky-with-dark-mountain-silhouettes-qeGBhEGCGMY)。
- 海岸余晖，Lisa Grünewald，[原图](https://unsplash.com/photos/calm-ocean-shoreline-at-dusk-with-soft-pastel-sky-zjaAdVvmWmA)。
- 晨雾草甸，Sergej（skstrannik），[原图](https://unsplash.com/photos/misty-morning-over-a-green-field-and-forest-76D1c2uTa-g)。
