const fs=require('fs');const dir='docs/softglass-upstream/';
const str=f=>[...fs.readFileSync(dir+f,'utf8').matchAll(/"""([\s\S]*?)"""/g)].map(x=>x[1]);
const common=fs.readFileSync(dir+'GlassShaderCommon.kt','utf8');
const block=n=>common.match(new RegExp('val '+n+' = """([\\s\\S]*?)"""'))[1];
const body=str('SoftGlassBodyShader.kt');
let shader=str('SdfG2Corner.kt')[0]+block('GLASS_LIQUID')+body[0]+block('GLASS_WALLPAPER_COARSE')+block('GLASS_WALLPAPER_LEVELS')+block('GLASS_COLOR_PROCESS')+body[1];
shader=shader.replace(/uniform shader (\w+);/g,'uniform sampler2D $1;').replace(/\b(?:float|half)([234])\b/g,'vec$1').replace(/\bhalf\b/g,'float').replace(/\bmain\(vec2 fragCoord\)/,'shade(vec2 fragCoord)');
for(const [name,size] of [['uWallpaperA','uTexSizeA'],['uWallpaperB','uTexSizeB'],['uWallpaperCoarse','uTexSizeCoarse']]){
 shader=shader.replaceAll(name+'.eval(',name+'Sample(');
 const marker='const vec3 LUMA';const fn='vec4 '+name+'Sample(vec2 p){return texture2D('+name+',p/'+size+');}\n';shader=shader.replace(marker,fn+marker);
}
shader='// Derived from HaoZai000/softglass, Apache-2.0. See docs/softglass-upstream.\nprecision highp float;\nuniform vec2 uResolution;\nuniform float uDpr;\nuniform float uNone;\n'+shader+'\nvoid main(){vec2 p=vec2(gl_FragCoord.x,uResolution.y-gl_FragCoord.y)/uDpr;gl_FragColor=uNone>0.5?vec4(uGlassColor.rgb,1.0):shade(p);}\n';
fs.writeFileSync('src/softglass/body.glsl',shader);
const fields=['edgeWidth','thickness','reflectOffset','reflectionLighten','reflectionStrength','refractIOR','lightIntensity','lightOppositeIntensity','saturation','brightness','darker','innerColorWhite','innerColorMix','colorPow','bgColorSaturation','burn','smallBlurRadius','bigBlurRadius'];
const tokens={};for(const m of fs.readFileSync(dir+'GlassToken.kt','utf8').matchAll(/^    ([A-Z][A-Z_]+)\(([^)]+)\),/gm)){const vals=m[2].split(',').map(x=>Number(x.trim().replace(/f$/,'')));tokens[m[1]]=Object.fromEntries(fields.map((f,i)=>[f,vals[i]]));}
fs.writeFileSync('src/softglass/tokens.json',JSON.stringify(tokens,null,2));
console.log('Translated original shader and extracted',Object.keys(tokens).length,'presets');
