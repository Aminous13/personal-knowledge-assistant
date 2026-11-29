export const surfaceMotion = {
  open: { duration: 320, easing: 'cubic-bezier(.2,.75,.25,1)' },
  close: { duration: 230, easing: 'cubic-bezier(.36,.18,.3,.85)' },
  content: { open: { duration: 180, delay: 100 }, close: { duration: 90, delay: 0 } },
  radius: '20px',
} as const
export interface SurfaceRect { left: number; top: number; width: number; height: number }
export function rectangleFrame(rect: SurfaceRect, borderRadius: string) {
  return { left: rect.left + 'px', top: rect.top + 'px', width: rect.width + 'px', height: rect.height + 'px', borderRadius }
}
export function installMotionVariables(style: CSSStyleDeclaration) {
  for (const [name,value] of Object.entries({
    '--ui-open': surfaceMotion.open.duration+'ms', '--ui-close': surfaceMotion.close.duration+'ms',
    '--ui-ease':surfaceMotion.open.easing, '--ui-return':surfaceMotion.close.easing,
    '--ui-content-open':surfaceMotion.content.open.duration+'ms', '--ui-content-close':surfaceMotion.content.close.duration+'ms',
    '--secondary-radius':surfaceMotion.radius,
  })) style.setProperty(name,value)
}

/** One owner for geometry, interruption snapshots and stale completion callbacks. */
export class SurfaceAnimator {
  private animation?: Animation
  private contents: Animation[] = []
  private interrupted?: Keyframe
  private contentFrames: Keyframe[] = []
  private contentElements: HTMLElement[] = []
  private preference?: MediaQueryList
  private onReduce?: () => void
  constructor(private element: HTMLElement, private snapshot?: () => Keyframe) {}
  cancel() {
    if (this.animation && this.animation.playState !== 'idle') {
      this.interrupted = this.snapshot?.() ?? rectangleFrame(this.element.getBoundingClientRect(), getComputedStyle(this.element).borderRadius)
      this.contentFrames=this.contentElements.map(content=>{const style=getComputedStyle(content);return {opacity:style.opacity,transform:style.transform}})
    }
    this.stop()
  }
  private stop() {
    if(this.onReduce)this.preference?.removeEventListener?.('change',this.onReduce)
    this.preference=undefined;this.onReduce=undefined
    this.animation?.cancel(); this.animation=undefined
    this.contents.forEach(animation=>animation.cancel()); this.contents=[]
  }
  reset() { this.interrupted=undefined; this.contentFrames=[]; this.contentElements=[]; this.stop() }
  play(compact: Keyframe, full: Keyframe, opening: boolean, contents: HTMLElement[], done: () => void, holdClose=false) {
    this.cancel()
    const reversing=Boolean(this.interrupted), contentFrames=this.contentFrames
    const from=this.interrupted ?? (opening ? compact : full)
    this.interrupted=undefined
    const phase=opening?'open':'close'
    const preference=matchMedia('(prefers-reduced-motion: reduce)')
    if (preference.matches) { this.reset(); done(); return }
    const active=this.element.animate([from,opening?full:compact],{...surfaceMotion[phase],fill:'both'})
    this.animation=active
    this.preference=preference
    this.onReduce=()=>{if(preference.matches && this.animation===active){done();if(this.animation===active)this.reset()}}
    preference.addEventListener?.('change',this.onReduce)
    this.contentElements=contents
    this.contents=contents.map((content,index)=>content.animate([
      contentFrames[index] ?? {opacity:opening?0:1,transform:opening?'translateY(-4px)':'translateY(0)'},
      {opacity:opening?1:0,transform:'translateY(0)'},
    ],{...surfaceMotion.content[phase],delay:reversing?0:surfaceMotion.content[phase].delay,fill:'both'}))
    active.finished.then(()=>{
      if(this.animation!==active)return
      done()
      if(this.animation===active && !(holdClose&&!opening))this.reset()
    }).catch(()=>{})
  }
}
