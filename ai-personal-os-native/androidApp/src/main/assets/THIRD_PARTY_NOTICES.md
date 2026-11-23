# 开源来源与依赖

## SoftGlass

- 来源：https://github.com/HaoZai000/softglass
- 固定提交：`ec6a3436b63efae8e1e10b85b4b08d4aba79b775`。
- Apache-2.0；完整许可证在 `licenses/SOFTGLASS-APACHE-2.0.txt` 及 vendor 原目录。
- 直接编译原始 `commonMain`、`skikoMain`、`androidMain` Kotlin 源码，共 53 个文件。没有移植、重写或修改渲染算法。
- 本项目另外提供 Gradle 接线与平台启动模块，未构建 iOS。上游 Kotlin 源码不变。
- 使用原库 `GlassPreset.Default`、`GlassMaterialLevel.FROSTED`、`chromeStyle`、实时采样、原始 shader/uniform、连续圆角和投影。V0.1.2 保留 alpha 1 的完整采样，默认 12dp 模糊，通过原接口降低灰白调色参数；未修改原库算法。
- 上游仓库自行声明其效果来自对 HyperOS shader 的分析与适配，不是小米系统原版代码；本 Demo 不声称等同于系统原版。

## Lucide

- 来源：https://github.com/lucide-icons/lucide ，本地已有 `lucide-vue-next` 0.468.0 的图标几何。
- ISC；完整许可证在 `licenses/LUCIDE-ISC.txt`。
- LayoutDashboard、Target、ListTodo、Sparkles、CalendarDays 的几何转接为 Compose Canvas 绘制；未使用商业产品图标。

## 编译与运行依赖

| 依赖 | 使用版本 | 许可 |
| --- | --- | --- |
| Kotlin / Compose compiler plugin | 2.4.10 | Apache-2.0 |
| Compose Multiplatform | 1.12.0 | Apache-2.0 |
| Compose Material 3 | 1.9.0 | Apache-2.0 |
| kotlinx.serialization-json | 1.9.0 | Apache-2.0 |
| AndroidX Activity Compose | 1.12.0 | Apache-2.0 |
| Android Gradle Plugin | 9.2.1 | Apache-2.0 |
| Gradle | 9.5.1 | Apache-2.0 |
| OpenJDK | 21 | GPLv2 with Classpath Exception |
| Skiko / Skia | Compose 解析的版本 | Apache-2.0 / BSD-style，声明保留于依赖包 |

Windows 包含 OpenJDK 精简运行环境，其 `runtime/legal` 保留许可证。依赖 JAR 原封打包，包含各自的 META-INF 声明。Android SDK 仅用于构建，不作为 SDK 随源码包再分发。构建镜像下载的平台包已对照仓库清单进行 SHA-1 校验。

## 设计与原创内容

沿用既有 V0.1 的五页业务范围。Linear、Notion、Plane 等仅为最初交互参考，没有复制其专有素材或 AGPL 源码。背景为本项目绘制的向量背景，49 条中文问候和示例任务为演示内容。用户已澄清无需复刻参考课表截图或其壁纸。
