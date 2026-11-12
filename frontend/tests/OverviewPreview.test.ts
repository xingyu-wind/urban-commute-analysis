import { mount, flushPromises } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import OverviewPreview from '../src/preview/OverviewPreview.vue'
import cityFixture from '../../contracts/examples/cities-success.json'
import availability from '../../contracts/examples/traffic-availability.json'
import summary from '../../contracts/examples/traffic-summary.json'
import series from '../../contracts/examples/traffic-series.json'
vi.mock('../src/components/TrafficChart.vue', () => ({ default: { template: '<div class="test-chart" />' } }))
const wrappers: ReturnType<typeof mount>[] = []
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
function response(path: string) {
  if (path === '/api/v1/cities') return json({ ...cityFixture, data: [{ id: 's4-demo-city', name: '合成测试城' }] })
  if (path.includes('/availability?')) return json(availability)
  const query = new URL(path, 'http://localhost').searchParams
  const data = structuredClone(path.includes('/summary?') ? summary : series)
  Object.assign(data.data.window, { from: query.get('from'), to: query.get('to') })
  return json(data)
}
function start() { const w = mount(OverviewPreview, { props: { direction: 'a' } }); wrappers.push(w); return w }
afterEach(() => { wrappers.splice(0).forEach(w => w.unmount()); vi.unstubAllGlobals(); history.replaceState(null, '', '/') })
describe('overview shared query lifecycle', () => {
  it('switches visual direction without refetching or resetting filters', async () => {
    const fetch = vi.fn(async (path: string) => response(path)); vi.stubGlobal('fetch', fetch)
    const w = start(); await flushPromises(); const count = fetch.mock.calls.length
    await w.setProps({ direction: 'b' }); await flushPromises()
    expect(fetch).toHaveBeenCalledTimes(count)
    expect(w.get('[data-testid="metric-speed"]').text()).toBe('36.00')
    expect(w.get('[aria-label="起始日期"]').element).toHaveProperty('value', '2026-10-15')
  })
  it('does not let a late old query overwrite the new date window', async () => {
    let finishOld: (v: Response) => void = () => {}
    const fetch = vi.fn(async (path: string) => response(path)); vi.stubGlobal('fetch', fetch)
    const w = start(); await flushPromises()
    fetch.mockImplementation(path => path.includes('/summary?') && path.includes('2026-10-14') ? new Promise(resolve => { finishOld = resolve }) : Promise.resolve(response(path)))
    await w.get('[aria-label="起始日期"]').setValue('2026-10-14')
    expect(w.find('[data-testid="metric-speed"]').exists()).toBe(false)
    await w.get('[aria-label="起始日期"]').setValue('2026-10-13'); await flushPromises()
    expect(w.get('[data-testid="metric-speed"]').text()).toBe('36.00')
    const old = structuredClone(summary); old.data.window.from = '2026-10-14T00:00:00Z'; old.data.metrics.avgSpeedKmh = 99
    finishOld(json(old)); await flushPromises()
    expect(w.get('[data-testid="metric-speed"]').text()).toBe('36.00')
    expect(w.text()).toContain('2026-10-13 至')
  })
  it('clears all old metrics if just the series request fails', async () => {
    const fetch = vi.fn(async (path: string) => response(path)); vi.stubGlobal('fetch', fetch)
    const w = start(); await flushPromises()
    fetch.mockImplementation(async path => path.includes('/series?') ? json({}, 503) : response(path))
    await w.get('[aria-label="起始日期"]').setValue('2026-10-14'); await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('HTTP 503')
    expect(w.find('[data-testid="metric-speed"]').exists()).toBe(false)
    expect(w.find('.test-chart').exists()).toBe(false)
  })
  it('treats unavailable metadata as a retryable failure, not zero observations', async () => {
    vi.stubGlobal('fetch', vi.fn(async (path: string) => path.includes('/availability?') ? json({}, 503) : response(path)))
    const w = start(); await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('HTTP 503')
    expect(w.text()).not.toContain('区域：暂无观测')
  })
  it('distinguishes empty catalog from loading and enables recovery', async () => {
    const fetch = vi.fn(async () => json({ ...cityFixture, data: [] })); vi.stubGlobal('fetch', fetch)
    const w = start(); await flushPromises()
    expect(w.text()).toContain('暂无可分析的数据集')
    expect(w.get('[aria-label="城市选择"]').attributes('disabled')).toBeDefined()
    expect(w.get('.refresh-button').attributes('disabled')).toBeUndefined()
  })
  it('explains the backend daily window limit without sending invalid traffic requests', async () => {
    const fetch = vi.fn(async (path: string) => response(path)); vi.stubGlobal('fetch', fetch)
    const w = start(); await flushPromises(); const count = fetch.mock.calls.length
    await w.get('[aria-label="结束日期"]').setValue('2030-01-01'); await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('366 天')
    expect(fetch).toHaveBeenCalledTimes(count)
    expect(w.find('[data-testid="metric-speed"]').exists()).toBe(false)
  })
  it('explains a registered dataset with no observations without calling it an invalid date', async () => {
    const empty = structuredClone(availability)
    Object.values(empty.data.datasets[0]!.levels).forEach(r => Object.assign(r, { sampleCount: 0, firstObservedAt: null, lastObservedAt: null }))
    const fetch = vi.fn(async (path: string) => path.includes('/availability?') ? json(empty) : response(path)); vi.stubGlobal('fetch', fetch)
    const w = start(); await flushPromises()
    expect(w.text()).toContain('该数据集暂无可用观测范围')
    expect(w.find('[role="alert"]').exists()).toBe(false)
    expect(fetch.mock.calls.some(([path]) => path.includes('/summary?'))).toBe(false)
  })
})
