import {afterEach,expect,it,vi} from 'vitest'
afterEach(()=>vi.unstubAllGlobals())
it('updates and clears channels independently, omits blank replacement keys, and never writes keys to browser storage',async()=>{
  vi.resetModules()
  const commands:any[]=[],keys:Record<string,string>={}
  const models:Record<string,string>={embedding:'text-embedding-v4',answer:'qwen3.7-plus'}
  const status=()=>Object.fromEntries(['embedding','answer'].map(channel=>[channel,{model:models[channel],source:keys[channel]?'saved':'missing'}]))
  const host:any={PersonalOsHost:{requestKnowledge:(id:string,raw:string)=>{
    const command=JSON.parse(raw);commands.push(command);const {channel,model,key}=command.body
    if(command.operation==='save'){models[channel]=model;if(key)keys[channel]=key}
    if(command.operation==='clear')delete keys[channel]
    queueMicrotask(()=>host.__personalOsKnowledgeReply(id,JSON.stringify({status:200,body:JSON.stringify(status())})))
  }}}
  const write=vi.fn();vi.stubGlobal('localStorage',{setItem:write});vi.stubGlobal('window',host)
  const api=await import('../src/knowledgeModel')
  expect(api.channelModels.answer).toContain('qwen3.8-flash')
  expect(api.channelModels.planning).toContain('qwen3.8-flash')
  expect(api.channelModels.embedding).not.toContain('qwen3.8-flash')
  await api.readModelStatus()
  await api.updateModel('embedding','text-embedding-v4','test-vector-key')
  await api.updateModel('answer','qwen3.7-plus','test-answer-key')
  await api.updateModel('answer','qwen3.7-max')
  expect(commands.at(-1).body).not.toHaveProperty('key')
  await api.updateModel('embedding')
  expect(api.modelStatus.value).toMatchObject({embedding:{source:'missing'},answer:{source:'saved',model:'qwen3.7-max'}})
  expect(keys.answer).toBe('test-answer-key');expect(write).not.toHaveBeenCalled()
})
