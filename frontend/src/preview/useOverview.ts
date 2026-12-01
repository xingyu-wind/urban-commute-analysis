import { computed, onMounted, onUnmounted, ref } from 'vue'
import { getCities } from '../api/client'
import { getAvailability, recentWindow, supportsAnalysis, type Availability } from '../api/availability'
import { getTraffic } from '../api/traffic'
import type { CitiesResponse } from '../types/api'
import type { TrafficResponse } from '../types/traffic'

/** Shared catalog/context for the app; optional read-only statistics for design previews. */
export type OverviewState = ReturnType<typeof createOverview>
export function useOverview(): OverviewState { return createOverview() }
export function createOverview(options: { syncUrl?: boolean; autoLoad?: boolean; statistics?: boolean } = {}) {
  const params = new URLSearchParams(location.search)
  const cities = ref<CitiesResponse['data']>([]), catalog = ref<Record<string, Availability>>({})
  const cityId = ref(params.get('city') ?? ''), datasetId = ref(params.get('dataset') ?? '')
  const from = ref(params.get('from') ?? ''), to = ref(params.get('to') ?? '')
  const summary = ref<TrafficResponse<'summary'> | null>(null), series = ref<TrafficResponse<'series'> | null>(null)
  const catalogBusy = ref(false), busy = ref(false), error = ref(''), catalogError = ref('')
  const metadataErrors = ref<Record<string, string>>({})
  const notice = ref('')
  const city = computed(() => cities.value.find(c => c.id === cityId.value))
  const datasets = computed(() => catalog.value[cityId.value]?.datasets ?? [])
  const dataset = computed(() => datasets.value.find(d => d.datasetId === datasetId.value))
  const metrics = computed(() => summary.value?.data.metrics)
  const items = computed(() => series.value?.data.items ?? [])
  const observed = computed(() => items.value.filter(i => i.metrics.sampleCount > 0))
  let queryVersion = 0, catalogVersion = 0
  function clear() { queryVersion++; summary.value = null; series.value = null; busy.value = false; error.value = '' }
  function remember() {
    if (options.syncUrl === false) return
    const url = new URL(location.href)
    for (const [k, v] of Object.entries({ city: cityId.value, dataset: datasetId.value, from: from.value, to: to.value })) {
      if (v) url.searchParams.set(k, v); else url.searchParams.delete(k)
    }
    history.replaceState(null, '', url)
  }
  async function load() {
    clear(); remember()
    // The formal analysis panel owns statistics; previews still load their own.
    if (options.statistics === false) return
    if (!dataset.value || !supportsAnalysis(dataset.value)) return
    if (!from.value && !to.value && Object.values(dataset.value.levels).every(r => r.sampleCount === 0)) return
    if (!/^\d{4}-\d{2}-\d{2}$/.test(from.value) || !/^\d{4}-\d{2}-\d{2}$/.test(to.value) || from.value >= to.value) {
      error.value = '请选择有效日期：结束日期必须晚于开始日期，且不包含结束当日。'; return
    }
    if (Date.parse(to.value) - Date.parse(from.value) > 366 * 86400000) {
      error.value = '按日查询最多支持 366 天，请缩短日期范围后重试。'; return
    }
    const version = queryVersion
    busy.value = true
    const filter = { cityId: cityId.value, datasetId: datasetId.value, from: `${from.value}T00:00:00Z`, to: `${to.value}T00:00:00Z` }
    try {
      const [a, b] = await Promise.all([getTraffic('summary', filter), getTraffic('series', filter, { granularity: 'day' })])
      if (version !== queryVersion) return
      summary.value = a; series.value = b
    } catch (e) { if (version === queryVersion) error.value = e instanceof Error ? e.message : '统计读取失败，请重试。' }
    finally { if (version === queryVersion) busy.value = false }
  }
  function chooseDataset(resetDates = true) {
    clear()
    if (resetDates) { const window = dataset.value && recentWindow(dataset.value); from.value = window?.from ?? ''; to.value = window?.to ?? '' }
    void load()
  }
  function chooseCity(id: string) {
    cityId.value = id
    const a = catalog.value[id]
    datasetId.value = a?.defaultDatasetId ?? ''
    chooseDataset()
  }
  async function refresh() {
    const version = ++catalogVersion
    clear(); catalog.value = {}; metadataErrors.value = {}; catalogError.value = ''; catalogBusy.value = true
    try {
      const response = await getCities()
      if (version !== catalogVersion) return
      cities.value = response.data
      const results = await Promise.allSettled(response.data.map(c => getAvailability(c.id)))
      if (version !== catalogVersion) return
      results.forEach((r, i) => {
        const id = response.data[i]!.id
        if (r.status === 'fulfilled') catalog.value[id] = r.value
        else metadataErrors.value[id] = r.reason instanceof Error ? r.reason.message : '数据范围读取失败'
      })
      const previous = cityId.value + '/' + datasetId.value
      const requested = { city: cityId.value, dataset: datasetId.value, from: from.value, to: to.value }
      if (!response.data.some(c => c.id === cityId.value)) cityId.value = response.data.find(c => catalog.value[c.id]?.datasets.some(d => supportsAnalysis(d) && d.levels.CITY.sampleCount > 0))?.id ?? response.data[0]?.id ?? ''
      if (!datasets.value.some(d => d.datasetId === datasetId.value)) datasetId.value = catalog.value[cityId.value]?.defaultDatasetId ?? ''
      if (previous !== cityId.value + '/' + datasetId.value || !from.value || !to.value) {
        const window = dataset.value && recentWindow(dataset.value); from.value = window?.from ?? ''; to.value = window?.to ?? ''
      }
      if (!validDates(from.value, to.value)) {
        const window = dataset.value && recentWindow(dataset.value); from.value = window?.from ?? ''; to.value = window?.to ?? ''
      }
      if ((requested.city && requested.city !== cityId.value) || (requested.dataset && requested.dataset !== datasetId.value)
        || ((requested.from || requested.to) && (requested.from !== from.value || requested.to !== to.value))) notice.value = '链接或原筛选条件已不可用，已恢复为有效城市、所属数据集及最近观测日期。'
      await load()
    } catch (e) {
      if (version !== catalogVersion) return
      cities.value = []; catalog.value = {}; catalogError.value = e instanceof Error ? e.message : '城市目录读取失败'
    } finally { if (version === catalogVersion) catalogBusy.value = false }
  }
  const catalogProblem = computed(() => catalogError.value || metadataErrors.value[cityId.value] || '')
  const problem = computed(() => catalogProblem.value || error.value)
  async function restore(params: URLSearchParams) {
    clear(); notice.value = ''
    cityId.value = params.get('city') ?? ''; datasetId.value = params.get('dataset') ?? ''
    from.value = params.get('from') ?? ''; to.value = params.get('to') ?? ''
    await refresh()
  }
  onMounted(() => { if (options.autoLoad !== false) void refresh() })
  onUnmounted(() => { queryVersion++; catalogVersion++ })
  return { cities, cityId, datasetId, from, to, city, datasets, dataset, metrics, items, observed, summary,
    catalogBusy, busy, problem, catalogProblem, notice, chooseCity, chooseDataset, load, refresh, restore }
}
export function validDates(from: string, to: string) {
  const valid = (v: string) => /^20\d\d-\d\d-\d\d$/.test(v) && Number.isFinite(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v
  return valid(from) && valid(to) && from < to && Date.parse(to) - Date.parse(from) <= 366 * 86400000
}
