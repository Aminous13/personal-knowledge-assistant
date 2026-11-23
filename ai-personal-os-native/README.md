# Personal OS · 原生前后端合并版

## V0.2.2

Windows 和 Android 默认使用云景照片。照片按窗口比例裁切，以主云团为构图中心。

## V0.2.1

- 保存目标和任务后立即显示服务端返回的数据。工作区读取失败时可以单独重试。
- 应用回到前台时刷新提醒和排期。持续打开时也会按工作区时区检查跨日。
- 草案按目标加载，当前会话内切换目标或页面可保留逐项审核选择。
- 在设置中按星期编辑可用容量，或单独设置指定日期的例外。
- Android 设置支持使用系统文件选择器导出和恢复数据库。恢复前展示 SHA-256 供核对，完成后重新加载工作区。
- 源码包包含原生应用和两个后端目录。Windows 便携包、Android APK 和源码包可分别构建或归档。

## V0.2.0

- **Windows**：解压 `PersonalOS-Windows-0.2.0.zip`，打开 `PersonalOS/PersonalOS.exe`。便携包自带 Java 与 Python，应用会启动后台子进程。数据库使用 `%LOCALAPPDATA%/AI Personal OS/personal-os.db`，已有同路径的后端数据会继续使用。Windows 后端通过应用的私有管道工作。
- **Android**：安装 `PersonalOS-0.2.0-debug.apk`，支持 Android 8.0+、ARM64 和 x86-64。APK 内含 Python 后端，在同一应用进程运行，数据库保存在应用私有目录。
- 两端各自保管数据。首次使用空数据库时从「目标」页新建目标，再创建任务。目标、任务、容量、截止提醒与草案应用由同一套后端处理。旧版演示数据文件保留在原位置。
- 在「显示与本地数据」设置里输入百炼 API Key、选择模型并测试连接。目标、任务、容量和已有草案可离线查看与管理。生成规划草案需要联网与可用的百炼账号，接受的建议经确认后才写入正式任务。

## V0.1.2 原生演示版记录

Windows + Android，Kotlin / Compose Multiplatform。V0.1.2 使用本地中文模拟数据。Vue 原型位于同级 `ai-personal-os-demo`。

## 使用

- Windows：解压交付的便携 ZIP，打开 `PersonalOS/PersonalOS.exe`。整个文件夹必须保留，自带运行环境，无需启动 Vite 或安装 Java。
- Android：安装交付的 `PersonalOS-0.1.2-debug.apk`。这是未上架的调试 Demo，不是正式发布包。
- 本地数据位置：Windows 为 `%LOCALAPPDATA%/PersonalOS-Demo/state.json`；Android 为 App 私有文件目录。两端数据独立保存，本阶段没有同步。
- Ctrl + K 打开 Windows 全局搜索；点击任务打开详情，完成任务需确认；AI 建议接受后还需统一确认应用。

## 玻璃代码来源

直接编译 SoftGlass 固定提交 `ec6a3436b63efae8e1e10b85b4b08d4aba79b775`。53 个原始 Kotlin 文件与下载的源码归档逐字节相同，Gradle 构建时强制检查。

使用原库自带的磨砂档位 `FROSTED`。V0.1.2 根据“太通透了，要模糊”的反馈，恢复 alpha 1 的完整模糊采样，默认模糊 12dp，并降低原接口中的灰白调色参数。背景颜色透出，细节被模糊，文字保持清晰。在“显示与数据设置”中可调模糊强度 8–24dp，松开后保存。旧版透明度设置不再使未模糊的背景透出，任务数据保留。

没有改写原库的底色混合、光照、折射、圆角、shader 或降级算法。模糊和灰白感只通过接入参数配置：innerColorWhite=0.04、innerColorMix=0.16、brightness=0.02、luminanceAmount=0.05。原库 53 个 Kotlin 文件依然逐字节不变，没有把 CSS 或 WebGL 近似实现嵌入 App。

源码一致不等于所有设备像素完全一致。Android 13 / API 33 及以上支持原库 AGSL 实时着色器；更低版本由原库自行降级并在界面提示。此版本不承诺复制课表截图及壁纸，按用户最终澄清只要求原版代码与磨砂通透效果。

`MaterialRenderTest` 对相同背景/尺寸，比较“直接调用上游原接口”与“App 接入组件”的原生渲染；覆盖密度 1、1.5、2，输出成对 PNG 与 SHA-256。它证明当前 Windows 渲染接入没有改写效果，不代表已在 Android GPU 上逐像素比较。

V0.1.2 输出同背景的 `before.png` / `after.png`，检查细节边缘能量降低，背景颜色仍有变化，避免露出未模糊的纹理。这些是原生渲染对照，不是新版本窗口的人工验收截图；窗口实际观感由用户检查。

## 源码构建

解压 `PersonalOS-Native-Source-0.2.2.zip` 后，三个目录 `ai-personal-os-native/`、`backend/`、`android-backend/` 保持同级，进入 `ai-personal-os-native/` 执行下列命令。

需要 Windows、JDK 21、Gradle 9.5.1，并设置 `JAVA_HOME`。Windows 打包使用按 [后端 README](../backend/README.md) 安装依赖的 `backend/.venv`。Android 构建还需要 SDK Platform 36 和 37、Build Tools 37.0.0 及 Python 3.13，并设置 `ANDROID_HOME`。工程使用 Kotlin 2.4.10 / Compose 1.12.0，与固定原库一致。

推荐把源码放到英文路径，例如 `C:/dev/PersonalOS`。中文路径可能导致 Java 测试子进程无法解析类路径。当前工作区通过英文路径目录联接构建，未搬走或覆盖原项目。

```powershell
gradle verifySoftGlassSource :shared:jvmTest
gradle :desktop:run
gradle :androidApp:assembleDebug
```

如果使用当前工作区已准备的 `.tools`，或已在环境中配置 JDK/Gradle/SDK，可执行：

```powershell
./scripts/build.ps1 -Target Windows
./scripts/build.ps1 -Target Android -AndroidPython C:/Python313/python.exe
```

构建脚本先运行原库完整性检查及测试。Windows 使用 JDK 自带的 jpackage，便携程序输出到 `release/PersonalOS-Windows-0.2.2/PersonalOS/`，同时生成便携 ZIP。重复构建同版本前请移动已有的便携程序目录。

源码归档可独立制作，Windows 归档使用已构建的便携程序目录。归档脚本默认处理两个目标并保留已存在的 ZIP，传 `-Force` 可替换选定目标的归档。源码归档排除本地工具链、构建缓存、环境配置、数据库与凭据文件。

```powershell
./scripts/archive.ps1 -Target Source
./scripts/archive.ps1 -Target Windows
```

## 目录

- `vendor/`：固定的 SoftGlass 原始源码与来源归档。
- `softglass/`：构建接线，直接引用 vendor 源码。
- `shared/`：五页界面、共享状态、模拟数据、业务规则、平台存储与测试。
- `desktop/`、`androidApp/`：两端启动入口。
- `scripts/verify-upstream.ps1`：独立检查原库 53 个 Kotlin 文件。
- `screenshots/`：实际运行截图；`docs/verification.md`：核验记录。
- `licenses/`、`THIRD_PARTY_NOTICES.md`：许可与依赖来源。

## 已实现

- Dashboard、目标、任务、AI 草案审核、未来七天时间安排。
- 任务创建/编辑、完成确认、两级任务、状态/优先级/目标筛选、详情面板、多项依赖。
- AI 新建/修改/改期/取消建议，接受、拒绝、修改后接受、部分应用、变更对照与应用确认。
- 按日期计算容量、逾期/阻塞/冲突提示、目标任务进度。
- 49 条原创情境问候，同日稳定、手动切换避免最近重复。
- 搜索、窄屏导航、侧栏收起、本地持久化、空状态与读写失败提示。
- 原库磨砂材质，所有页面与详情/确认弹窗共用同一接入组件。

## 未实现

真实 AI、服务端、账号、设备同步、小时日历、正式签名/商店发布、iOS。背景与课表图片不做逐像素复刻。设备上的实际验证范围以核验记录为准。
