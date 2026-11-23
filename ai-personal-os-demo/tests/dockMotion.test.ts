import { describe, expect, it } from 'vitest'
import { releaseTab, springPosition, tabPosition } from '../src/dockMotion'

describe('dock motion', () => {
  it('resists both edges while leaving movement between tabs linear', () => {
    expect(tabPosition(.42, 1)).toBe(.42)
    expect(tabPosition(-.5, 1)).toBeGreaterThan(-.12)
    expect(tabPosition(5, 1)).toBe(1.12)
  })

  it('uses release direction and snaps back at an edge', () => {
    expect(releaseTab(.40, .80, 1)).toBe(1)
    expect(releaseTab(.57, -1, 1)).toBe(0)
    expect(releaseTab(-.02, 12, 1)).toBe(0)
  })

  it('settles to the tab without overshooting', () => {
    const early = springPosition(.36, 1, 20, .07, 300)
    expect(early).toBeGreaterThan(.36)
    expect(early).toBeLessThan(1)
    expect(springPosition(.36, 1, 20, .65, 300)).toBeCloseTo(1, 3)
  })
})

