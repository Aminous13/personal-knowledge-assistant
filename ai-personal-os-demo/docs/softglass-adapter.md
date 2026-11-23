# SoftGlass Web/Vue 源码适配

源仓库：https://github.com/HaoZai000/softglass
固定源码提交：ec6a3436b63efae8e1e10b85b4b08d4aba79b775
许可证：Apache-2.0，原文及被使用的 Kotlin 源文件保留在 docs/softglass-upstream。

## 已移植

- scripts/port-softglass.cjs 从上游 Kotlin 字符串抽取 SdfG2Corner、GLASS_LIQUID、主体、背景采样和颜色处理函数，转换为 src/softglass/body.glsl。float/half 向量转为 GLSL vec；shader.eval 的像素坐标改为 texture2D 归一化坐标；保留计算公式，不以 CSS 模糊替代光学计算。
- 原版 smooth5Map / circleAt、miRefract、倒角法线、反射采样、双方向光、亮度曲线、饱和度、压暗、底边提亮和幂次调色。
- GlassToken.kt 的 13 行参数自动提取为 tokens.json；Default 采用 SoftGlassStyle 与 TokenTone 的对应值。
- SoftGlassBackdrop.kt 的 1024 最大边长、七级 2×2 降采样、每级三趟半径 1 的可分离盒式模糊；levelPair 使用原版对数切级公式。透明像素未用于当前壁纸源，测试源为不透明纹理。
- 独立 WebGL canvas 作为面板背景；前景保持原生 DOM，不栅格化按钮、文字与表单。提供 SoftGlassPanel.vue、现有 v-glass 适配及 Naive UI Teleport 浮层挂载。
- SOFT、FROSTED、NONE；支持减少透明度、强制颜色、WebGL 不可用 / 上下文丢失实色降级；销毁时释放监听器和 GPU 资源。渲染按尺寸 / 位置 / 参数变化触发，无持续动画循环。

## 浏览器适配差异

这是上游**静态壁纸路径**的首版移植，不声称与原生像素一致。

1. 纹理来自本地 Canvas 壁纸（默认低对比背景，验收页提供网格 / 色带）。没有任意 DOM 实时背板采样，不会折射下面任务文字或图片；上游 SoftGlassLiveShader 尚未接入。
2. 可见轮廓目前采用圆角裁剪。原版 G2 Path / 贝塞尔连续轮廓尚未移植；光学 SDF 使用上游原有圆角距离场。不能称为完整 G2 复刻。
3. 上游 Skia/AGSL 采样与浏览器 WebGL 纹理过滤、颜色空间及边缘抗锯齿有差异；canvas 分辨率限制为最高 1.5× DPR，控制 GPU 开销。
4. 当前启用 SOFT 支路；上游可选液态色散函数已保留在生成 shader 中，但没有开放液态色散模式。阴影使用上游默认 24px / 黑10% / y+4px 的 CSS 对应，未移植 Skia 离屏挖空阴影。
5. 13 个 token 值逐行提取；WebGL 视觉验证为应用内 Chromium。没有执行 Android / iOS 原版截图对照，也未验证 Safari / Firefox。

## 验证和使用

npm ci，然后 npm run dev。
主界面沿用五页。额外的开发验收页：/#/glass-lab，可切换源码档位、SOFT/FROSTED/NONE、模糊、圆角及背景网格。

Vue 用法：

```vue
<script setup lang="ts">
import SoftGlassPanel from './components/SoftGlassPanel.vue'
</script>
<template>
  <SoftGlassPanel preset="COMMON_SMALL_REGULAR" mode="SOFT" :radius="28">
    <button>原生 DOM 控件</button>
  </SoftGlassPanel>
</template>
```

运行 node scripts/port-softglass.cjs 可从保留的原始源码重新生成着色器与档位。修改前先核对固定提交与 Apache 许可证。npm test 验证 13 个档位与已知原值、切级边界、smooth5 与 SDF 基准；浏览器另行验证 shader 编译、模式切换、实际画面、交互及窄屏。

## 用户参考图调整（2026-11-19）

依据用户提供的课表截图，当前视觉转为深色有色磨砂、弱边光和浅彩文字。仅参考材质与颜色组织，没有把课表截图或其中壁纸作为产品背景素材。

WebGL 适配增加 GlassFill.kt 的深色 CustomizeFill 对应：uGlassColor 使用指定颜色，uUnshade=0.55，饱和度上限 2。导航默认使用 FROSTED 与 COMMON_SMALL_REGULAR；目标卡片分别指定暖金、青绿、紫灰填充。FROSTED 关闭强折射与方向高光。普通内容表面通过标准 CSS 背景模糊显示磨砂，不声明这些区域都运行了光学 shader。NONE 模式按填充色输出实色，以保证深色文字主题下的可读性。

构建和 17 项测试通过。此版仍属于静态壁纸路径，原版 G2 可见轮廓尚未移植，前述边界继续适用。
