# Native application scope

User selected Windows + Android after requiring original SoftGlass visual behavior rather than a webpage approximation. This supersedes the earlier Vue-only implementation constraint for this native deliverable. Original five-page front-end demo features remain in scope; data stays simulated/local, no backend or paid AI.

Use original SoftGlass source for continuous G2 outlines, live backdrop sampling, native shaders and blur. Final user clarification: frosted/translucent visual quality is required; matching the screenshot or wallpaper is not required. Keep upstream source unchanged and use its built-in FROSTED level. Do not override fill, radius, shader or fallback at the application layer. A deterministic procedural backdrop supplies texture; identical inputs are used in render integration comparisons.

V0.1.1 clarification: user found the default frost insufficiently translucent. Original library remains unchanged; application may set the existing alpha uniform (default 0.58) and choose the original 6dp surface-blur setting. Expose translucency in settings and persist it locally. This supersedes the earlier application-parameter lock, not source integrity. User handles actual-window visual review; do not automate their desktop.

Windows: native JVM Compose window and self-contained runnable distribution where available. Android: native activity and debug APK. Shared business logic and UI. A debug APK is a test deliverable, not a store publication. No release signing key or store deployment is requested.

V0.1.2 supersedes V0.1.1: user wants blurry frost rather than sharp background showing through. Keep alpha 1, default blur 12dp (adjustable 8–24dp), reduce existing fog-tint parameters through the original API. Retire the opacity setting without deleting tasks. Do not patch the original library; user performs actual-window review.
