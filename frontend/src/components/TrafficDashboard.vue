<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { getTraffic } from '../api/traffic'
import { ApiClientError } from '../api/client'
import type { TrafficFilter, TrafficResponse } from '../types/traffic'
import TrafficChart from './TrafficChart.vue'
import { observationText, profileOption } from '../preview/commuteProfile'
import { validDates } from '../preview/useOverview'
import { recentWindow, type DatasetAvailability } from '../api/availability'

const props = defineProps<{ cityId: string; cityName: string; availability: DatasetAvailability; view: 'overview' | 'analysis' | 'screen'; dateWindow?: { from:string; to:string } }>()
const emit = defineEmits<{ prediction: []; windowChanged: [value: {from:string;to:string}] }>()
function datesChanged() { emit('windowChanged', {from:from.value,to:to.value}) }
const from = ref(''), to = ref(''), granularity = ref('day')
const windowAvailable = computed(() => recentWindow(props.availability))
const region = ref(''), search = ref(''), page = ref(1), pageSize = ref(10)
const summary = ref<TrafficResponse<'summary'> | null>(null)
const series = ref<TrafficResponse<'series'> | null>(null)
const regions = ref<TrafficResponse<'regions'> | null>(null)
const roads = ref<TrafficResponse<'roads'> | null>(null)
const busy = ref(false), error = ref('')
let version = 0
const number = (v: number | null | undefined) => v == null ? '—' : v.toFixed(2)
const metrics = computed(() => summary.value?.data.metrics)
const observedRegions = computed(() => regions.value?.data.items.filter(r => r.metrics.sampleCount > 0) ?? [])
const observedRoads = computed(() => {
  const items = roads.value?.data.items.filter(r => r.metrics.sampleCount > 0) ?? []
  return props.view === 'screen' ? items.slice(0, 5) : items
})
const points = computed(() => observedRegions.value.filter(r => r.coordinateSystem === 'WGS84' && r.latitude !== null && r.longitude !== null) ?? [])
const selectedRegion = computed(() => regions.value?.data.items.find(r => r.id === region.value))
const pageCount = computed(() => Math.max(1, Math.ceil((roads.value?.data.total ?? 0) / pageSize.value)))
const empty = computed(() => metrics.value?.sampleCount === 0)
const common = computed(() => ({ animation: false, backgroundColor: 'transparent', textStyle: { color: props.view === 'screen' ? '#acbfd5' : '#52657e', fontFamily: 'Microsoft YaHei, Segoe UI, sans-serif', fontSize: props.view === 'screen' ? 16 : 14 },
  tooltip: { trigger: 'axis', renderMode: 'richText', confine: true }, aria: { enabled: true },
  grid: { left: 48, right: 48, top: 45, bottom: 65 } }))
const axis = computed(() => ({ axisLabel: { color: props.view === 'screen' ? '#9bb1cd' : '#64748b', hideOverlap: true, fontSize: props.view === 'screen' ? 16 : 13 }, nameTextStyle: { color: props.view === 'screen' ? '#9bb1cd' : '#64748b' }, axisLine: { lineStyle: { color: '#c3cfde' } }, axisTick: { show: false }, splitLine: { lineStyle: { color: '#c3cfde44', type: 'dashed' } } }))
// MySQL coordinates have six decimals. Keep padded bounds at the same precision;
// binary tails such as 120.03999999999999 can violate ECharts' tick extent checks.
const coordinateBound = (value: number) => Number(value.toFixed(6))
const profile = computed(() => ({ ...profileOption(series.value?.data.items ?? [], granularity.value),
  grid: [{ left: 65, right: 25, top: '10%', height: '25%' }, { left: 65, right: 25, top: '55%', height: '23%' }],
  dataZoom: [{ type: 'inside', xAxisIndex: [0, 1] }, { type: 'slider', xAxisIndex: [0, 1], bottom: 0, height: 18 }],
}))
const observation = computed(() => observationText(series.value?.data.items ?? [], granularity.value))
const trendOption = computed(() => ({ ...common.value, color: ['#17A398', '#E8A34B'],
  legend: { textStyle: { fontSize: props.view === 'screen' ? 16 : 14, color: props.view === 'screen' ? '#acbfd5' : '#52657e' }, top: 5, data: ['平均速度 km/h', '拥堵指数 0–10'] },
  xAxis: { ...axis.value, type: 'category', data: series.value?.data.items.map(r => r.bucket.slice(5, granularity.value === 'day' ? 10 : 16).replace('T', ' ')) ?? [] },
  yAxis: [{ ...axis.value, type: 'value', name: 'km/h', min: 0 }, { ...axis.value, type: 'value', name: '指数', min: 0, max: 10 }],
  dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 8, height: 18, borderColor: '#293e54', textStyle: { color: props.view === 'screen' ? '#acbfd5' : '#52657e' } }],
  series: [{ name: '平均速度 km/h', type: 'line', connectNulls: false, symbolSize: 8, data: series.value?.data.items.map(r => r.metrics.avgSpeedKmh) ?? [], lineStyle: { width: 3 }, areaStyle: { opacity: 0.08 } },
    { name: '拥堵指数 0–10', type: 'line', yAxisIndex: 1, connectNulls: false, symbolSize: 7, data: series.value?.data.items.map(r => r.metrics.congestionIndex) ?? [] }] }))
const regionOption = computed(() => ({ ...common.value, grid: { left: 100, right: 35, top: 15, bottom: 30 },
  tooltip: { trigger: 'item', renderMode: 'richText', confine: true },
  xAxis: { ...axis.value, type: 'value', min: 0, max: 10 },
  yAxis: { ...axis.value, type: 'category', inverse: true, data: observedRegions.value.map(r => r.name) },
  series: [{ type: 'bar', barMaxWidth: 28, data: observedRegions.value.map(r => ({ id: r.id, value: r.metrics.congestionIndex, itemStyle: { color: r.id === region.value ? '#ffbd72' : '#48cdb8', borderRadius: [0, 5, 5, 0] } })) }] }))
const mapOption = computed(() => ({ ...common.value, grid: { left: 65, right: 45, top: 35, bottom: 55 },
  tooltip: { trigger: 'item', renderMode: 'richText', confine: true },
  xAxis: { ...axis.value, type: 'value', name: '经度 °E', min: points.value.length ? coordinateBound(Math.max(-180, Math.min(...points.value.map(r => r.longitude!)) - 0.06)) : -180,
    max: points.value.length ? coordinateBound(Math.min(180, Math.max(...points.value.map(r => r.longitude!)) + 0.06)) : 180, axisLabel: { color: props.view === 'screen' ? '#9bb1cd' : '#64748b', hideOverlap: true, formatter: (v: number) => v.toFixed(3) } },
  yAxis: { ...axis.value, type: 'value', name: '纬度 °N', min: points.value.length ? coordinateBound(Math.max(-90, Math.min(...points.value.map(r => r.latitude!)) - 0.04)) : -90,
    max: points.value.length ? coordinateBound(Math.min(90, Math.max(...points.value.map(r => r.latitude!)) + 0.04)) : 90, axisLabel: { color: props.view === 'screen' ? '#9bb1cd' : '#64748b', hideOverlap: true, formatter: (v: number) => v.toFixed(3) } },
  dataZoom: [{ type: 'inside', xAxisIndex: 0, filterMode: 'none' }, { type: 'inside', yAxisIndex: 0, filterMode: 'none' }],
  series: [{ type: 'scatter', symbolSize: 22, label: { show: true, position: 'top', formatter: '{b}', color: props.view === 'screen' ? '#d3e5f7' : '#52657e', distance: 15 },
    data: points.value.map(r => ({ id: r.id, name: r.name, value: [r.longitude, r.latitude, r.metrics.congestionIndex],
      itemStyle: { color: r.id === region.value ? '#ffbd72' : '#48d9bf', borderColor: '#9af1e0', borderWidth: 2, shadowBlur: 18, shadowColor: '#48d9bf66' } })) }] }))

async function load() {
  const current = ++version
  busy.value = true; error.value = ''
  summary.value = null; series.value = null; regions.value = null; roads.value = null
  try {
    if (!windowAvailable.value) return
    if (!validDates(from.value, to.value)) throw new Error('请选择有效的 UTC 起止日期，结束日期必须晚于开始日期，按日最长 366 天。')
    if (granularity.value === 'hour' && Date.parse(to.value) - Date.parse(from.value) > 31 * 86400000) throw new Error('按小时查询最长 31 天，请缩短分析日期范围。')
    const filter: TrafficFilter = { cityId: props.cityId, from: `${from.value}T00:00:00Z`, to: `${to.value}T00:00:00Z` }
    filter.datasetId = props.availability.datasetId
    const [a, b, c, d] = await Promise.all([getTraffic('summary', filter), getTraffic('series', filter, { granularity: granularity.value }),
      getTraffic('regions', filter), getTraffic('roads', filter, { page: String(page.value), pageSize: String(pageSize.value),
        ...(region.value ? { regionId: region.value } : {}), ...(search.value ? { search: search.value } : {}) })])
    if (current !== version) return
    if ([b, c, d].some(r => r.meta.datasetId !== a.meta.datasetId)) throw new Error('数据集登记发生变化，请刷新分析。')
    summary.value = a; series.value = b; regions.value = c; roads.value = d
  } catch (e) {
    if (current !== version) return
    error.value = e instanceof Error ? e.message : '统计请求失败。'
    if (e instanceof ApiClientError && e.requestId) error.value += ` 请求 ID：${e.requestId}`
  } finally { if (current === version) busy.value = false }
}
function selectRegion(id: string) { region.value = region.value === id ? '' : id; page.value = 1 }
function latestWindow(notify = false) {
  const w = recentWindow(props.availability)
  from.value = w?.from ?? ''; to.value = w?.to ?? ''; page.value = 1
  if(notify) datesChanged()
}
watch(() => [props.cityId, props.availability.datasetId], () => { region.value = ''; search.value = ''; latestWindow(); if(props.dateWindow) { from.value=props.dateWindow.from; to.value=props.dateWindow.to } }, { immediate: true })
watch(() => props.dateWindow, value => { if(value) { from.value=value.from; to.value=value.to } }, {deep:true})
watch([from, to, granularity, region, search, pageSize], () => { page.value = 1 })
watch([() => props.cityId, () => props.availability.datasetId, from, to, granularity, region, search, page, pageSize], () => { void load() }, { immediate: true })
onUnmounted(() => { version++ })
</script>

<template>
  <section class="traffic-workspace" :class="[view, { presentation: view === 'screen' }]" data-testid="traffic-dashboard" :aria-busy="busy">
    <div v-if="view !== 'screen' && !dateWindow" class="analysis-header"><div><h2>{{ cityName }}<span>交通态势</span></h2></div></div>
    <div v-if="!windowAvailable" class="state-box" data-testid="traffic-empty">暂无交通观测，请选择其他城市或数据集。</div>
    <form v-if="windowAvailable && view !== 'screen'" class="traffic-filters" aria-label="趋势控制" @submit.prevent="load">
      <label v-if="!dateWindow">开始日期 · UTC<input v-model="from" aria-label="开始日期 UTC" @change="datesChanged" type="date" min="2000-01-01" max="2099-12-31" required></label>
      <label v-if="!dateWindow">结束日期 · 不含当日<input v-model="to" aria-label="结束日期 UTC" @change="datesChanged" type="date" min="2000-01-01" max="2099-12-31" required></label>
      <label>趋势粒度<select v-model="granularity" aria-label="趋势粒度"><option value="day">按天</option><option value="hour">按小时 · 最长 31 天</option></select></label>
      <button type="submit" class="primary-action" :disabled="busy">{{ busy ? '读取中…' : '刷新分析' }}</button>
      <button type="button" class="fixture-action" @click="latestWindow(true)">最近有效时段</button>
    </form>
    <p v-if="windowAvailable" class="window-caption">{{ from }} → {{ to }}（结束当日不含，UTC）</p>
    <div v-if="busy" class="traffic-state" role="status">正在加载交通数据…</div>
    <div v-else-if="error" class="traffic-state traffic-error" role="alert"><strong>分析暂不可用</strong><p>{{ error }}</p><button @click="load">重试分析</button></div>
    <template v-else-if="summary && series && regions && roads">
      <p v-if="empty" class="traffic-state" data-testid="traffic-empty">当前时段暂无城市观测。</p>
      <div class="kpi-grid" :class="{ 'analysis-metrics': view === 'analysis' }" aria-label="当前窗口关键指标">
        <article class="kpi-card"><span>城市平均速度</span><strong data-testid="kpi-speed">{{ number(metrics?.avgSpeedKmh) }}<small>km/h</small></strong><div class="kpi-accent"></div></article>
        <article class="kpi-card amber"><span>城市拥堵指数</span><strong data-testid="kpi-congestion">{{ number(metrics?.congestionIndex) }}<small>/ 10</small></strong><div class="kpi-accent"></div></article>
        <article class="kpi-card"><span>有效观测</span><strong data-testid="kpi-count">{{ metrics?.sampleCount }}<small>条</small></strong><div class="kpi-accent"></div></article>
        <article v-if="view === 'screen'" class="kpi-card blue"><span>分析覆盖区域</span><strong>{{ regions.data.items.filter(r => r.metrics.sampleCount > 0).length }}<small>/ {{ regions.data.items.length }}</small></strong><div class="kpi-accent"></div></article>
      </div>
      <div class="analysis-grid">
        <article class="analysis-panel trend-panel"><div class="analysis-panel-title"><h3><i></i>城市历史趋势</h3><span>{{ granularity === 'day' ? '日趋势' : '小时趋势' }}</span></div>
          <p v-if="view === 'analysis'" class="trend-legend">速度与拥堵趋势 · 周末以浅绿底色标记</p>
          <p v-if="view === 'analysis' && !empty" class="profile-scroll-hint">窄屏可横向滑动图表查看完整日期。</p>
          <div :class="{ 'profile-scroll': view === 'analysis' }"><TrafficChart v-if="!empty" :option="view === 'analysis' ? profile : trendOption" label="城市平均速度和拥堵指数趋势；可滚轮缩放，底部拖动时段" /></div>
          <div v-if="empty" class="chart-empty">当前时段没有城市观测，可选择最近有效时段。</div>
          <div v-if="view === 'analysis'" class="analysis-observation"><strong>观测描述</strong><p>{{ observation }}</p></div>
          <details v-if="view === 'analysis'" class="chart-data"><summary>查看趋势数据表</summary><div class="table-scroll"><table><thead><tr><th>UTC 时段</th><th>样本</th><th>km/h</th><th>指数</th></tr></thead><tbody><tr v-for="item in series.data.items" :key="item.bucket"><td>{{ item.bucket }}</td><td>{{ item.metrics.sampleCount }}</td><td>{{ number(item.metrics.avgSpeedKmh) }}</td><td>{{ number(item.metrics.congestionIndex) }}</td></tr></tbody></table></div></details>
        </article>
        <article v-if="view !== 'screen'" class="analysis-panel region-panel" :class="{ 'no-observations': !observedRegions.length }"><div class="analysis-panel-title"><h3><i></i>区域拥堵对比</h3></div>
          <TrafficChart v-if="observedRegions.length" :option="regionOption" label="区域拥堵对比；点击区域筛选路段" @select="selectRegion" />
          <div class="region-buttons"><button v-for="item in observedRegions" :key="item.id" :aria-pressed="region === item.id" @click="selectRegion(item.id)">{{ item.name }} · {{ number(item.metrics.congestionIndex) }}</button></div>
          <div v-if="!observedRegions.length" class="chart-empty">暂无区域观测</div>
        </article>
        <article v-if="view === 'analysis'" class="analysis-panel map-panel"><div class="analysis-panel-title"><h3><i></i>区域点位地图</h3></div>
          <TrafficChart v-if="points.length" :option="mapOption" label="WGS84 经纬度区域点位地图；可缩放，点击点位联动路段" @select="selectRegion" />
          <div v-else class="traffic-state">暂无地图点位</div>
          <div class="map-controls"><button v-for="point in points" :key="point.id" :aria-pressed="region === point.id" :data-map-point="point.id" @click="selectRegion(point.id)">⌖ {{ point.name }} <span>{{ point.longitude }}, {{ point.latitude }}</span></button></div>
        </article>
        <article v-if="view === 'analysis'" class="analysis-panel roads-panel" :class="{ 'no-observations': !observedRoads.length }"><div class="analysis-panel-title"><h3><i></i>路段拥堵排名</h3><span>按拥堵指数排序</span></div>
          <div v-if="view === 'analysis'" class="road-filters"><label>路段区域<select v-model="region" aria-label="路段区域"><option value="">全部区域</option><option v-for="item in observedRegions" :key="item.id" :value="item.id">{{ item.name }}</option></select></label><label>路段名称<input v-model.lazy="search" aria-label="路段关键词" placeholder="输入后回车或移开焦点" maxlength="100"></label><label>每页<select v-model.number="pageSize" aria-label="每页路段数"><option :value="1">1</option><option :value="10">10</option><option :value="20">20</option></select></label></div>
          <p v-if="selectedRegion" class="filter-caption">当前联动：{{ selectedRegion.name }} <button @click="region = ''">清除</button></p>
          <div class="table-scroll"><table data-testid="roads-table"><thead><tr><th>排名 / 路段</th><th>速度 km/h</th><th>指数</th><th>样本</th></tr></thead><tbody><tr v-for="(road, index) in observedRoads" :key="road.id"><td :title="road.name"><span class="rank">{{ (page - 1) * pageSize + index + 1 }}</span>{{ road.name }}<small>{{ road.id }}</small></td><td>{{ number(road.metrics.avgSpeedKmh) }}</td><td><span class="index-pill">{{ number(road.metrics.congestionIndex) }}</span></td><td>{{ road.metrics.sampleCount }}</td></tr></tbody></table></div>
          <p v-if="!observedRoads.length" class="chart-caption" data-testid="roads-empty">当前筛选暂无路段数据。</p>
          <div v-if="view === 'analysis'" class="pagination"><span>共 {{ roads.data.total }} 条 · 第 {{ page }} / {{ pageCount }} 页</span><button :disabled="page <= 1" aria-label="路段上一页" @click="page--">←</button><button :disabled="page >= pageCount" aria-label="路段下一页" @click="page++">→</button></div>
        </article>
      </div>
      <div v-if="view === 'analysis'" class="analysis-next"><button class="primary-action" @click="emit('prediction')">前往智能预测</button></div>
    </template>
  </section>
</template>
