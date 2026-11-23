# 液态玻璃实现调研

检索与源码查阅日期：2026-11-19。本轮先调研，不修改 Demo 界面。

## 结论

优先候选为 [9und30/glassy-liquid](https://github.com/9und30/glassy-liquid)。已查阅 README、package.json、LICENSE、Vue 绑定、材质预设及 Surface 组件源码。它提供可直接使用的 Vue 3 组件和 useGlass，折射引擎无需自行编写。仓库当前 package.json 为 0.1.0，属于早期版本；接入前仍须核对实际发布包并进行本地验收。

## 候选比较

| 项目 | 已核查内容 | 选择依据 |
| --- | --- | --- |
| [glassy-liquid](https://github.com/9und30/glassy-liquid) | MIT 正文、Vue 绑定、材质与 Surface 源码 | 优先验证，具备组件、现有 DOM 增强、降级和无障碍机制 |
| [nordify/css-liquid-glass](https://github.com/nordify/css-liquid-glass) | MIT 正文、CSS、引擎 TypeScript、HOW-IT-WORKS | 可移植的折射与反射参考；集成和性能调试工作更多 |
| [WXperia/liquid-glass-vue](https://github.com/WXperia/liquid-glass-vue) | README、package.json | Vue 3 原生适配；包声明 MIT，但本次尝试读取仓库根 LICENSE 返回 404，授权链还需进一步确认 |
| [sapryniukt/vue-liquid-glass](https://github.com/sapryniukt/vue-liquid-glass) | 仓库授权标识和组件 API | Vue 3，仓库标识 GPL-3.0；本轮不优先采用 |

## 已确认的代码细节

1. glassy-liquid 的 `src/vue/index.ts` 导出 GlassSurface、GlassButton、GlassSearch 等组件。Vue 双向绑定通过 `update:*` 事件实现。useGlass 在挂载时创建实例、配置变化时更新、卸载时销毁。
2. `src/engine/materials.ts` 区分 regular 与 clear，并分别定义浅色和深色预设。浅色 regular 的源码默认包含 blur 9、saturation 1.5、白色 fill alpha 0.4；CSS 降级使用 blur 20 与 alpha 0.58。应优先使用现成预设，再验证任务文字可读性，不能仅抄一个 blur 数值。
3. 项目文档说明 Chromium 可使用背景 SVG 位移折射；Safari、Firefox 对普通页面背景使用磨砂降级。场景渲染有另外的媒体 / DOM 路径，不能据此承诺普通页面跨浏览器折射一致。本轮尚未运行这些浏览器实测。
4. nordify 的实现把折射、边缘反射、高光、白色罩层与前景内容拆开。正文不经过位移滤镜。其文档指出嵌套背景滤镜和某些祖先样式会改变 backdrop root；大量面板直接叠加滤镜可能既看不到背景，又增加开销。

## 应用于当前 Demo 的方向

依据 [Apple Materials 规范](https://developer.apple.com/design/human-interface-guidelines/materials)，液态玻璃主要承担导航与控制层的角色；内容层应采用标准材质，避免所有内容都变成透明透镜。

- 侧栏、顶部操作栏、搜索与浮层：先验证现成 regular 材质和组件。
- 任务列表、目标进度、AI 前后对比、日期工作量：采用统一的浅色内容表面，优先保证文字可读。
- 保留现有 Vue、Naive UI 表单、完成确认及 AI 应用确认逻辑。使用库公开 API 适配现有 DOM，避免为了材质重写业务控件。
- 实际接入前核对 npm 发布内容，锁定版本，保存 MIT、NOTICE 及依赖声明。
- 接入后检查五页、任务抽屉、下拉层、键盘焦点、390px 窄屏、滚动性能、减少透明度与减少动态效果设置。

## 精确源码入口

- https://github.com/9und30/glassy-liquid/blob/main/src/vue/index.ts
- https://github.com/9und30/glassy-liquid/blob/main/src/engine/materials.ts
- https://github.com/9und30/glassy-liquid/blob/main/src/components/surface.ts
- https://github.com/9und30/glassy-liquid/blob/main/LICENSE
- https://github.com/nordify/css-liquid-glass/blob/main/src/glass/liquid-glass.css
- https://github.com/nordify/css-liquid-glass/blob/main/src/glass/liquid-glass.ts
- https://github.com/nordify/css-liquid-glass/blob/main/HOW-IT-WORKS.md
