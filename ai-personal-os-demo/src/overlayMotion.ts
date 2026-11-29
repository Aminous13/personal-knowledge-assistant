import { onBeforeUnmount, onMounted } from 'vue'
import { rectangleFrame, SurfaceAnimator, type SurfaceRect } from './surfaceMotion'
type Origin = { element?: HTMLElement; rect: SurfaceRect; radius: string; time: number }
type SavedStyle = { element: HTMLElement; values: Map<string,string> }
type Entry = { origin: Origin; phase: string; motion: SurfaceAnimator; saved: SavedStyle[] }
const overlays='.n-modal.n-card,.n-dialog,.n-drawer,.n-base-select-menu,.n-popover'
const geometry=['position','left','top','right','bottom','width','height','margin','max-width','max-height']
export function useOverlayMotion() {
  const entries=new Map<HTMLElement,Entry>()
  let recent: Origin | undefined, observer: MutationObserver | undefined
  let layoutFrame=0
  function afterLayout(){if(!layoutFrame)layoutFrame=requestAnimationFrame(()=>{layoutFrame=0;scan()})}
  const reduced=matchMedia('(prefers-reduced-motion: reduce)')
  function remember(event: Event) {
    if(event instanceof KeyboardEvent && !['Enter',' ','ArrowDown','k','K'].includes(event.key))return
    const shortcut=event instanceof KeyboardEvent && (event.ctrlKey||event.metaKey) && event.key.toLowerCase()==='k'
    const element=shortcut?document.querySelector<HTMLElement>('.ka-search-trigger'):
      event.target instanceof Element?event.target.closest<HTMLElement>('button,a[href],[role=button],.n-base-selection,.n-select'):null
    if(!element)return
    const rect=element.getBoundingClientRect()
    if(rect.width&&rect.height)recent={element,rect,radius:getComputedStyle(element).borderRadius,time:performance.now()}
  }
  function save(entry: Entry,element: HTMLElement,keys: string[]) {
    entry.saved.push({element,values:new Map(keys.map(key=>[key,element.style.getPropertyValue(key)]))})
  }
  function restore(entry: Entry,reset=true) {
    if(reset)entry.motion.reset()
    entry.saved.forEach(({element,values})=>values.forEach((value,key)=>{
      if(value)element.style.setProperty(key,value);else element.style.removeProperty(key)
    }))
    entry.saved=[]
  }
  // Binders position dropdowns inside a transformed ancestor. Fixed coordinates
  // must be relative to that ancestor, rather than adding its viewport offset twice.
  function coordinateSpace(element: HTMLElement) {
    for(let parent=element.parentElement;parent&&parent!==document.body;parent=parent.parentElement) {
      const style=getComputedStyle(parent)
      if(style.transform!=='none'||style.perspective!=='none'||style.filter!=='none') {
        const rect=parent.getBoundingClientRect()
        const sx=parent.offsetWidth?rect.width/parent.offsetWidth:1,sy=parent.offsetHeight?rect.height/parent.offsetHeight:1
        return {left:rect.left+parent.clientLeft*sx,top:rect.top+parent.clientTop*sy,sx:sx||1,sy:sy||1}
      }
    }
    return {left:0,top:0,sx:1,sy:1}
  }
  function scan() {
    for(const [element,entry] of entries)if(!element.isConnected){restore(entry);entries.delete(element)}
    document.querySelectorAll<HTMLElement>(overlays).forEach(element=>{
      if(reduced.matches)return
      const phase=/(?:enter|appear)-active/.test(element.className)?'open':/leave-active/.test(element.className)?'close':''
      let entry=entries.get(element)
      if(!phase){if(entry){entry.phase='';if(getComputedStyle(element).display==='none')restore(entry)}return}
      if(entry?.phase===phase)return
      if(!entry&&phase!=='open')return
      element.dataset.originMotion='true'
      if(!entry){entry={origin:{rect:element.getBoundingClientRect(),radius:'22px',time:0},phase:'',motion:new SurfaceAnimator(element,()=>{
        const rect=element.getBoundingClientRect(),space=coordinateSpace(element)
        return rectangleFrame({left:(rect.left-space.left)/space.sx,top:(rect.top-space.top)/space.sy,width:rect.width/space.sx,height:rect.height/space.sy},getComputedStyle(element).borderRadius)
      }),saved:[]};entries.set(element,entry)}
      const reopening=phase==='open'&&entry.phase!=='close'
      entry.motion.cancel();restore(entry,false)
      const target=element.getBoundingClientRect()
      if(element.matches('.n-base-select-menu,.n-popover') && target.width<12){afterLayout();return}
      element.dataset.motionTargetWidth=String(target.width)
      if(reopening)entry.origin=recent&&performance.now()-recent.time<1600?recent:{rect:{left:target.left+target.width/2-22,top:target.top+target.height/2-22,width:44,height:44},radius:'22px',time:performance.now()}
      const source=entry.origin.element,visible=source?.isConnected?source.getBoundingClientRect():undefined
      const origin=visible?.width&&visible.height?visible:entry.origin.rect
      const space=coordinateSpace(element)
      const frame=(rect:SurfaceRect,radius:string)=>rectangleFrame({left:(rect.left-space.left)/space.sx,top:(rect.top-space.top)/space.sy,width:rect.width/space.sx,height:rect.height/space.sy},radius)
      const compact=frame(origin,entry.origin.radius),full=frame(target,getComputedStyle(element).borderRadius)
      const contents=Array.from(element.children).filter((child):child is HTMLElement=>child instanceof HTMLElement&&!child.classList.contains('softglass-layer'))
      // Freeze content layout while the glass rectangle changes size.
      for(const content of contents){const style=getComputedStyle(content);save(entry,content,['width','height']);content.style.width=style.width;content.style.height=style.height}
      save(entry,element,geometry)
      Object.assign(element.style,{position:'fixed',left:full.left,top:full.top,right:'auto',bottom:'auto',width:full.width,height:full.height,margin:'0',maxWidth:'none',maxHeight:'none'})
      entry.phase=phase
      const current=entry
      entry.motion.play(compact,full,phase==='open',contents,()=>{if(phase==='open')restore(current)},true)
    })
  }
  function reduce(){if(reduced.matches)entries.forEach((entry,element)=>{restore(entry);entry.phase='';delete element.dataset.originMotion})}
  function resize(){entries.forEach(entry=>restore(entry))}
  onMounted(()=>{
    document.addEventListener('click',remember,true);document.addEventListener('keydown',remember,true)
    window.addEventListener('resize',resize)
    reduced.addEventListener('change',reduce)
    observer=new MutationObserver(scan);observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['class']})
  })
  onBeforeUnmount(()=>{observer?.disconnect();cancelAnimationFrame(layoutFrame);document.removeEventListener('click',remember,true);document.removeEventListener('keydown',remember,true);window.removeEventListener('resize',resize);reduced.removeEventListener('change',reduce);entries.forEach(entry=>restore(entry));entries.clear()})
}
