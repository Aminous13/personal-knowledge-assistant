import { afterEach, describe, expect, it, vi } from 'vitest'
import { SurfaceAnimator } from '../src/surfaceMotion'
afterEach(()=>vi.unstubAllGlobals())
function fixture() {
  vi.stubGlobal('matchMedia',()=>({matches:false}))
  vi.stubGlobal('getComputedStyle',()=>({borderRadius:'17px',opacity:'.4',transform:'none'}))
  let frame={left:20,top:30,width:100,height:120}
  const animations:any[]=[]
  const element={getBoundingClientRect:()=>frame,animate:(frames:any,options:any)=>{
    let finish!:()=>void
    const animation={playState:'running',finished:new Promise<void>(resolve=>finish=resolve),cancel:vi.fn(),frames,options,finish:()=>finish()}
    animations.push(animation);return animation
  }} as unknown as HTMLElement
  return {animator:new SurfaceAnimator(element),animations,setFrame:(value:typeof frame)=>frame=value}
}
describe('shared surface lifecycle',()=>{
  const compact={left:'0px',top:'0px',width:'44px',height:'44px'},full={left:'80px',top:'80px',width:'400px',height:'600px'}
  it('continues a cancelled opening from its visible rectangle and ignores its stale completion',async()=>{
    const {animator,animations,setFrame}=fixture();const opened=vi.fn(),closed=vi.fn()
    animator.play(compact,full,true,[],opened)
    setFrame({left:12,top:18,width:180,height:240});animator.cancel()
    animator.play(compact,full,false,[],closed)
    expect(animations[1].frames[0]).toMatchObject({left:'12px',top:'18px',width:'180px',height:'240px'})
    animations[0].finish();await Promise.resolve();expect(opened).not.toHaveBeenCalled()
    animations[1].finish();await Promise.resolve();expect(closed).toHaveBeenCalledTimes(1)
  })
  it('retains the closing endpoint until its owner removes the panel',async()=>{
    const {animator,animations}=fixture();const done=vi.fn()
    animator.play(compact,full,false,[],done,true);animations[0].finish();await Promise.resolve()
    expect(done).toHaveBeenCalledOnce();expect(animations[0].cancel).not.toHaveBeenCalled()
    animator.reset();expect(animations[0].cancel).toHaveBeenCalledOnce()
  })
  it('reduced motion skips animation and resolves the lifecycle immediately',()=>{
    const {animator,animations}=fixture();vi.stubGlobal('matchMedia',()=>({matches:true}));const done=vi.fn()
    animator.play(compact,full,true,[],done);expect(animations).toHaveLength(0);expect(done).toHaveBeenCalledOnce()
  })
  it('settles an active transition when reduced motion changes and removes its listener',async()=>{
    const {animator,animations}=fixture();let listener:()=>void=()=>{}
    const preference={matches:false,addEventListener:vi.fn((_:string,callback:()=>void)=>listener=callback),removeEventListener:vi.fn()}
    vi.stubGlobal('matchMedia',()=>preference);const done=vi.fn()
    animator.play(compact,full,true,[],done);preference.matches=true;listener()
    expect(done).toHaveBeenCalledOnce();expect(preference.removeEventListener).toHaveBeenCalledOnce()
    animations[0].finish();await Promise.resolve();expect(done).toHaveBeenCalledOnce()
  })
})
