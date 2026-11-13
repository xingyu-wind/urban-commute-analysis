<script setup lang="ts">
import { computed } from 'vue'
import { use } from 'echarts/core'
import { MarkAreaComponent } from 'echarts/components'
import TrafficChart from '../components/TrafficChart.vue'
import { supportsAnalysis } from '../api/availability'
import { useOverview } from './useOverview'
import { number, observationText, profileOption, weekday } from './commuteProfile'
use([MarkAreaComponent])
const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })
const { cities, cityId, datasetId, from, to, city, datasets, dataset, metrics, items, observed, summary,
  catalogBusy, busy, problem, chooseCity, chooseDataset, load, refresh } = useOverview()
const option = computed(() => profileOption(items.value))
const observation = computed(() => observationText(items.value))
const source = computed(() => ({ synthetic_test: '合成演示数据', dev_seed: '目录示例', historical_snapshot: '历史快照登记', authorized_live: '授权来源登记' })[dataset.value?.sourceType ?? ''] ?? '来源登记数据')
const timestamp = (value: string | null | undefined) => value ? value.replace('T', ' ').replace('Z', '') : '暂无观测'
</script>

<template>
  <div class="commute-c" :class="{ embedded: props.embedded }">
    <aside v-if="!embedded" class="c-navigation">
      <a class="c-brand" href="#overview"><svg viewBox="0 0 30 32" aria-hidden="true"><path d="M3 30V8l12-6 12 6v22M10 30V14l5-3 5 3v16M15 20v5" /></svg><span>城市通勤<small>交通分析及预测</small></span></a>
      <nav aria-label="主要功能"><a href="#preview-c" aria-current="page">总览首页</a><a href="#traffic">交通分析</a><a href="#prediction">智能预测</a><a href="#management">数据管理</a><a href="#screen">全屏大屏</a></nav>
      <div class="c-preview-tools"><span>设计预览</span><a href="#preview-a">A</a><a href="#preview-b">B</a><a href="#preview-c" aria-current="page">C</a><a href="#overview">原版</a></div>
    </aside>
    <component :is="embedded ? 'section' : 'main'" class="c-main">
      <header v-if="!embedded" class="c-heading"><div><h1>{{ city?.name ?? '城市交通总览' }}</h1><p>城市级交通观测</p></div><span v-if="dataset" class="c-source">{{ source }}</span></header>
      <form v-if="!embedded" class="c-filters" aria-label="分析条件" @submit.prevent="refresh">
        <span class="c-period-label">分析时段 <small>UTC</small></span>
        <label><span>起始日期</span><input v-model="from" aria-label="起始日期" type="date" required :disabled="catalogBusy || !dataset" @change="load"></label>
        <span class="c-range-dash" aria-hidden="true">—</span>
        <label><span>结束日期（不含）</span><input v-model="to" aria-label="结束日期" type="date" required :disabled="catalogBusy || !dataset" @change="load"></label>
        <small class="c-window-rule">结束日不含</small>
        <button class="c-primary" :disabled="catalogBusy || busy">{{ catalogBusy || busy ? '读取中…' : '刷新数据' }}</button>
        <details class="c-picker"><summary>城市与数据集</summary><div><label>城市<select :value="cityId" aria-label="城市选择" :disabled="catalogBusy || !cities.length" @change="chooseCity(($event.target as HTMLSelectElement).value)"><option v-if="!cities.length" value="">暂无可选城市</option><option v-for="c in cities" :key="c.id" :value="c.id">{{ c.name }}</option></select></label><label>数据集<select v-model="datasetId" aria-label="数据集选择" :disabled="catalogBusy || !datasets.length" @change="chooseDataset()"><option v-for="d in datasets" :key="d.datasetId" :value="d.datasetId">{{ d.datasetId }}</option></select></label></div></details>
      </form>
      <div v-if="catalogBusy || busy" class="c-state" role="status">正在读取城市范围与当前窗口观测，完成后显示结果…</div>
      <div v-else-if="problem" class="c-state c-error" role="alert"><strong>本次数据未能显示</strong><p>{{ problem }}</p><button @click="refresh">重新读取</button></div>
      <div v-else-if="dataset && !supportsAnalysis(dataset)" class="c-state" role="status">该数据集仅作目录登记，当前没有允许公开读取的统计。</div>
      <div v-else-if="!dataset || !summary" class="c-state" role="status">暂无可分析的观测范围，请选择其他数据集或调整日期后刷新。</div>
      <template v-if="summary && !busy && !catalogBusy && !problem">
        <section class="c-metrics" aria-label="当前窗口三项关键指标">
          <div class="c-speed"><h2>平均速度</h2><p><strong data-testid="metric-speed">{{ number(metrics?.avgSpeedKmh) }}</strong><span>km/h</span></p><small>当前窗口城市级观测均值</small></div>
          <div class="c-congestion"><h2>拥堵指数</h2><p><strong data-testid="metric-congestion">{{ number(metrics?.congestionIndex) }}</strong><span>/ 10</span></p><small>完整量表 0–10</small></div>
          <div class="c-count"><h2>有效观测</h2><p><strong data-testid="metric-count">{{ metrics?.sampleCount ?? '—' }}</strong><span>条</span></p><small>{{ observed.length }} / {{ items.length }} 日有观测</small></div>
        </section>
        <section class="c-profile" aria-labelledby="profile-heading">
          <div class="c-profile-heading"><div><h2 id="profile-heading">{{ items.length === 7 ? '七日交通运行趋势' : '交通运行趋势' }}<span v-if="items.length !== 7">（当前窗口 {{ items.length }} 日）</span></h2><p>同一日期，分别阅读速度与拥堵</p></div><div class="c-legend"><span><i class="speed-key" />速度</span><span><i class="congestion-key" />拥堵</span><span><i class="weekend-key" />周末</span></div></div>
          <p v-if="observed.length" class="c-scroll-hint">横向滑动查看完整日期与数值</p>
          <div v-if="observed.length" class="c-chart-scroll" tabindex="0" aria-label="城市速度与拥堵趋势，窄屏可横向滚动"><TrafficChart :option="option" label="城市日均速度与拥堵指数，上下两图日期对齐；速度轴从0开始，拥堵量表0至10；淡绿底表示UTC周末，每个点标注实际日均值。" /></div>
          <div v-else class="c-state" role="status">该窗口暂无城市级观测。请选择其他日期，未知指标显示为“—”。</div>
          <div class="c-observation"><strong>观测描述</strong><p data-testid="observation">{{ observation }}<span>仅描述观测，不推断变化原因。</span></p></div>
        </section>
      </template>
      <section class="c-next" aria-label="下一步操作"><a class="c-analysis-link" href="#traffic">查看交通分析 <span aria-hidden="true">↗</span></a><a href="#prediction">查看智能预测</a><a href="#management">管理城市数据</a><p v-if="dataset?.predictionAvailable">预测依据已发布模型，数据截止 {{ dataset.predictionCutoff?.slice(0, 10) }} UTC（不含）。</p></section>
      <section v-if="dataset" class="c-provenance" aria-label="数据来源"><p>来源：{{ source }}<span v-if="metrics?.dataAsOf"> · 窗口数据截止 <time data-testid="data-as-of">{{ timestamp(metrics.dataAsOf) }} UTC</time></span></p><details><summary>数据范围与逐日数值</summary><div class="c-data-content"><p>数据集：{{ dataset.datasetId }} / {{ dataset.sourceType }}</p><p>城市观测覆盖：{{ timestamp(dataset.levels.CITY.firstObservedAt) }} 至 {{ timestamp(dataset.levels.CITY.lastObservedAt) }} UTC。</p><p>区域观测 {{ dataset.levels.REGION.sampleCount }} 条，道路观测 {{ dataset.levels.ROAD.sampleCount }} 条。城市均值不代表单条道路。</p><p>{{ dataset.sourceType === 'synthetic_test' ? '原创合成数据仅用于演示，不能据此判断真实城市交通或预测准确率。' : '来源及许可为数据库登记信息，不代表外部授权已核实。' }}</p><div v-if="summary" class="c-table-scroll" tabindex="0"><table><thead><tr><th>日期 UTC</th><th>星期</th><th>速度 km/h</th><th>拥堵 / 10</th><th>观测 / 条</th></tr></thead><tbody><tr v-for="row in items" :key="row.bucket"><td>{{ row.bucket.slice(0, 10) }}</td><td>{{ weekday(row.bucket).label }}</td><td>{{ number(row.metrics.avgSpeedKmh) }}</td><td>{{ number(row.metrics.congestionIndex) }}</td><td>{{ row.metrics.sampleCount }}</td></tr></tbody></table></div></div></details></section>
    </component>
  </div>
</template>

<style scoped>
.commute-c { --c-ink:#20383e; --c-muted:#53696d; --c-green:#176b6b; --c-line:#d4dfdc; display:grid; grid-template-columns:196px minmax(0,1fr); min-height:100vh; background:#f3f6f5; color:var(--c-ink); font:16px/1.6 "Microsoft YaHei","PingFang SC","Segoe UI",sans-serif; font-variant-numeric:tabular-nums; }
.commute-c.embedded { display:block; min-height:0; background:transparent; }
.embedded .c-main { padding:0; max-width:none; }
.commute-c * { box-sizing:border-box; }
.commute-c a { text-decoration:none; color:inherit; }
.commute-c h1,.commute-c h2,.commute-c p { margin:0; letter-spacing:normal; }
.commute-c h1 { font-size:38px; font-weight:650; line-height:1.4; }
.commute-c h2 { font-size:18px; font-weight:600; }
.commute-c p { line-height:1.6; }
.commute-c small { font-size:14px; }
.commute-c :is(button,input,select) { min-width:0; min-height:42px; font:inherit; font-size:15px; color:var(--c-ink); background:#fff; border:1px solid #b9ccc6; border-radius:5px; padding:8px 12px; }
.commute-c button { cursor:pointer; }
.commute-c button:disabled { opacity:.6; cursor:default; }
.commute-c :is(a,button,input,select,summary,[tabindex]):focus-visible,.commute-c input:focus-within { outline:3px solid #176b6b; outline-offset:3px; }
.commute-c button:hover:not(:disabled) { background:#e6f1ec; border-color:#176b6b; }
.c-navigation { border-right:1px solid var(--c-line); background:#eaf0ed; padding:34px 20px; display:flex; flex-direction:column; gap:48px; }
.c-brand { display:flex; align-items:center; gap:12px; font-size:21px; font-weight:600; }
.c-brand svg { flex:none; width:28px; height:32px; stroke:#176b6b; fill:none; stroke-width:1.8; }
.c-brand small { display:block; font-size:13px; color:var(--c-muted); font-weight:400; margin-top:4px; }
.c-navigation nav { display:grid; gap:12px; }
.c-navigation nav a { display:block; padding:12px 16px; font-size:16px; border-radius:5px; }
.c-navigation nav a[aria-current] { background:#176b6b; color:#fff; font-weight:600; }
.c-navigation nav a:hover { outline:1px solid #80a59a; }
.c-preview-tools { margin-top:20px; padding-top:18px; border-top:1px solid #c9d9d2; display:flex; flex-wrap:wrap; gap:14px; font-size:13px; color:var(--c-muted); }
.c-preview-tools > span { width:100%; }
.c-preview-tools a[aria-current] { color:#176b6b; text-decoration:underline; text-underline-offset:5px; }
.c-main { width:100%; min-width:0; max-width:1660px; padding:30px 44px 24px; margin:0 auto; }
.c-heading { display:flex; justify-content:space-between; align-items:center; gap:20px; }
.c-heading p { margin-top:4px; font-size:15px; color:var(--c-muted); }
.c-source { padding:5px 10px; font-size:14px; color:#805323; background:#f4ead5; border-left:3px solid #af7b39; white-space:nowrap; }
.c-filters { display:flex; align-items:center; flex-wrap:wrap; gap:10px; padding:18px 0 20px; margin-bottom:22px; border-bottom:1px solid var(--c-line); }
.c-period-label { margin-right:10px; font-size:16px; }
.c-period-label small { margin-left:5px; color:var(--c-muted); }
.c-window-rule { color:var(--c-muted); }
.c-filters > label { position:relative; }
.c-filters > label > span { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
.c-filters input { width:176px; }
.c-filters .c-primary { color:#fff; background:#176b6b; border-color:#176b6b; margin-left:5px; }
.c-filters .c-primary:hover:not(:disabled) { color:#fff; background:#125858; }
.c-picker { position:relative; margin-left:auto; font-size:14px; }
.c-picker summary { padding:9px 0 9px 12px; }
.c-picker > div { position:absolute; right:0; top:46px; z-index:5; width:330px; padding:20px; border:1px solid var(--c-line); background:#fff; border-radius:7px; box-shadow:0 8px 24px #20383e12; display:grid; gap:14px; }
.c-picker label { display:grid; gap:6px; }
.c-picker select { width:100%; }
.c-metrics { display:grid; grid-template-columns:minmax(240px,1.25fr) minmax(200px,1fr) minmax(160px,.8fr); gap:40px; max-width:1060px; margin:0 0 26px; align-items:end; }
.c-metrics h2 { font-size:16px; font-weight:500; }
.c-metrics p { display:flex; align-items:baseline; gap:12px; margin:5px 0 3px; }
.c-metrics strong { font:600 52px/1.15 "Segoe UI","Microsoft YaHei",sans-serif; letter-spacing:-1px; }
.c-metrics .c-speed strong { color:#176b6b; font-size:60px; }
.c-metrics .c-count strong { font-size:42px; }
.c-metrics p span,.c-metrics small { font-size:14px; color:var(--c-muted); }
.c-profile { background:#fff; border-radius:9px; padding:23px 26px 0; }
.c-profile-heading { display:flex; justify-content:space-between; align-items:center; gap:20px; }
.c-profile-heading h2 { font-size:21px; }
.c-profile-heading h2 span { font-size:14px; font-weight:400; }
.c-profile-heading p { color:var(--c-muted); font-size:14px; margin-top:4px; }
.c-legend { display:flex; gap:22px; font-size:14px; color:var(--c-muted); }
.c-legend span { display:flex; align-items:center; gap:8px; white-space:nowrap; }
.c-legend i { display:block; width:17px; height:10px; }
.speed-key { border-top:3px solid #176b6b; transform:translateY(3px); }
.congestion-key { background:#b16d37; border-radius:2px; }
.weekend-key { background:#e6f1ec; border:1px solid #a1c5b5; }
.c-chart-scroll { width:100%; min-width:0; overflow-x:auto; margin-top:12px; }
.c-scroll-hint { display:none; }
.c-chart-scroll :deep(.traffic-chart) { height:360px; min-width:650px; width:100%; overflow:hidden; }
.c-observation { border-top:1px solid #dce6e2; padding:16px 0 18px; display:flex; align-items:baseline; gap:20px; font-size:16px; }
.c-observation > strong { white-space:nowrap; font-weight:600; color:#176b6b; }
.c-observation p { font-size:16px; }
.c-observation p span { display:block; margin-top:4px; color:var(--c-muted); font-size:14px; }
.c-next { display:flex; align-items:center; flex-wrap:wrap; gap:26px; padding:22px 0; }
.c-next a { color:#176b6b; font-size:15px; }
.c-next .c-analysis-link { color:#fff; background:#176b6b; padding:10px 18px; border-radius:5px; }
.c-analysis-link span { margin-left:16px; }
.c-next a:hover { text-decoration:underline; text-underline-offset:4px; }
.c-next p { margin-left:auto; max-width:390px; color:var(--c-muted); font-size:14px; }
.c-provenance { display:flex; justify-content:space-between; gap:12px 24px; flex-wrap:wrap; align-items:baseline; border-top:1px solid var(--c-line); padding-top:14px; color:var(--c-muted); font-size:13px; }
.c-provenance > p { font-size:13px; }
.c-provenance details { width:100%; }
.c-provenance summary { font-size:14px; }
.c-data-content { padding:16px 0; font-size:14px; }
.c-data-content p { margin-bottom:8px; overflow-wrap:anywhere; }
.c-table-scroll { overflow-x:auto; margin-top:16px; }
.c-table-scroll table { min-width:560px; font-size:14px; }
.c-table-scroll th { background:#eaf0ed; color:#53696d; }
.c-table-scroll td,.c-table-scroll th { padding:10px 12px; border-bottom:1px solid var(--c-line); }
.c-state { padding:24px 0; font-size:16px; }
.c-state button { margin-top:12px; }
.c-error { color:#913a2d; }
@media (min-width:1500px) { .c-main { padding-top:38px; } .c-filters { margin-bottom:28px; } .c-profile { margin-top:6px; } }
@media (min-width:901px) and (max-height:850px) { .commute-c { grid-template-columns:176px minmax(0,1fr); } .c-navigation { padding:26px 16px; } .c-main { padding:20px 30px; } .commute-c h1 { font-size:32px; } .c-heading p { font-size:14px; } .c-filters { padding:12px 0 16px; margin-bottom:16px; } .c-metrics { margin-bottom:20px; gap:26px; } .c-metrics .c-speed strong { font-size:48px; } .c-metrics strong { font-size:42px; } .c-metrics .c-count strong { font-size:36px; } .c-profile { padding:16px 20px 0; } .c-chart-scroll :deep(.traffic-chart) { height:280px; } .c-observation { padding:10px 0 12px; gap:16px; } .c-next { padding:16px 0; } .c-next p { max-width:300px; } }
@media (max-width:1100px) { .c-picker { margin-left:0; } .c-next p { margin-left:0; max-width:none; flex-basis:100%; } .c-metrics { grid-template-columns:1.15fr 1fr .8fr; gap:20px; } }
@media (max-width:900px) { .commute-c { display:block; } .c-navigation { padding:18px 22px; gap:20px; } .c-navigation nav { display:flex; flex-wrap:wrap; gap:6px; } .c-navigation nav a { padding:8px 12px; font-size:15px; } .c-preview-tools { margin-top:0; padding-top:12px; gap:18px; } .c-preview-tools > span { width:auto; } .c-main { padding:24px; } .c-profile-heading { align-items:start; } .c-legend { gap:12px; } .c-next { gap:18px; } }
@media (max-width:560px) { .c-main { padding:22px 16px; } .commute-c h1 { font-size:26px; } .c-heading { display:block; } .c-source { display:inline-block; margin-top:12px; } .c-filters { gap:9px; } .c-period-label { width:100%; } .c-filters input { width:148px; font-size:14px; padding-inline:7px; } .c-range-dash { display:none; } .c-window-rule { width:100%; } .c-picker { margin-left:auto; } .c-picker > div { width:310px; right:0; } .c-metrics { grid-template-columns:1fr 1fr; gap:20px 10px; } .c-metrics .c-speed { grid-column:1 / -1; } .c-metrics .c-speed strong { font-size:54px; } .c-metrics strong { font-size:40px; } .c-metrics .c-count strong { font-size:34px; } .c-profile { padding:18px 14px 0; } .c-profile-heading { display:block; } .c-profile-heading h2 { font-size:20px; } .c-legend { margin-top:12px; } .c-scroll-hint { display:block; font-size:14px; color:var(--c-muted); margin-top:12px; } .c-chart-scroll :deep(.traffic-chart) { height:340px; } .c-observation { display:block; } .c-observation p { margin-top:6px; font-size:15px; } .c-next { gap:18px 22px; } .c-provenance > p span { display:block; } }
</style>
