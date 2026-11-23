# Windows + Android Personal OS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build installable Windows and Android native front-end demo apps using unchanged SoftGlass rendering source.
**Architecture:** Shared Kotlin/Compose UI and local business state; JVM desktop and Android application launchers. Vendored SoftGlass commit ec6a3436b63efae8e1e10b85b4b08d4aba79b775 supplies geometry, live backdrop sampling, shaders and blur without WebGL/CSS approximations.
**Tech Stack:** Kotlin Multiplatform, Compose Multiplatform, Material 3 interaction primitives, upstream SoftGlass, Gradle; no network backend or AI service.
**Spec:** docs/native-spec.md

## Global Constraints
- Target Windows + Android. Preserve existing Vue demo and backend directory.
- Five pages: dashboard, goals, tasks, AI planning review, seven-day schedule.
- Local simulated Chinese data, persistent on-device. AI must require user acceptance and confirmation.
- Original SoftGlass shaders/geometry/blur source remains byte-identical. Build metadata adaptation is separately recorded.
- Match a shared background, size, density, preset and material mode for optical comparison; do not promise identical output on unsupported GPUs.

## Review Focus
- Two-level task validation; parent/dependency completion restrictions.
- Atomic partial proposal apply with confirmation; repeat apply never duplicates.
- Corrupt local state reports an error with recoverable demo defaults.
- Narrow Android screens keep navigation, detail forms and confirmation controls usable.
- Same original preset and source on both targets, capability-driven fallback disclosed.

### Task 1: Native toolchain and unchanged upstream library
- [ ] Download local JDK and Gradle; verify artifact hashes where provided.
- [ ] Configure JVM library and desktop application; compile shader source without editing upstream Kotlin.
- [ ] Configure Android application target and SDK; produce installable debug APK.

### Task 2: Shared local state and persistence
Files: shared/src/commonMain/.../model/Models.kt, DemoStore.kt, Greetings.kt; commonTest/DomainTest.kt.
- [ ] Add tests for parent levels, completion restrictions, partial apply and capacity; observe failures before implementation.
- [ ] Implement reactive immutable records with persistence callbacks; run meaningful tests.

### Task 3: Native five-page UI and original material wrapper
Files: shared/.../ui/{App,GlassSurface,Dashboard,Goals,Tasks,Planning,Schedule,TaskEditor}.kt.
- [ ] Native shell and narrow-screen navigation.
- [ ] Wrapper calls upstream drawBackdrop, ContinuousRoundedRectangle, original runtime shader and uniform API; no reimplemented optical equations.
- [ ] Task list, edit form, confirmation, filtering, goal detail, proposal review and date capacity.
- [ ] Original-material comparison preview with explicit parameters and fallback information.

### Task 4: Packaging and verification
- [ ] Run shared domain tests, desktop compile/package and Android assembleDebug.
- [ ] Actually run Windows app; verify task, goal, proposal and navigation interactions; capture screenshots.
- [ ] Run Android device/emulator if available; otherwise label build-only validation explicitly.
- [ ] Whole-project review, fix significant findings, verify source integrity; deliver builds, source and instructions.
