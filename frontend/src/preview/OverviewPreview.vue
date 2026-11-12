<script setup lang="ts">
import { computed } from 'vue'
import TrafficChart from '../components/TrafficChart.vue'
import { supportsAnalysis } from '../api/availability'
import { useOverview } from './useOverview'
const props = defineProps<{ direction: 'a' | 'b' }>()
const { cities, cityId, datasetId, from, to, city, datasets, dataset, metrics, items, observed, summary,
  catalogBusy, busy, problem, chooseCity, chooseDataset, load, refresh } = useOverview()
const number = (v: number | null | undefined) => v == null ? '—' : v.toFixed(2)
const date = (v: string | null | undefined) => v ? v.replace('T', ' ').replace(/Z$/, '').replace(/:00$/, '') : '暂无观测'
const source = computed(() => ({ synthetic_test: '合成演示数据', dev_seed: '目录示例', historical_snapshot: '历史快照登记', authorized_live: '授权来源登记', simulation: '模拟来源登记', mock: '模拟接口登记', forecast: '预测来源登记' })[dataset.value?.sourceType ?? ''] ?? '来源未读取')
const speedRange = computed(() => {
  const values = observed.value.map(i => i.metrics.avgSpeedKmh).filter((v): v is number => v !== null)
  return values.length ? `${number(Math.min(...values))}–${number(Math.max(...values))}` : '—'
})
const option = computed(() => {
  const accent = props.direction === 'a' ? '#24569a' : '#30776f'
  return {
    animation: false, color: [accent, '#ab692f'], aria: { enabled: true },
    textStyle: { fontFamily: 'Microsoft YaHei, PingFang SC, sans-serif', color: '#566475' },
    tooltip: { trigger: 'axis', renderMode: 'richText', confine: true, valueFormatter: (v: unknown) => v == null ? '无观测' : Number(v).toFixed(2) },
    legend: { top: 2, right: 6, itemWidth: 20, itemHeight: 8, textStyle: { color: '#52616d', fontSize: 12 }, data: ['平均速度', '拥堵指数'] },
    grid: { left: 48, right: 40, top: 48, bottom: 36 },
    xAxis: { type: 'category', boundaryGap: false, data: items.value.map(i => i.bucket.slice(0, 10)), axisLabel: { color: '#586673', hideOverlap: true, formatter: (v: string) => v.slice(5).replace('-', '/') }, axisLine: { lineStyle: { color: '#ccd5dc' } }, axisTick: { show: false } },
    yAxis: [
      { type: 'value', name: 'km/h', min: 0, nameTextStyle: { color: '#586673' }, axisLabel: { color: '#586673' }, splitLine: { lineStyle: { color: '#e4e9ec', type: 'dashed' } } },
      { type: 'value', name: '指数 / 10', min: 0, max: 10, nameTextStyle: { color: '#586673' }, axisLabel: { color: '#586673' }, splitLine: { show: false } },
    ],
    series: [
      { name: '平均速度', type: 'line', symbol: 'circle', symbolSize: 6, connectNulls: false, lineStyle: { width: 2.5 }, areaStyle: { opacity: 0.045 }, data: items.value.map(i => i.metrics.avgSpeedKmh) },
      { name: '拥堵指数', type: 'line', yAxisIndex: 1, symbol: 'rect', symbolSize: 5, connectNulls: false, lineStyle: { width: 2, type: 'dashed' }, data: items.value.map(i => i.metrics.congestionIndex) },
    ],
  }
})
</script>

<template>
  <div class="overview-preview" :class="`direction-${direction}`">
    <a class="skip-link" href="#preview-content" @click.prevent="($el.querySelector('#preview-content') as HTMLElement)?.focus()">跳到分析内容</a>
    <aside class="preview-nav">
      <a class="preview-brand" href="#overview" aria-label="城市通勤，返回原首页"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6 27V11l10-6 10 6v16M11 27V16l5-3 5 3v11M16 19v4" /></svg><span>城市通勤<small>分析及预测工作台</small></span></a>
      <nav aria-label="主要功能"><a :href="`#preview-${direction}`" aria-current="page" class="selected">总览首页</a><a href="#traffic">交通分析</a><a href="#prediction">智能预测</a><a href="#management">数据管理</a><a href="#screen">全屏大屏</a></nav>
      <div class="preview-nav-end"><span>首页设计比较</span><div class="direction-switch" aria-label="设计方向"><a href="#preview-a" :aria-current="direction === 'a' ? 'page' : undefined">方向 A</a><a href="#preview-b" :aria-current="direction === 'b' ? 'page' : undefined">方向 B</a></div><a href="#overview" class="original-link">查看原版首页</a></div>
    </aside>
    <main id="preview-content" class="preview-main" tabindex="-1">
      <header class="preview-heading"><div><p class="page-location">{{ direction === 'a' ? '城市交通 / 总览' : '城市交通研究' }}</p><h1>{{ direction === 'a' ? '交通分析总览' : '从历史观测，理解城市通勤' }}</h1><p class="heading-note">{{ direction === 'a' ? '城市级观测、历史趋势与可追溯的数据范围。' : '在同一时间窗口下，阅读速度与拥堵的变化。' }}</p></div><div class="heading-context"><strong>{{ city?.name ?? '等待城市目录' }}</strong><span class="source-label">{{ source }}</span></div></header>

      <form class="preview-filters" aria-label="分析条件" @submit.prevent="refresh">
        <label class="city-field">城市<select :value="cityId" aria-label="城市选择" :disabled="catalogBusy || !cities.length" @change="chooseCity(($event.target as HTMLSelectElement).value)"><option v-if="!cities.length" value="">暂无可选城市</option><option v-for="c in cities" :key="c.id" :value="c.id">{{ c.name }}</option></select></label>
        <label class="dataset-field">数据集<select v-model="datasetId" aria-label="数据集选择" :disabled="catalogBusy || !datasets.length" @change="chooseDataset()"><option v-if="!datasets.length" value="">暂无可选数据集</option><option v-for="d in datasets" :key="d.datasetId" :value="d.datasetId">{{ d.datasetId }}</option></select></label>
        <label>起始日期<input v-model="from" aria-label="起始日期" type="date" required :disabled="catalogBusy || !dataset" @change="load"></label>
        <label>结束日期（不含）<input v-model="to" aria-label="结束日期" type="date" required :disabled="catalogBusy || !dataset" @change="load"></label>
        <button class="refresh-button" :disabled="catalogBusy || busy">{{ catalogBusy || busy ? '读取中…' : '刷新数据' }}</button>
        <span class="timezone-note">日期与分桶均为 UTC</span>
      </form>
      <div v-if="catalogBusy || busy" class="preview-state" role="status" aria-live="polite">正在读取{{ catalogBusy ? '城市目录与数据范围' : '当前窗口统计与趋势' }}，完成后显示结果…</div>
      <div v-else-if="problem" class="preview-state failure" role="alert"><strong>本次数据未能显示</strong><p>{{ problem }}</p><button @click="refresh">重新读取</button></div>
      <div v-else-if="!dataset" class="preview-state" role="status">暂无可分析的数据集。可刷新目录，或进入<a href="#management">数据管理</a>查看数据。</div>
      <div v-else-if="!supportsAnalysis(dataset)" class="preview-state" role="status">该数据集仅作目录登记，当前没有允许公开读取的统计。请选择其他数据集。</div>
      <div v-else-if="!summary" class="preview-state" role="status">该数据集暂无可用观测范围。请选择其他数据集，或设置日期后刷新查询。</div>
      <div v-else-if="metrics?.sampleCount === 0" class="preview-state" role="status"><strong>该窗口暂无城市级观测</strong><p>请调整日期，或选择其他城市、数据集。没有观测的指标显示为“—”。</p></div>

      <div v-if="summary && !busy && !catalogBusy && !problem" class="preview-study">
        <section class="preview-metrics" aria-label="当前窗口核心统计">
          <div class="metrics-title"><h2>窗口统计</h2><span>CITY 城市级</span></div>
          <div class="metric-item"><span>平均速度</span><p><strong data-testid="metric-speed">{{ number(metrics?.avgSpeedKmh) }}</strong><small>km/h</small></p><em>当前窗口观测均值</em></div>
          <div class="metric-item"><span>拥堵指数</span><p><strong data-testid="metric-congestion">{{ number(metrics?.congestionIndex) }}</strong><small>/ 10</small></p><em>量表范围 0–10</em></div>
          <div class="metric-item"><span>有效观测</span><p><strong data-testid="metric-count">{{ metrics?.sampleCount ?? '—' }}</strong><small>条</small></p><em>{{ observed.length }} 个有观测日 / {{ items.length }} 个日期桶</em></div>
        </section>
        <section class="preview-trend" aria-labelledby="trend-title">
          <div class="section-heading"><div><h2 id="trend-title">城市历史趋势</h2><p>{{ from }} 至 {{ to }}（不含）</p></div><span>按日聚合 · 双轴</span></div>
          <TrafficChart v-if="observed.length" :option="option" label="城市历史趋势：蓝色或蓝绿色实线为平均速度，左轴 km/h；棕色虚线为拥堵指数，右轴0至10。日期为UTC；空值不连线。" />
          <p v-else class="trend-empty">当前窗口无城市级观测，无法绘制趋势。</p>
          <div class="trend-reading"><span>日均速度范围 <strong>{{ speedRange }} <small>km/h</small></strong></span><p>实线读左轴，虚线读右轴；城市级均值不代表单条道路。</p></div>
          <details class="daily-details"><summary>查看逐日数值与观测量</summary><div class="daily-scroll" tabindex="0" aria-label="逐日观测表，可横向滚动"><table><thead><tr><th>日期 UTC</th><th>速度 km/h</th><th>拥堵 / 10</th><th>观测 / 条</th></tr></thead><tbody><tr v-for="item in items" :key="item.bucket"><td>{{ item.bucket.slice(0, 10) }}</td><td>{{ number(item.metrics.avgSpeedKmh) }}</td><td>{{ number(item.metrics.congestionIndex) }}</td><td>{{ item.metrics.sampleCount }}</td></tr></tbody></table></div></details>
        </section>
        <aside class="preview-ledger" aria-label="数据来源与覆盖">
          <div class="ledger-heading"><h2>数据账本</h2><span>{{ source }}</span></div>
          <dl v-if="dataset"><dt>当前数据集</dt><dd class="dataset-name">{{ dataset.datasetId }}</dd><dt>城市观测覆盖 UTC</dt><dd>{{ date(dataset.levels.CITY.firstObservedAt) }}<br><span>至 {{ date(dataset.levels.CITY.lastObservedAt) }}</span></dd><dt>当前窗口数据截止 UTC</dt><dd data-testid="data-as-of">{{ date(metrics?.dataAsOf) }}</dd></dl>
          <div v-if="dataset" class="spatial-note"><strong>空间数据范围</strong><p>区域：{{ dataset.levels.REGION.sampleCount ? `已登记 ${dataset.levels.REGION.sampleCount} 条观测` : '暂无观测' }}<br>道路：{{ dataset.levels.ROAD.sampleCount ? `已登记 ${dataset.levels.ROAD.sampleCount} 条观测` : '暂无观测' }}</p><p v-if="!dataset.levels.REGION.sampleCount && !dataset.levels.ROAD.sampleCount">当前只分析城市级数据，不展示区域或道路分布。</p></div>
          <p class="source-warning">{{ dataset?.sourceType === 'synthetic_test' ? '原创合成数据仅用于演示，不能据此判断真实城市交通或预测准确率。' : '来源及许可为数据库登记信息，不代表外部授权已核实。' }}</p>
        </aside>
      </div>
      <section class="preview-next" aria-label="继续分析"><div><h2>继续分析</h2><p>沿现有数据流程深入查看</p></div><a href="#traffic"><strong>交通分析<span aria-hidden="true">↗</span></strong><span>查看时段、区域与道路观测</span></a><a href="#prediction"><strong>智能预测<span aria-hidden="true">↗</span></strong><span v-if="dataset?.predictionAvailable">已有发布结果 · 截止 {{ dataset.predictionCutoff?.slice(0, 10) }} UTC（不含）</span><span v-else>查看预测可用性与任务状态</span></a><a href="#management"><strong>数据管理<span aria-hidden="true">↗</span></strong><span>上传、核对映射与查看任务</span></a></section>
      <footer class="preview-footer"><span>统计来自当前后端只读接口 · 预测相对模型数据截止日</span><span>首页样板 {{ direction.toUpperCase() }} · <a href="#overview">返回原版</a></span></footer>
    </main>
  </div>
</template>

<style scoped>
.overview-preview {
  --ink: #263341; --muted: #596775; --accent: #24569a; --line: #dce3e9; --surface: #f2f5f8;
  --panel: #fff; --hover: #edf2f7;
  display: grid; grid-template-columns: 188px minmax(0, 1fr); min-height: 100vh;
  background: var(--surface); color: var(--ink);
  font: 14px/1.6 "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
  font-variant-numeric: tabular-nums;
}
.overview-preview * { box-sizing: border-box; }
.overview-preview a { color: inherit; text-decoration: none; }
.overview-preview button, .overview-preview input, .overview-preview select {
  font: inherit; font-size: 13px; color: var(--ink); background: #fff; border: 1px solid #b9c6d0;
  border-radius: 5px; padding: 7px 10px; min-height: 36px; width: 100%; min-width: 0;
}
.overview-preview button { width: auto; cursor: pointer; }
.overview-preview button:disabled, .overview-preview select:disabled, .overview-preview input:disabled { opacity: .6; cursor: default; }
.overview-preview button:hover:not(:disabled) { border-color: var(--accent); background: var(--hover); }
.overview-preview :is(a, button, input, select, summary, [tabindex]):focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
.overview-preview :is(input, select):focus-within { outline: 3px solid var(--accent); outline-offset: 3px; }
.overview-preview h1, .overview-preview h2, .overview-preview p { margin: 0; letter-spacing: normal; }
.overview-preview h1 { font-size: 26px; line-height: 1.45; font-weight: 650; }
.overview-preview h2 { font-size: 16px; font-weight: 650; }
.overview-preview small { font-size: 12px; }
.overview-preview p { line-height: 1.7; }
.overview-preview .skip-link { position: fixed; top: -100px; left: 16px; z-index: 10; background: #fff; padding: 10px; }
.overview-preview .skip-link:focus { top: 12px; }
.preview-nav { background: #18314d; color: #dbe5ee; padding: 28px 16px 24px; display: flex; flex-direction: column; gap: 40px; }
.preview-brand { display: flex; gap: 10px; align-items: center; padding: 0 5px; font-weight: 650; font-size: 19px; }
.preview-brand svg { width: 32px; height: 32px; fill: none; stroke: currentColor; stroke-width: 1.7; flex-shrink: 0; }
.preview-brand small { display: block; font-size: 11px; font-weight: 400; color: #b4c5d5; margin-top: 3px; }
.preview-nav nav { display: grid; gap: 7px; }
.preview-nav nav a { padding: 10px 16px; border-radius: 5px; border-left: 3px solid transparent; font-size: 14px; }
.preview-nav nav a:hover { background: #26435f; }
.preview-nav nav .selected { background: #2d4a68; color: #fff; border-left-color: #8eb2d5; }
.preview-nav-end { margin-top: 24px; border-top: 1px solid #405770; padding: 20px 5px 0; font-size: 12px; color: #bdcbd9; }
.direction-switch { display: flex; gap: 4px; margin: 10px 0; }
.direction-switch a { padding: 5px 12px; border: 1px solid #667e94; border-radius: 4px; }
.direction-switch a[aria-current] { background: #e9f0f6; color: #18314d; border-color: #e9f0f6; }
.original-link { display: inline-block; padding-top: 7px; text-decoration: underline !important; text-underline-offset: 4px; }
.preview-main { min-width: 0; padding: 25px 30px 18px; width: 100%; max-width: 1880px; margin: auto; }
.preview-heading { display: flex; justify-content: space-between; gap: 24px; align-items: center; margin-bottom: 22px; }
.page-location { font-size: 12px; color: var(--muted); margin-bottom: 6px !important; }
.heading-note { font-size: 13px; color: var(--muted); margin-top: 6px !important; }
.heading-context { display: grid; justify-items: end; gap: 7px; }
.heading-context strong { font-size: 15px; font-weight: 600; }
.source-label { font-size: 12px; color: #775321; background: #fbf3df; padding: 2px 8px; border-left: 2px solid #bd8b43; }
.preview-filters { display: grid; grid-template-columns: minmax(160px, 1.2fr) minmax(160px, 1.1fr) minmax(145px, .8fr) minmax(145px, .8fr) auto; gap: 12px; align-items: end; background: #fff; padding: 16px 18px 10px; border: 1px solid var(--line); border-radius: 7px; margin-bottom: 18px; }
.preview-filters label { display: grid; gap: 5px; color: var(--muted); font-size: 12px; min-width: 0; }
.overview-preview .refresh-button { background: var(--accent); color: #fff; border-color: var(--accent); min-height: 36px; white-space: nowrap; }
.overview-preview .refresh-button:hover:not(:disabled) { background: #193e70; color: #fff; }
.timezone-note { grid-column: 1 / -1; font-size: 11px; color: var(--muted); }
.preview-state { padding: 22px; background: #fff; border: 1px solid var(--line); border-left: 3px solid var(--accent); margin: 0 0 18px; border-radius: 5px; }
.preview-state a { text-decoration: underline; }
.preview-state.failure { border-left-color: #ad3e32; color: #853428; }
.preview-state button { margin-top: 10px; }
.preview-study { display: grid; grid-template-columns: minmax(0, 1fr) 280px; gap: 18px; align-items: start; }
.preview-metrics { grid-column: 1 / -1; display: grid; grid-template-columns: 150px repeat(3, minmax(0,1fr)); padding: 18px 0; background: #fff; border: 1px solid var(--line); border-radius: 7px; }
.metrics-title { padding: 10px 20px; align-self: center; }
.metrics-title span { font-size: 11px; color: var(--muted); }
.metric-item { padding: 0 26px; border-left: 1px solid var(--line); }
.metric-item > span { font-size: 13px; color: var(--muted); }
.metric-item p { margin: 3px 0 !important; display: flex; gap: 9px; align-items: baseline; }
.metric-item strong { font-family: "Segoe UI", "Microsoft YaHei", sans-serif; font-size: 32px; font-weight: 600; line-height: 1.3; letter-spacing: -.5px; }
.metric-item small { color: var(--muted); }
.metric-item em { font-size: 11px; color: var(--muted); font-style: normal; }
.preview-trend { min-width: 0; border: 1px solid var(--line); background: #fff; border-radius: 7px; padding: 20px 22px 0; }
.section-heading { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 15px; }
.section-heading p { font-size: 12px; color: var(--muted); margin-top: 3px !important; }
.section-heading > span { font-size: 11px; color: var(--muted); white-space: nowrap; }
.preview-trend :deep(.traffic-chart) { width: 100%; height: clamp(260px, 29vh, 360px); overflow: hidden; }
.trend-reading { border-top: 1px solid var(--line); padding: 12px 0; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 7px 18px; color: var(--muted); font-size: 12px; }
.trend-reading strong { color: var(--ink); margin-left: 6px; font-weight: 600; }
.trend-reading p { font-size: 11px; }
.trend-empty { padding: 65px 10px; color: var(--muted); text-align: center; }
.daily-details { border-top: 1px solid var(--line); color: var(--muted); font-size: 12px; }
.daily-details summary { padding: 10px 0; }
.daily-scroll { overflow-x: auto; margin-bottom: 16px; }
.daily-scroll table { min-width: 420px; color: var(--ink); }
.daily-scroll th { background: var(--surface); color: var(--muted); }
.daily-scroll td, .daily-scroll th { padding: 8px; border-bottom: 1px solid var(--line); }
.preview-ledger { min-width: 0; border-top: 3px solid var(--accent); padding: 16px 18px; background: #fff; border-radius: 0 0 6px 6px; }
.ledger-heading { display: flex; flex-wrap: wrap; gap: 5px 10px; justify-content: space-between; align-items: center; }
.ledger-heading span { font-size: 11px; color: var(--muted); }
.preview-ledger dl { margin: 16px 0; font-size: 12px; }
.preview-ledger dt { color: var(--muted); margin-top: 12px; font-size: 11px; }
.preview-ledger dd { margin: 3px 0 0; overflow-wrap: anywhere; line-height: 1.7; }
.dataset-name { font-weight: 600; }
.spatial-note { border-top: 1px solid var(--line); padding-top: 12px; font-size: 12px; }
.spatial-note strong { font-weight: 600; }
.spatial-note p { color: var(--muted); margin-top: 5px !important; }
.source-warning { font-size: 11px; color: #785321; background: #fbf7ed; padding: 9px 10px; margin-top: 14px !important; border-radius: 3px; }
.preview-next { display: grid; grid-template-columns: 160px repeat(3,minmax(0, 1fr)); gap: 0; margin-top: 20px; padding: 18px 0; border-top: 1px solid #cbd6df; }
.preview-next > div { padding-right: 15px; }
.preview-next > div p { font-size: 11px; color: var(--muted); margin-top: 3px !important; }
.preview-next a { padding: 0 22px; border-left: 1px solid #cbd6df; display: grid; gap: 5px; align-content: start; }
.preview-next strong { display: flex; justify-content: space-between; color: var(--accent); font-weight: 600; font-size: 14px; }
.preview-next strong span { font-size: 17px; }
.preview-next a > span { color: var(--muted); font-size: 11px; }
.preview-next a:hover strong, .preview-footer a:hover { text-decoration: underline; text-underline-offset: 4px; }
.preview-footer { margin: 0; border-top: 1px solid var(--line); display: flex; gap: 10px; flex-wrap: wrap; justify-content: space-between; padding-top: 12px; color: var(--muted); font-size: 11px; }
/* B uses a horizontal shell and an asymmetric reading spread, not a recolored A. */
.direction-b { --ink: #293b3b; --muted: #586c6c; --accent: #30776f; --surface: #f4f6f5; --line: #d7e1df; --hover: #edf4f1; grid-template-columns: minmax(0, 1fr); }
.direction-b .preview-nav { background: #fff; color: #344e4d; padding: 15px 4.5%; flex-direction: row; align-items: center; gap: 40px; border-bottom: 1px solid var(--line); }
.direction-b .preview-brand { font-size: 18px; }
.direction-b .preview-brand small { color: var(--muted); }
.direction-b .preview-nav nav { display: flex; flex-wrap: wrap; gap: 8px; }
.direction-b .preview-nav nav a { padding: 10px 12px; border: 0; border-radius: 0; border-bottom: 2px solid transparent; }
.direction-b .preview-nav nav a:hover { background: #edf4f1; }
.direction-b .preview-nav nav .selected { background: transparent; border-bottom-color: var(--accent); color: var(--accent); }
.direction-b .preview-nav-end { margin: 0 0 0 auto; padding: 0; border: 0; color: var(--muted); display: flex; align-items: center; gap: 16px; }
.direction-b .preview-nav-end > span { display: none; }
.direction-b .direction-switch { margin: 0; }
.direction-b .direction-switch a { border-color: #a9bfba; padding: 4px 9px; }
.direction-b .direction-switch a[aria-current] { color: #fff; background: var(--accent); border-color: var(--accent); }
.direction-b .original-link { padding: 0; }
.direction-b .preview-main { padding: 30px 4.5% 20px; margin: 0 auto; max-width: 1860px; }
.direction-b .preview-heading { margin-bottom: 24px; align-items: end; }
.direction-b h1 { font-size: 28px; font-weight: 600; }
.direction-b .page-location { color: var(--accent); font-size: 13px; }
.direction-b .heading-note { margin-top: 10px !important; }
.direction-b .heading-context strong { font-size: 17px; }
.direction-b .preview-filters { border: 0; border-radius: 0; padding: 0 0 16px; background: transparent; border-bottom: 1px solid #bacfc9; margin-bottom: 24px; }
.direction-b .preview-study { grid-template-columns: 210px minmax(0, 1fr) 260px; gap: 26px; }
.direction-b .preview-metrics { grid-column: auto; display: flex; flex-direction: column; padding: 0; background: transparent; border: 0; border-radius: 0; }
.direction-b .metrics-title { padding: 0 0 18px; align-self: stretch; border-bottom: 1px solid #bacfc9; }
.direction-b .metrics-title span { display: block; margin-top: 4px; }
.direction-b .metric-item { border: 0; border-bottom: 1px solid var(--line); padding: 18px 0; }
.direction-b .metric-item strong { font-size: 36px; font-weight: 500; color: var(--accent); }
.direction-b .preview-trend { padding: 20px 22px 0; border-radius: 9px; border-color: #dbe5e2; }
.direction-b .preview-trend :deep(.traffic-chart) { height: clamp(270px, 30vh, 370px); }
.direction-b .preview-ledger { background: transparent; border-top: 0; border-left: 1px solid #bacfc9; border-radius: 0; padding: 0 0 0 22px; }
.direction-b .ledger-heading { display: grid; gap: 4px; }
.direction-b .preview-ledger dl { margin-top: 20px; }
.direction-b .preview-ledger dt { margin-top: 16px; }
.direction-b .source-warning { background: #eeeede; }
.direction-b .preview-next { grid-template-columns: 210px repeat(3,minmax(0, 1fr)); margin-top: 28px; padding: 20px 0; }
.direction-b .preview-next a { padding-inline: 26px; }
@media (min-width: 1600px) {
  .direction-a .preview-main { padding: 32px 42px 24px; }
  .direction-a .preview-study { grid-template-columns: minmax(0, 1fr) 310px; gap: 22px; }
  .direction-a .preview-metrics { padding-block: 24px; }
  .direction-a .preview-trend :deep(.traffic-chart) { height: 360px; }
  .direction-b .preview-main { padding-top: 42px; }
  .direction-b .preview-heading { margin-bottom: 32px; }
  .direction-b .preview-study { grid-template-columns: 230px minmax(0, 1fr) 285px; gap: 32px; }
  .direction-b .preview-trend :deep(.traffic-chart) { height: 370px; }
}
@media (min-width: 1201px) and (max-height: 850px) {
  .preview-main, .direction-b .preview-main { padding-top: 18px; padding-bottom: 12px; }
  .preview-heading, .direction-b .preview-heading { margin-bottom: 14px; }
  .heading-note, .direction-b .heading-note { display: none; }
  .preview-filters { padding: 12px 16px; gap: 10px; margin-bottom: 14px; }
  .timezone-note { display: none; }
  .direction-b .preview-filters { padding-bottom: 14px; margin-bottom: 18px; }
  .preview-study { gap: 14px; }
  .preview-metrics { padding-block: 12px; }
  .preview-trend { padding-top: 14px; }
  .preview-trend :deep(.traffic-chart), .direction-b .preview-trend :deep(.traffic-chart) { height: 240px; }
  .section-heading { margin-bottom: 9px; }
  .trend-reading { padding-block: 9px; }
  .preview-next, .direction-b .preview-next { margin-top: 16px; padding-block: 12px; }
  .direction-b .metrics-title { padding-bottom: 12px; }
  .direction-b .metric-item { padding-block: 12px; }
  .preview-ledger, .direction-b .preview-ledger { font-size: 12px; }
  .direction-b .preview-ledger dl { margin-top: 10px; }
  .direction-b .preview-ledger dt { margin-top: 10px; }
}
@media (max-width: 1200px) {
  .preview-main { padding-inline: 20px; }
  .preview-filters { grid-template-columns: repeat(2,minmax(0,1fr)) auto; }
  .preview-filters .city-field, .preview-filters .dataset-field { grid-column: span 1; }
  .preview-filters .dataset-field { grid-column: span 2; }
  .preview-study { grid-template-columns: minmax(0, 1fr) 240px; gap: 14px; }
  .metric-item { padding-inline: 18px; }
  .preview-metrics { grid-template-columns: 120px repeat(3,minmax(0,1fr)); }
  .metrics-title { padding-inline: 14px; }
  .direction-b .preview-nav { gap: 20px; padding-inline: 3%; flex-wrap: wrap; }
  .direction-b .preview-study { grid-template-columns: 170px minmax(0,1fr); gap: 22px; }
  .direction-b .preview-ledger { grid-column: 1 / -1; display: grid; grid-template-columns: 160px minmax(0,1fr) 210px; gap: 16px; border-left: 0; border-top: 1px solid var(--line); padding: 16px 0 0; }
  .direction-b .preview-ledger dl { margin: 0; }
  .direction-b .preview-ledger dt:first-child { margin-top: 0; }
  .direction-b .source-warning { grid-column: 2 / -1; margin-top: 0 !important; }
}
@media (max-width: 850px) {
  .overview-preview { display: block; }
  .preview-nav { padding: 16px 20px; gap: 16px; }
  .preview-nav nav { display: flex; flex-wrap: wrap; gap: 3px; }
  .preview-nav nav a { padding: 7px 11px; font-size: 13px; }
  .preview-nav-end, .direction-b .preview-nav-end { margin: 0; display: flex; align-items: center; gap: 16px; padding-top: 12px; border-top: 1px solid #65788c; }
  .preview-nav-end > span { display: none; }
  .direction-switch { margin: 0; }
  .original-link { padding: 0; }
  .preview-heading { align-items: start; }
  .preview-main, .direction-b .preview-main { padding: 24px 20px 18px; }
  .preview-study, .direction-b .preview-study { grid-template-columns: minmax(0,1fr); }
  .preview-metrics { grid-template-columns: repeat(3,minmax(0,1fr)); }
  .metrics-title { grid-column: 1 / -1; padding: 0 16px 14px; }
  .metric-item:nth-child(2) { border-left: 0; }
  .preview-next, .direction-b .preview-next { grid-template-columns: repeat(3,minmax(0,1fr)); gap: 16px; }
  .preview-next > div { grid-column: 1 / -1; }
  .preview-next a, .direction-b .preview-next a { padding-inline: 12px; }
  .direction-b .preview-nav { padding: 16px 20px; gap: 16px; }
  .direction-b .preview-nav-end { width: 100%; border-color: var(--line); }
  .direction-b .preview-metrics { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); }
  .direction-b .metrics-title { padding-bottom: 12px; }
  .direction-b .metric-item { padding: 14px 10px 14px 0; }
  .direction-b .metric-item strong { font-size: 30px; }
  .direction-b .preview-ledger { display: block; }
}
@media (max-width: 520px) {
  .preview-heading { display: grid; gap: 15px; }
  .heading-context { justify-items: start; gap: 6px; }
  .overview-preview h1, .direction-b h1 { font-size: 23px; }
  .preview-main, .direction-b .preview-main { padding-inline: 16px; }
  .preview-filters { padding: 14px; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 12px 10px; }
  .preview-filters .city-field, .preview-filters .dataset-field { grid-column: 1 / -1; }
  .preview-filters .refresh-button { grid-column: 1 / -1; width: 100%; }
  .timezone-note { font-size: 11px; }
  .preview-metrics { gap: 0; padding-block: 14px; }
  .metric-item { padding-inline: 10px; }
  .metric-item p { display: block; }
  .metric-item strong, .direction-b .metric-item strong { font-size: 27px; }
  .metric-item small { margin-left: 4px; font-size: 11px; }
  .metric-item em { display: block; font-size: 10px; }
  .preview-trend, .direction-b .preview-trend { padding: 16px 10px 0; }
  .section-heading { align-items: start; }
  .section-heading > span { font-size: 10px; }
  .section-heading p { font-size: 11px; }
  .preview-trend :deep(.traffic-chart), .direction-b .preview-trend :deep(.traffic-chart) { height: 270px; }
  .trend-reading { padding-inline: 4px; }
  .preview-next, .direction-b .preview-next { grid-template-columns: minmax(0,1fr); gap: 0; }
  .preview-next > div { padding-bottom: 12px; }
  .preview-next a, .direction-b .preview-next a { border-left: 0; border-top: 1px solid var(--line); padding: 13px 0; }
  .preview-footer { line-height: 1.7; }
}

</style>
