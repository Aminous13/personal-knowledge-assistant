// Adapted from SoftGlassBackdrop.kt and SoftGlassStyle.kt (Apache-2.0).
export function levelPair(radius:number,count=7){
 const last=count-1,r=Math.max(0,radius);
 if(count<=1||r<=1)return {a:0,b:0,t:0};
 if(r<3)return {a:0,b:1,t:r/3};
 const level=Math.min(last,Math.max(0,1+Math.log2(r/3))),a=Math.floor(level);
 return a>=last?{a:last,b:last,t:0}:{a,b:a+1,t:level-a};
}
export function smooth5Vertical(t:number){let u=Math.min(1,Math.max(0,.5+.5*t));return (u*u*u*(u*(u*6-15)+10)-.5)*2;}
export function distance(x:number,y:number,w:number,h:number,r:number){const qx=Math.abs(x)-w+r,qy=Math.abs(y)-h+r;return Math.hypot(Math.max(qx,0),Math.max(qy,0))+Math.min(Math.max(qx,qy),0)-r;}
export const defaults={edgeWidth:60,edgePow:4,thickness:96,reflectOffset:600,refractIOR:3,reflectionStrength:.8,reflectionLighten:1,colorPow:1.2,glassColorMix:.1,innerBottom:.05,lightIntensity:1.6,lightOppositeIntensity:.8,saturation:2,brightness:.08,darker:.08,innerColorWhite:.15,innerColorMix:.4,bgColorSaturation:0,burn:0,smallBlurRadius:32,bigBlurRadius:500};
export type Style=typeof defaults;
export type Mode='SOFT'|'FROSTED'|'NONE';
export interface Options{radius?:number;preset?:string;mode?:Mode;blur?:number;diagnostic?:boolean;fill?:string;workspace?:'panel'|'dock';brightness?:number}
