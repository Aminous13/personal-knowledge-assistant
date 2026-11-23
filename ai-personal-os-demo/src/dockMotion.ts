const flingProjectionSeconds = 0.35
const velocityLimitPerTab = 3.2

export function tabPosition(raw: number, last: number) {
  const edge = Math.min(last, Math.max(0, raw))
  const over = raw - edge
  const travel = Math.min(1, Math.abs(over))
  return edge + Math.sign(over) * (1 - Math.pow(1 - travel, 3)) * .12
}

export function releaseTab(raw: number, velocity: number, last: number) {
  if (raw <= 0) return 0
  if (raw >= last) return last
  const anchor = Math.round(raw)
  const projection = Math.round(raw + velocity * flingProjectionSeconds)
  return Math.min(Math.min(last, anchor + 1), Math.max(Math.max(0, anchor - 1), projection))
}

export function springPosition(from: number, destination: number, velocity: number, seconds: number, stiffness: number) {
  const distance = from - destination
  const limit = Math.abs(distance) * velocityLimitPerTab
  const initialVelocity = Math.min(limit, Math.max(-limit, velocity))
  const frequency = Math.sqrt(stiffness)
  return destination + (distance + (initialVelocity + frequency * distance) * seconds) * Math.exp(-frequency * seconds)
}

