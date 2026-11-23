// Derived from HaoZai000/softglass, Apache-2.0. See docs/softglass-upstream.
precision highp float;
uniform vec2 uResolution;
uniform float uDpr;
uniform float uNone;
uniform float uWallpaperBrightness;
uniform float uContinuousCorner;

float radiusAt(vec2 c, vec4 r) {
    if (c.x >= 0.0) {
        return c.y <= 0.0 ? r.y : r.z;
    } else {
        return c.y <= 0.0 ? r.x : r.w;
    }
}

float sdRoundRect(vec2 p, vec2 halfSize, float r) {
    vec2 q = abs(p) - halfSize + r;
    vec2 outside = max(q, vec2(0.0));
    float roundDistance = length(outside);
    if (uContinuousCorner > 0.5) {
        vec2 squared = outside * outside;
        roundDistance = sqrt(sqrt(dot(squared, squared)));
    }
    return roundDistance + min(max(q.x, q.y), 0.0) - r;
}

vec2 roundRectGrad(vec2 p, vec2 halfSize, float r) {
    vec2 q = abs(p) - halfSize + r;
    vec2 g;
    if (q.x > 0.0 && q.y > 0.0) {
        vec2 slope = uContinuousCorner > 0.5 ? q * q * q : q;
        g = slope / max(length(slope), 1e-4);
    } else {
        g = (q.x > q.y) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    }
    return sign(p) * g;
}

uniform float uLiquid;
uniform float uLiquidHeightPx;
uniform float uLiquidAmountPx;
uniform float uLiquidDepth;
uniform float uLiquidDispersion;
uniform float uLiquidInnerX;

float liquidCircleMap(float t) {
    t = clamp(t, 0.0, 1.0);
    return 1.0 - sqrt(max(1.0 - t * t, 0.0));
}

// 柔光的 inner 是硬切：从 x ≈ uLiquidInnerX 起方向光与反射整段消失。
// 液态档把这两项在到达边界前收干净，否则折射带内侧会出现一条「折射突然消失」的直边。
float liquidEdgeGate(float x) {
    if (uLiquid <= 0.5) { return 1.0; }
    return 1.0 - smoothstep(uLiquidInnerX * 0.45, uLiquidInnerX, x);
}

// 位移为负 = 往形状内部采样：边缘的内容被「压」进来，形成凸透镜的挤压感。
vec2 liquidRefractOffset(vec2 p, vec2 halfSize, float cornerR, float sd) {
    float band = clamp(-sd / max(uLiquidHeightPx, 1e-3), 0.0, 1.0);
    float amount = -liquidCircleMap(1.0 - band) * uLiquidAmountPx;
    float gradR = min(cornerR * 1.5, min(halfSize.x, halfSize.y));
    vec2 grad = roundRectGrad(p, halfSize, gradR);
    vec2 radial = p / max(length(p), 1e-3);
    vec2 dir = grad + uLiquidDepth * radial;
    return amount * dir / max(length(dir), 1e-4);
}

uniform vec2 uSize;
uniform vec4 uCornerRadii;
uniform vec2 uOrigin;

uniform sampler2D uWallpaperA;
uniform sampler2D uWallpaperB;
uniform sampler2D uWallpaperCoarse;
uniform vec4 uTexMap;
uniform vec2 uTexSizeA;
uniform vec2 uTexSizeB;
uniform vec2 uTexSizeCoarse;
uniform float  uLevelScaleA;
uniform float  uLevelScaleB;
uniform float  uLevelScaleCoarse;
uniform float  uBlendT;

uniform float  uEdgePx;
uniform float  uEdgePow;
uniform float  uInvEdgePow;
uniform float  uThicknessPx;
uniform float  uReflectOffsetPx;
uniform float  uIOR;
uniform float  uReflStrength;
uniform float  uReflLighten;
uniform float  uColorPow;
uniform vec4 uGlassColor;
uniform float  uAlpha;
uniform float  uHit;
uniform float  uInnerBottom;
uniform float  uEdgeHighlight;
uniform float  uLightFalloff;
uniform vec3 uLightDir;
uniform float  uAngleK;
uniform float  uLightIntensity;
uniform float  uLightOpposite;
uniform float  uUnshade;
uniform float  uUsePowGate;
uniform float  uDebug;
uniform float  uNmlZAAThreshold;

uniform float  uDarker;
uniform vec2 uDarkerRange;
uniform vec4 uLuminance;
uniform float  uLuminanceAmount;
uniform float  uSaturation;
uniform float  uBrightness;
uniform float  uBgSat;
uniform float  uBgBri;
uniform float  uInnerWhite;
uniform float  uInnerMix;
uniform float  uBurn;

vec4 uWallpaperASample(vec2 p){return texture2D(uWallpaperA,p/uTexSizeA) * uWallpaperBrightness;}
vec4 uWallpaperBSample(vec2 p){return texture2D(uWallpaperB,p/uTexSizeB) * uWallpaperBrightness;}
vec4 uWallpaperCoarseSample(vec2 p){return texture2D(uWallpaperCoarse,p/uTexSizeCoarse) * uWallpaperBrightness;}
const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);


const vec3 GLASS_LUMA = vec3(0.2126, 0.7152, 0.0722);

vec3 sampleCoarse(vec2 texPx) {
    return uWallpaperCoarseSample(
        clamp(texPx * uLevelScaleCoarse, vec2(0.5), uTexSizeCoarse - 0.5)
    ).rgb;
}

vec3 sampleLevel(vec2 texPx) {
    vec3 a = uWallpaperASample(clamp(texPx * uLevelScaleA, vec2(0.5), uTexSizeA - 0.5)).rgb;
    if (uBlendT <= 0.0) { return a; }
    vec3 b = uWallpaperBSample(clamp(texPx * uLevelScaleB, vec2(0.5), uTexSizeB - 0.5)).rgb;
    return mix(a, b, uBlendT);
}

uniform vec3 uDarkerColor;

float glassLuma(vec3 c) { return dot(c, GLASS_LUMA); }

vec3 glassDarker(vec3 c) {
    float k = mix(0.0, uDarker, smoothstep(uDarkerRange.x, uDarkerRange.y, glassLuma(c)));
    return mix(c, uDarkerColor, k);
}

vec3 glassAdjust(vec3 c, float sat, float bri) {
    float l = dot(c, vec3(0.2125, 0.7153, 0.0721));
    return mix(vec3(l), c, sat) + bri;
}

vec4 processGlassColor(vec3 refractCol, vec3 bigCol) {
    vec3 c = glassDarker(refractCol);
    float l = clamp(glassLuma(c), 0.0, 1.0);
    float lc = ((uLuminance.x * l + uLuminance.y) * l + uLuminance.z) * l + uLuminance.w;
    float curve = clamp(lc, 0.0, 1.0) / max(l, 0.01) * smoothstep(0.0, 0.1, l);
    c = c * mix(1.0, curve, uLuminanceAmount);
    c = glassAdjust(c, uSaturation, uBrightness);

    vec3 b = glassDarker(bigCol);
    b = glassAdjust(b, uBgSat, uBgBri);
    b = mix(b, vec3(1.0), uInnerWhite);

    float lumin = clamp(glassLuma(b), 0.0, 1.0);
    float tBurn = (uBurn <= 0.0) ? 1.0 : pow(lumin, uBurn);
    tBurn -= 0.5;
    float ratio = 0.8 * mix(lumin, 1.0, 1.587 * tBurn * tBurn * tBurn + 0.5);

    vec3 gcr = mix(vec3(1.0), b, ratio);
    float m = (gcr.r + gcr.g + gcr.b) / 3.0;
    float gmask = smoothstep(0.0, 0.4, length(b - vec3(m)));
    gcr = mix(vec3(m), gcr, gmask);
    gcr = mix(gcr, uGlassColor.rgb, uGlassColor.a);

    float im = uInnerMix * ratio;
    c = mix(c * gcr, gcr, im);
    return vec4(clamp(c, vec3(0.0), vec3(1.0)), 1.0);
}


float smooth5Map(float t) {
    t = mix(0.5, 1.0, t);
    t = clamp(t, 0.0, 1.0);
    t = t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
    return (t - 0.5) * 2.0;
}

// (circle, d(circle)/dx) 共用一次 sqrt(x)
vec2 circleAt(float x) {
    float s = sqrt(clamp(x, 0.0, 1.0));
    float sr = max(s, 1e-2);
    float u = 0.5 + 0.5 * sr;
    return vec2(smooth5Map(s), 15.0 * u * u * (1.0 - u) * (1.0 - u) / sr);
}

float luma(vec3 c) { return dot(c, LUMA); }

vec3 miRefract(vec3 I, vec3 N, float eta) {
    float d = dot(N, I);
    float k = 1.0 - eta * eta * (1.0 - d * d);
    if (k < 0.0) { return vec3(0.0); }
    return eta * I - (eta * d + sqrt(k)) * N;
}

vec4 hsvv(vec4 col, float lighten) {
    float v = luma(col.rgb);
    float w = smoothstep(0.0, 0.5, v);
    float k = mix(1.0 - v, v, w);
    float g = 1.0 + smoothstep(0.0, 1.0, lighten) * mix(0.75, 0.4, w);
    return vec4((col.rgb + k) * g - k, col.a);
}

float dynamicAdd(vec3 color) {
    return mix(0.5, mix(0.5, 1.0, smoothstep(0.2, 1.0, distance(vec3(1.0), color))), luma(color));
}

vec3 addLight(vec3 color, vec3 lightColor, float strength) {
    float w = 0.3 + 0.7 * clamp(1.9 - 2.15 * luma(color), 0.0, 1.0);
    return color + lightColor * strength * w;
}

float calculateLighting(vec3 normal, vec3 lightDir, float intensity) {
    float d = dot(normal, lightDir);
    float angleFactor = clamp(1.0 - sqrt(max(1.0 - d, 0.0)) * uAngleK, 0.0, 1.0);
    return max(d, 0.0) * intensity * angleFactor;
}

vec4 processLighting(vec4 color, vec3 normal, float x, float falloffEnd) {
    vec3 lightNormal = vec3(normal.x, -normal.y, normal.z);
    float l1 = calculateLighting(lightNormal, uLightDir, uLightIntensity);
    float l2 = calculateLighting(lightNormal, uLightDir * vec3(-1.0, -1.0, 1.0), uLightOpposite);
    float lightRatio = dynamicAdd(color.rgb);
    float mask = (falloffEnd >= 0.999)
        ? 1.0
        : 1.0 - smoothstep(0.0, max(falloffEnd, 1e-3), x);
    float lightenParam = (l1 + l2) * 2.0 * lightRatio * mask;
    return hsvv(color, lightenParam);
}

// 液态折射：偏移先换算到金字塔 texel 空间；色散权重与参考实现逐项一致。
vec3 sampleLiquid(vec2 texPx, float texK, vec2 p, vec2 halfSize, float cornerR, float sd) {
    vec2 offset = liquidRefractOffset(p, halfSize, cornerR, sd) * texK;
    vec2 base = texPx + offset;
    if (uLiquidDispersion <= 0.0) { return sampleLevel(base); }

    vec2 spread = offset * (uLiquidDispersion * (p.x * p.y) / max(halfSize.x * halfSize.y, 1e-3));
    vec3 c = vec3(0.0);
    vec3 s0 = sampleLevel(base + spread);
    c.r += s0.r / 3.5;
    vec3 s1 = sampleLevel(base + spread * (2.0 / 3.0));
    c.r += s1.r / 3.5; c.g += s1.g / 7.0;
    vec3 s2 = sampleLevel(base + spread * (1.0 / 3.0));
    c.r += s2.r / 3.5; c.g += s2.g / 3.5;
    vec3 s3 = sampleLevel(base);
    c.g += s3.g / 3.5;
    vec3 s4 = sampleLevel(base - spread * (1.0 / 3.0));
    c.g += s4.g / 3.5; c.b += s4.b / 3.0;
    vec3 s5 = sampleLevel(base - spread * (2.0 / 3.0));
    c.b += s5.b / 3.0;
    vec3 s6 = sampleLevel(base - spread);
    c.r += s6.r / 7.0; c.b += s6.b / 3.0;
    return c;
}

vec4 shade(vec2 fragCoord) {
    vec2 halfSize = uSize * 0.5;
    vec2 p = fragCoord - halfSize;
    float cornerR = min(radiusAt(p, uCornerRadii), min(halfSize.x, halfSize.y));
    float sd = sdRoundRect(p, halfSize, cornerR);
    if (sd > 0.0) { return vec4(0.0); }

    float x = clamp(-sd / max(uEdgePx, 1e-3), 0.0, 1.0);
    vec2 cd = circleAt(x);
    float circle = cd.x;
    float a = max(1.0 - circle, 1e-6);
    float w = (x >= 0.85)
        ? 1.0
        : (uEdgePow == 4.0 ? 1.0 - (a * a) * (a * a) : 1.0 - pow(a, uEdgePow));
    float nmlZ = (x >= 0.85) ? 1.0 : circle;

    bool inner = (1.0 - w) <= 0.000001;
    float g = inner ? 0.0 : uEdgePow * ((1.0 - w) / a) * cd.y;
    g = min(g, 64.0);

    float finalAlpha = inner ? 1.0 : smoothstep(0.0, uNmlZAAThreshold, nmlZ);

    vec2 nxy = inner ? vec2(0.0) : roundRectGrad(p, halfSize, cornerR) * g;
    vec3 normal = inner
        ? vec3(0.0, 0.0, 1.0)
        : normalize(vec3(nxy.x, nxy.y, 1.0));

    vec2 texPx = (uOrigin + fragCoord) * uTexMap.xy + uTexMap.zw;
    float texK = uTexMap.x;

    if (uDebug > 0.5) {
        if (uDebug < 1.5) {
            return vec4(x, x, x, 1.0);
        } else if (uDebug < 2.5) {
            return vec4(inner ? 0.0 : 1.0, inner ? 1.0 : 0.0, 0.0, 1.0);
        } else {
            return vec4(sampleLevel(texPx), 1.0);
        }
    }

    vec3 refractionCol;
    if (inner) {
        refractionCol = sampleLevel(texPx);
    } else if (uLiquid > 0.5) {
        refractionCol = sampleLiquid(texPx, texK, p, halfSize, cornerR, sd);
    } else {
        float ior = uIOR + 0.2 * uHit;
        vec3 refractDir = miRefract(vec3(0.0, 0.0, -1.0), normal, 1.0 / ior);
        float refractThickness = mix((uThicknessPx - uEdgePx) * 2.0, uThicknessPx * 2.0, w);
        refractThickness *= step(0.5, uThicknessPx);
        refractionCol = sampleLevel(texPx + refractDir.xy * refractThickness * texK);
    }

    vec3 materialRgb;
    float edgeGate = liquidEdgeGate(x);
    if (inner) {
        materialRgb = refractionCol;
    } else {
        vec2 refractXY = 2.0 * normal.z * normal.xy;
        vec3 reflectionCol = sampleLevel(
            texPx + refractXY * (uReflectOffsetPx * (1.0 - w) * texK)
        );
        materialRgb = mix(refractionCol, reflectionCol, (1.0 - nmlZ) * uReflStrength * edgeGate);
        materialRgb = addLight(materialRgb, reflectionCol, (1.0 - w) * uReflLighten * edgeGate);
    }

    vec3 bigCol = sampleCoarse(texPx);

    vec4 glassMaterial = processGlassColor(materialRgb, bigCol);

    float tEdge = smoothstep(0.0, 1.0, fragCoord.y / max(uSize.y, 1.0));
    glassMaterial.rgb += tEdge * tEdge * uInnerBottom;

    if (!inner && uEdgeHighlight > 0.5) {
        vec4 lit = processLighting(glassMaterial, normal, x, uLightFalloff);
        glassMaterial = mix(glassMaterial, lit, edgeGate);
    }

    if (uUsePowGate > 0.5) {
        glassMaterial = pow(glassMaterial, vec4(uColorPow));
    }
    glassMaterial.rgb = mix(clamp(glassMaterial.rgb, vec3(0.0), vec3(1.0)), uGlassColor.rgb, uUnshade);
    glassMaterial.a *= uAlpha * finalAlpha;

    return vec4(glassMaterial.rgb * glassMaterial.a, glassMaterial.a);
}

void main(){vec2 p=vec2(gl_FragCoord.x,uResolution.y-gl_FragCoord.y)/uDpr;gl_FragColor=uNone>0.5?vec4(uGlassColor.rgb,1.0):shade(p);}
