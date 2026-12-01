import { describe, expect, it } from 'vitest'
import { weekday, observationText, profileOption } from '../src/preview/commuteProfile'
import type { TrafficData } from '../src/types/traffic'
const row = (date: string, speed: number | null, congestion: number | null = 3): TrafficData['series']['items'][number] => ({ bucket: date + 'T00:00:00Z', metrics: { sampleCount: speed === null ? 0 : 4, avgSpeedKmh: speed, congestionIndex: congestion, dataAsOf: speed === null ? null : date + 'T18:00:00Z' } })
describe('C commute observation semantics', () => {
  it('marks weekends by UTC calendar, including timezone offsets', () => {
    expect(weekday('2026-10-17T00:00:00Z')).toEqual({ label: '周六', weekend: true })
    expect(weekday('2026-10-18T00:00:00Z')).toEqual({ label: '周日', weekend: true })
    expect(weekday('2026-10-19T01:00:00+08:00').weekend).toBe(true)
    expect(weekday('2026-10-16T00:00:00Z').weekend).toBe(false)
  })
  it('describes the actual highest-speed day and its own congestion, not another day', () => {
    expect(observationText([row('2026-10-17', 52.11, 3.2225), row('2026-10-18', 52.41, 3.1475)])).toBe('10/18 日均速度 52.41 km/h，为本窗口最高；当日拥堵指数 3.15 / 10。')
  })
  it('reports ties without claiming a unique best day or inventing a congestion value', () => {
    expect(observationText([row('2026-10-17', 50, 3), row('2026-10-18', 50, 4)])).toBe('10/17、10/18日均速度并列最高，为 50.00 km/h。')
  })
  it('does not turn missing observations into zeros or false conclusions', () => {
    expect(observationText([row('2026-10-17', null, null)])).toContain('没有可用于比较')
    const option = profileOption([row('2026-10-17', null, null)])
    expect(option.series[0]!.data).toEqual([null])
    expect(option.series[0]).toHaveProperty('connectNulls', false)
  })
  it('keeps zero-based independent axes and full congestion scale when speed is high', () => {
    const option = profileOption([row('2026-10-17', 126)])
    expect(option.yAxis[0]).toMatchObject({ min: 0, max: 130 })
    expect(option.yAxis[1]).toMatchObject({ min: 0, max: 10 })
    expect(option.xAxis[0]!.data).toEqual(option.xAxis[1]!.data)
  })
  it('keeps separate hourly buckets, UTC weekend bands and accurate hourly wording', () => {
    const first={...row('2026-10-17', 40, 5),bucket:'2026-10-17T08:00:00Z'}
    const last={...row('2026-10-17', 50, 3),bucket:'2026-10-17T09:00:00Z'}
    const option=profileOption([first,last],'hour')
    expect(option.xAxis[0]!.data).toEqual(['2026-10-17T08:00','2026-10-17T09:00'])
    expect(option.series[1]!.markArea?.data).toHaveLength(2)
    expect(observationText([first,last],'hour')).toContain('10/17 09:00 时段平均速度 50.00')
    expect(observationText([first,last],'hour')).not.toContain('日均')
  })

})
