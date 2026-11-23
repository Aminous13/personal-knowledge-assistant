import { describe, expect, it } from 'vitest'
import { findCitations, type Source } from '../src/knowledge'
import { applyProposals, type Proposal } from '../src/domain'

const sources: Source[] = [
  { id: 'notes', title: '读书记录', kind: 'MD', category: '阅读', body: '先略读章节。\n\n再查找论据。', updated: 1 },
  { id: 'lab', title: '实验安全', kind: 'TXT', category: '实验', body: '先检查实验室电源。', updated: 2 },
]

describe('knowledge citations', () => {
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

