import {afterEach,expect,it,vi} from 'vitest'

afterEach(()=>vi.unstubAllGlobals())
it('sends the retrieved loop explanation unchanged, preserves citation IDs and distinguishes an empty model answer',async()=>{
  vi.resetModules()
  const question='c++有那几个循环种类'
  const excerpt='三种基本循环是 for、while 和 do-while。while 每轮先判断条件；do-while 先执行再判断，至少执行一次。'
  const commands:any[]=[]
  const blocks=[{text:'C++ 有 for、while 和 do-while 三种基本循环。',citations:[1]}]
  let empty=false
  const host:any={PersonalOsHost:{requestKnowledge:(id:string,raw:string)=>{
    commands.push(JSON.parse(raw))
    queueMicrotask(()=>host.__personalOsKnowledgeReply(id,JSON.stringify({status:200,body:JSON.stringify({blocks:empty?[]:blocks})})))
  }}}
  vi.stubGlobal('window',host)
  const {askModel}=await import('../src/knowledgeModel')
  const citations=[{sourceId:'cpp',title:'C++ 循环',paragraph:7,excerpt}]
  expect(await askModel(question,citations)).toEqual(blocks)
  expect(commands[0]).toEqual({operation:'answer',body:{question,passages:[{title:'C++ 循环',excerpt}]}})
  empty=true
  expect(await askModel(question,citations)).toEqual([])
})
