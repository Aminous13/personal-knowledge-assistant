import {afterEach,beforeEach,expect,it,vi} from 'vitest'
let values:Map<string,string>
beforeEach(()=>{vi.resetModules();values=new Map();vi.stubGlobal('localStorage',{getItem:(key:string)=>values.get(key)??null,setItem:(key:string,value:string)=>values.set(key,value)})})
afterEach(()=>vi.unstubAllGlobals())
it('retains glass for an existing appearance without a theme',async()=>{
  values.set('personal-os-appearance-v1',JSON.stringify({material:'soft',blur:26,brightness:82,progressive:true}))
  const {appearance}=await import('../src/appearance');expect(appearance.theme).toBe('glass')
})
it('persists the chosen reference theme across reopening',async()=>{
  const module=await import('../src/appearance');expect(module.appearance.theme).toBe('paper')
  expect(module.applyAppearance({...module.appearance,theme:'bold'})).toBe(true)
  vi.resetModules();const reopened=await import('../src/appearance');expect(reopened.appearance.theme).toBe('bold')
})
it('preview cancellation restores the saved theme without writing the draft',async()=>{
  const {appearance,appearanceDraft,visibleAppearance,applyAppearance}=await import('../src/appearance')
  applyAppearance({...appearance,theme:'paper'});const saved=values.get('personal-os-appearance-v1')
  appearanceDraft.value={...appearance,theme:'bold'};expect(visibleAppearance.value.theme).toBe('bold')
  appearanceDraft.value=null;expect(visibleAppearance.value.theme).toBe('paper');expect(values.get('personal-os-appearance-v1')).toBe(saved)
})
