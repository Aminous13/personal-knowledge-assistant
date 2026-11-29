import { describe, expect, it } from 'vitest'
import { findCitations, sourceChunks, type Source } from '../src/knowledge'
import { applyProposals, type Proposal } from '../src/domain'

const sources: Source[] = [
  { id: 'notes', title: '读书记录', kind: 'MD', category: '阅读', body: '先略读章节。\n\n再查找论据。', updated: 1 },
  { id: 'lab', title: '实验安全', kind: 'TXT', category: '实验', body: '先检查实验室电源。', updated: 2 },
]

describe('knowledge citations', () => {
  it('keeps C++ distinct from C and SVG path commands', () => {
    const documents: Source[] = [
      {...sources[0], id:'svg', body:'```svg\n<svg><path d="c 1 2 3 4 5 6" /></svg>\n```'},
      {...sources[0], id:'c', body:'C uses pointers to access memory.'},
      {...sources[0], id:'cpp', body:'C++ supports for, while and do-while.'},
    ]
    expect(findCitations('c++有那几个循环种类', documents).map(hit=>hit.sourceId)).toEqual(['cpp'])
  })
  it('retrieves the supplied Chinese loop explanation without dropping its answer', () => {
    const excerpt='是的，这三种基本循环是 for、while 和 do-while。while 每轮先判断条件，条件一开始不满足时循环体一次也不执行；do-while 先执行一轮再判断条件，循环体最少执行 1 次；for 初始化后先判断条件，条件一开始不满足时循环体也可能一次不执行。'
    expect(findCitations('c++有那几个循环种类',[{...sources[0],body:excerpt}])[0]?.excerpt).toBe(excerpt)
  })
  it('keeps PDF page numbers across blank pages and long page chunks', () => {
    const pdf: Source = { ...sources[0], kind: 'PDF', body: '正文', pdfPages: ['', '校准请使用参考砝码。', '', '电源检查。'.repeat(100)] }
    expect(findCitations('砝码', [pdf])[0]).toMatchObject({page:2,paragraph:1,excerpt:'校准请使用参考砝码。'})
    const chunks = sourceChunks(pdf)
    expect(chunks.slice(1).every(chunk => chunk.page === 4)).toBe(true)
    expect(chunks.every((chunk, i) => chunk.paragraph === i + 1)).toBe(true)
  })
  it('returns short Chinese matches at their original paragraph number', () => {
    expect(findCitations('论据', sources)).toEqual([
      { sourceId: 'notes', title: '读书记录', paragraph: 2, excerpt: '再查找论据。' },
    ])
  })

  it('keeps results inside the selected source', () => {
    expect(findCitations('电源', sources, 'notes')).toEqual([])
    expect(findCitations('木星', sources)).toEqual([])
  })

  it('searches normalized whole words without matching the middle of another word', () => {
    const reports: Source[] = [
      { ...sources[0], title: 'Statistics', body: 'Risk assessment for new assets.' },
      { ...sources[1], title: 'Art', body: 'Art history starts here.' },
    ]
    expect(findCitations('ＡＲＴ', reports).map(hit => hit.sourceId)).toEqual(['lab'])
    expect(findCitations('art', reports, 'notes')).toEqual([])
  })

  it('prefers the paragraph with the evidence over a title-only match', () => {
    const document = { ...sources[0], title: '设备校准', body: '本章介绍实验流程。\n\n用参考砝码完成校准。' }
    expect(findCitations('如何校准？', [document]).map(hit => hit.paragraph)).toEqual([2])
  })
})

it('keeps a knowledge proposal linked to its selected goal and sources', () => {
  const proposal: Proposal = {
    id: 'source-plan', type: '新建', title: '检查电源', date: '2026-11-21',
    goalId: 'my-goal', sourceIds: ['lab'], hours: 0.5,
    reason: '实验安全', decision: 'accepted', applied: false,
  }
  expect(applyProposals([], [proposal])[0]).toMatchObject({ goalId: 'my-goal', sourceIds: ['lab'] })
})

