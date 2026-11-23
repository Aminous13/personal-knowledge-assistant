// Apache-2.0 adaptation of HaoZai000/softglass's static-wallpaper renderer.
import fragment from './body.glsl?raw';
import tokens from './tokens.json';
import {defaults,levelPair,smooth5Vertical,type Options,type Style} from './math';
import {wallpaper,scene} from './wallpaper';
export class SoftGlassRenderer {
 private canvas=document.createElement('canvas');private gl:WebGLRenderingContext|null=null;
 private program:WebGLProgram|null=null;private buffer:WebGLBuffer|null=null;private textures:WebGLTexture[]=[];
 private observer:ResizeObserver;private frame=0;private stopped=false;private sources:HTMLCanvasElement[]=[];
 private reduced=matchMedia('(prefers-reduced-transparency: reduce)');private forced=matchMedia('(forced-colors: active)');
 private previousPosition:string;private previousZ:string;
 constructor(private host:HTMLElement,private options:Options={}){
  this.previousPosition=host.style.position;this.previousZ=host.style.zIndex;
  if(getComputedStyle(host).position==='static')host.style.position='relative';if(getComputedStyle(host).zIndex==='auto')host.style.zIndex='0';
  this.canvas.className='softglass-layer';this.canvas.setAttribute('aria-hidden','true');host.prepend(this.canvas);host.classList.add('softglass-host');
  try{this.init()}catch(e){host.dataset.softglassError=String(e);host.dataset.softglass='fallback';}
  this.canvas.addEventListener('webglcontextlost',this.lost);this.observer=new ResizeObserver(this.schedule);this.observer.observe(host);
  window.addEventListener('softglass-wallpaper',this.schedule);window.addEventListener('resize',this.schedule);window.addEventListener('scroll',this.schedule,{passive:true,capture:true});this.reduced.addEventListener('change',this.schedule);this.forced.addEventListener('change',this.schedule);if(options.workspace)window.addEventListener('transitionend',this.schedule,true);this.schedule();
 }
 private lost=(e:Event)=>{e.preventDefault();this.gl=null;this.canvas.style.display='none';this.host.dataset.softglass='fallback';};
 private init(){
  const gl=this.canvas.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:false});if(!gl)throw Error('WebGL unavailable');this.gl=gl;
  const compile=(type:number,source:string)=>{const s=gl.createShader(type)!;gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){const error=gl.getShaderInfoLog(s);gl.deleteShader(s);throw Error(error||'Shader compile failed')}return s;};
  const v=compile(gl.VERTEX_SHADER,'attribute vec2 aPosition;void main(){gl_Position=vec4(aPosition,0.0,1.0);}'),f=compile(gl.FRAGMENT_SHADER,fragment);const p=gl.createProgram()!;this.program=p;gl.attachShader(p,v);gl.attachShader(p,f);gl.linkProgram(p);gl.deleteShader(v);gl.deleteShader(f);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p)||'Link failed');
  this.buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,this.buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);gl.useProgram(p);const a=gl.getAttribLocation(p,'aPosition');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);
  for(let i=0;i<3;i++){const t=gl.createTexture()!;this.textures.push(t);gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);}
 }
 set(options:Options){this.options=options;this.schedule()}
 private schedule=()=>{if(!this.stopped&&!this.frame)this.frame=requestAnimationFrame(()=>{this.frame=0;this.render()})};
 private render(){
  const gl=this.gl,p=this.program;if(!gl||!p)return;
  const mode = this.reduced.matches ? 'NONE' : this.options.mode ?? 'SOFT'
  const workspace = this.options.workspace
  if (this.forced.matches || (workspace && mode === 'NONE')) {
    this.canvas.style.display = 'none'
    this.host.dataset.softglass = 'solid'
    return
  }
  this.canvas.style.display = ''
  const rect = this.host.getBoundingClientRect()
  if (!rect.width || !rect.height) return

  const plane = workspace ? this.host.closest('.ka-shell')?.querySelector<HTMLElement>('[data-wallpaper-plane]') : null
  const planeRect = plane?.getBoundingClientRect()
  const width = plane?.clientWidth || innerWidth
  const height = plane?.clientHeight || innerHeight
  const scaleX = planeRect?.width ? planeRect.width / width : 1
  const scaleY = planeRect?.height ? planeRect.height / height : 1
  const w = workspace ? this.host.clientWidth : rect.width
  const h = workspace ? this.host.clientHeight : rect.height
  if (!w || !h) return
  const x = (rect.left - (planeRect?.left ?? 0)) / scaleX + (workspace ? this.host.clientLeft : 0)
  const y = (rect.top - (planeRect?.top ?? 0)) / scaleY + (workspace ? this.host.clientTop : 0)

  const dpr = Math.min(1.5, devicePixelRatio || 1)
  const pixelsWide = Math.max(1, Math.round(w * dpr))
  const pixelsTall = Math.max(1, Math.round(h * dpr))
  if (this.canvas.width !== pixelsWide) this.canvas.width = pixelsWide
  if (this.canvas.height !== pixelsTall) this.canvas.height = pixelsTall
  gl.viewport(0, 0, pixelsWide, pixelsTall)
  gl.useProgram(p)

  const dock = workspace === 'dock'
  const style: Style = workspace
    ? { ...defaults, edgeWidth: dock ? 10 : 16, reflectOffset: 30, reflectionStrength: .24, reflectionLighten: .13,
        colorPow: 1.08, glassColorMix: .02, innerBottom: .012, lightIntensity: .8, lightOppositeIntensity: .45,
        saturation: 1.02, brightness: .006, darker: .23, innerColorWhite: .07, innerColorMix: .13 }
    : { ...defaults, ...(tokens as Record<string, Partial<Style>>)[this.options.preset || 'Default'] }
  if (this.options.blur !== undefined) style.smallBlurRadius = this.options.blur * (dock ? .78 : 1)
  const levels = wallpaper(width, height, workspace ? false : this.options.diagnostic ?? scene.diagnostic, !!workspace)
  const base = levels[0]!
  const k = base.width / width
  const pair = levelPair(style.smallBlurRadius * k)
  const selected = [levels[pair.a]!, levels[pair.b]!, levels[6]!]
  if (selected.some((source, index) => source !== this.sources[index])) {
    selected.forEach((source, index) => {
      gl.activeTexture(gl.TEXTURE0 + index)
      gl.bindTexture(gl.TEXTURE_2D, this.textures[index]!)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source)
    })
    this.sources = selected
  }
  const uniform=(name:string,...v:number[])=>{const loc=gl.getUniformLocation(p,name);if(loc===null)return;if(v.length===1)gl.uniform1f(loc,v[0]!);if(v.length===2)gl.uniform2f(loc,v[0]!,v[1]!);if(v.length===3)gl.uniform3f(loc,v[0]!,v[1]!,v[2]!);if(v.length===4)gl.uniform4f(loc,v[0]!,v[1]!,v[2]!,v[3]!);};
  const soft = mode === 'SOFT'
  const corner = workspace ? getComputedStyle(this.host).borderTopLeftRadius : ''
  const radius = Math.max(0, Math.min(corner.endsWith('%') ? Math.min(w, h) / 2 :
    (parseFloat(corner) || this.options.radius || 28) - (workspace ? this.host.clientLeft : 0), w / 2, h / 2))
  uniform('uResolution',this.canvas.width,this.canvas.height);uniform('uDpr',dpr);uniform('uSize',w,h);uniform('uCornerRadii',radius,radius,radius,radius);uniform('uOrigin',x,y);uniform('uTexMap',k,base.height/height,0,0);uniform('uWallpaperBrightness',this.options.brightness??1);uniform('uContinuousCorner',workspace==='panel'&&CSS.supports('corner-shape','squircle')?1:0);uniform('uNone',mode==='NONE'?1:0);
  selected.forEach((source,i)=>{const suffix=['A','B','Coarse'][i];gl.uniform1i(gl.getUniformLocation(p,'uWallpaper'+suffix),i);uniform('uTexSize'+suffix,source.width,source.height);uniform('uLevelScale'+suffix,source.width/base.width)});uniform('uBlendT',pair.t);
  // GlassFill.kt: ThemeFill dark uses #181818 / .45; CustomizeFill dark uses .55 and clamps saturation.
  const fill=workspace?undefined:this.options.fill;const hex=(fill||'#181818').replace('#','');const rgb=[0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)/255);const tintOn=!!fill;
  const mapping:Record<string,number>={uEdgePx:style.edgeWidth,uEdgePow:style.edgePow,uInvEdgePow:1/style.edgePow,uThicknessPx:soft?style.thickness:0,uReflectOffsetPx:soft?style.reflectOffset:0,uIOR:style.refractIOR,uReflStrength:soft?style.reflectionStrength:0,uReflLighten:soft?style.reflectionLighten:0,uColorPow:style.colorPow,uAlpha:dock?.72:1,uHit:0,uInnerBottom:style.innerBottom,uEdgeHighlight:soft?1:0,uLightFalloff:1,uAngleK:.5/Math.sqrt(1-Math.cos((this.options.preset&&this.options.preset!=='Default'?1.4:1)*Math.PI*.5)),uLightIntensity:style.lightIntensity,uLightOpposite:style.lightOppositeIntensity,uUnshade:workspace?(dock?.08:.055):tintOn?.55:0,uUsePowGate:1,uDebug:0,uNmlZAAThreshold:smooth5Vertical(3/style.edgeWidth),uDarker:style.darker,uLuminanceAmount:.15,uSaturation:tintOn?Math.min(2,style.saturation):style.saturation,uBrightness:style.brightness,uBgSat:style.bgColorSaturation,uBgBri:0,uInnerWhite:style.innerColorWhite,uInnerMix:style.innerColorMix,uBurn:style.burn,uLiquid:workspace&&soft?1:0,uLiquidHeightPx:dock?9:5,uLiquidAmountPx:dock?34:25,uLiquidDepth:1,uLiquidDispersion:0,uLiquidInnerX:.564};
  Object.entries(mapping).forEach(([name,value])=>uniform(name,value));uniform('uGlassColor',...(tintOn?rgb:[1,1,1]),style.glassColorMix);uniform('uDarkerColor',...(workspace?[.16,.16,.16]:[.07874,.02848,.09278]));uniform('uDarkerRange',workspace?.40:.6,workspace?.88:1);uniform('uLuminance',0,2,.5,.8);uniform('uLightDir',...(this.options.preset&&this.options.preset!=='Default'?[-.4,.6,-.8]:[-.42,.74,-1.15]));
  gl.drawArrays(gl.TRIANGLE_STRIP,0,4);this.host.dataset.softglass='webgl';this.host.dataset.softglassMode=mode;
 }
 destroy(){this.stopped=true;cancelAnimationFrame(this.frame);this.observer.disconnect();window.removeEventListener('softglass-wallpaper',this.schedule);window.removeEventListener('resize',this.schedule);window.removeEventListener('scroll',this.schedule,true);window.removeEventListener('transitionend',this.schedule,true);this.reduced.removeEventListener('change',this.schedule);this.forced.removeEventListener('change',this.schedule);this.canvas.removeEventListener('webglcontextlost',this.lost);const gl=this.gl;if(gl){this.textures.forEach(t=>gl.deleteTexture(t));gl.deleteBuffer(this.buffer);gl.deleteProgram(this.program);gl.getExtension('WEBGL_lose_context')?.loseContext()}this.canvas.remove();this.host.style.position=this.previousPosition;this.host.style.zIndex=this.previousZ;this.host.classList.remove('softglass-host');delete this.host.dataset.softglass;}
}
