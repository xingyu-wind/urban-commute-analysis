import type { TrafficData } from '../types/traffic'
type Rows = TrafficData['series']['items']
export const number = (value: number | null | undefined) => value == null ? '—' : value.toFixed(2)
export function weekday(bucket: string) {
  const day = new Date(bucket).getUTCDay()
  return { label: `周${'日一二三四五六'[day]}`, weekend: day === 0 || day === 6 }
}
export function observationText(rows: Rows, granularity = 'day'): string {
  const valid = rows.filter(row => row.metrics.sampleCount > 0 && row.metrics.avgSpeedKmh !== null)
  if (!valid.length) return '当前窗口没有可用于比较的城市级速度观测。'
  const maximum = Math.max(...valid.map(row => row.metrics.avgSpeedKmh!))
  const peaks = valid.filter(row => row.metrics.avgSpeedKmh === maximum)
  const hourly = granularity === 'hour'
  const dates = peaks.slice(0, 3).map(row => row.bucket.slice(5, hourly ? 16 : 10).replace('-', '/').replace('T', ' ')).join('、')
  const dateText = peaks.length > 3 ? `${dates}等${peaks.length}${hourly ? '个时段' : '日'}` : dates
  if (peaks.length === 1) {
    const peak = peaks[0]!
    return `${dateText} ${hourly ? '时段平均速度' : '日均速度'} ${number(maximum)} km/h，为本窗口最高；${hourly ? '该时段' : '当日'}拥堵指数 ${number(peak.metrics.congestionIndex)} / 10。`
  }
  return `${dateText}${hourly ? '时段平均速度' : '日均速度'}并列最高，为 ${number(maximum)} km/h。`
}
export function profileOption(rows: Rows, granularity = 'day') {
  const dates = rows.map(row => row.bucket.slice(0, granularity === 'hour' ? 16 : 10))
  const weekends = rows.filter(row => weekday(row.bucket).weekend).map(row => [
    { xAxis: row.bucket.slice(0, granularity === 'hour' ? 16 : 10) }, { xAxis: row.bucket.slice(0, granularity === 'hour' ? 16 : 10) },
  ])
  const fontFamily = 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif'
  const y = { type: 'value', min: 0, splitNumber: 2, axisLabel: { fontSize: 14, color: '#53696d' }, nameTextStyle: { fontFamily, fontSize: 14, color: '#20383e', align: 'left' }, nameGap: 18, splitLine: { lineStyle: { color: '#e3eae7', type: 'dashed' } } }
  const x = { type: 'category', data: dates, boundaryGap: true, axisTick: { show: false }, axisLine: { lineStyle: { color: '#b8cbc6' } } }
  // Keep independent option objects: ECharts normalizes mark areas per coordinate system.
  const band = () => ({ silent: true, itemStyle: { color: '#e6f1ec' }, data: weekends.map(pair => pair.map(value => ({ ...value }))) })
  return {
    animation: false, textStyle: { fontFamily }, aria: { enabled: true },
    tooltip: { trigger: 'axis', renderMode: 'richText', confine: true, textStyle: { fontSize: 15 }, valueFormatter: (v: unknown) => v == null ? '无观测' : number(Number(v)) },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [{ left: 65, right: 25, top: '12%', height: '28%' }, { left: 65, right: 25, top: '61%', height: '25%' }],
    xAxis: [{ ...x, gridIndex: 0, axisLabel: { show: false }, axisLine: { show: false } }, { ...x, gridIndex: 1, axisLabel: { interval: rows.length <= 14 ? 0 : 'auto', margin: 14, fontSize: 14, lineHeight: 22, color: '#53696d', formatter: (v: string) => `${v.slice(5).replace('-', '/').replace('T', ' ')}\n${weekday(granularity === 'hour' ? v + ':00Z' : v + 'T00:00:00Z').label}`, rich: {} } }],
    yAxis: [{ ...y, gridIndex: 0, name: '平均速度  km/h', max: Math.max(60, Math.ceil(Math.max(0, ...rows.map(row => row.metrics.avgSpeedKmh ?? 0)) / 10) * 10) }, { ...y, gridIndex: 1, name: '拥堵指数  / 10', max: 10 }],
    series: [
      { name: '平均速度 km/h', type: 'line', xAxisIndex: 0, yAxisIndex: 0, connectNulls: false, symbol: 'circle', symbolSize: 8, itemStyle: { color: '#176b6b' }, lineStyle: { width: 3 }, label: { show: rows.length <= 14, position: 'top', distance: 12, fontSize: 15, fontWeight: 600, color: '#176b6b', formatter: (p: { value: unknown }) => number(p.value == null ? null : Number(p.value)) }, data: rows.map(row => row.metrics.avgSpeedKmh) },
      { name: '拥堵指数 / 10', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, barMaxWidth: 34, itemStyle: { color: '#b16d37', borderRadius: [3, 3, 0, 0] }, label: { show: rows.length <= 14, position: 'top', distance: 7, fontSize: 15, color: '#845125', formatter: (p: { value: unknown }) => number(p.value == null ? null : Number(p.value)) }, markArea: band(), data: rows.map(row => row.metrics.congestionIndex) },
      // A data-free bar carrier gives category-band boundaries to the calendar annotation.
      // Line mark areas collapse when both endpoints reference the same category.
      { name: '周末日历底色', type: 'bar', xAxisIndex: 0, yAxisIndex: 0, silent: true, tooltip: { show: false }, data: [], markArea: band() },
    ],
  }
}
