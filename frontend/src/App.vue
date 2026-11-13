<script setup lang="ts">
import { computed, onMounted, onUnmounted, provide, ref } from 'vue'
import { createOverview, overviewKey } from './preview/useOverview'
import { supportsAnalysis } from './api/availability'
import OverviewC from './preview/OverviewC.vue'
import TrafficDashboard from './components/TrafficDashboard.vue'
import PredictionPanel from './components/PredictionPanel.vue'
import OperationsPanel from './components/OperationsPanel.vue'
import WarehousePanel from './components/WarehousePanel.vue'
import './workbench.css'
const pages = [{ id:'overview',label:'总览首页' },{id:'traffic',label:'交通分析'},{id:'prediction',label:'智能预测'},{id:'management',label:'数据管理'},{id:'screen',label:'全屏大屏'}]
const readPage = () => pages.some(p => p.id === location.hash.slice(1)) ? location.hash.slice(1) : 'overview'
const active = ref(readPage()), state = createOverview({ syncUrl:false, autoLoad:false })
provide(overviewKey, state)
const { cities, cityId, datasetId, from, to, city, datasets, dataset, summary, catalogBusy, busy, problem, catalogProblem, notice } = state
const visibleProblem = computed(() => active.value==='overview' ? problem.value : catalogProblem.value)
const heading = computed(() => active.value === 'overview' ? city.value?.name ?? '城市交通总览' : pages.find(p => p.id === active.value)!.label)
const source = computed(() => dataset.value?.sourceType === 'synthetic_test' ? '合成演示数据' : '登记来源数据')
const warehouse = ref(false), fullscreenError = ref('')
let search = location.search, disposed = false, urlGeneration = 0
function writeUrl(push = true) {
  const url = new URL(location.href)
  for (const [k,v] of Object.entries({city:cityId.value,dataset:datasetId.value,from:from.value,to:to.value})) { if(v) url.searchParams.set(k,v); else url.searchParams.delete(k) }
  url.hash = active.value
  if (url.href !== location.href) history[push ? 'pushState' : 'replaceState'](null,'',url)
  search = url.search
}
async function change(kind: 'city'|'dataset'|'dates'|'refresh', id='') {
  notice.value = ''
  if (kind === 'city') state.chooseCity(id)
  else if (kind === 'dataset') state.chooseDataset()
  else if (kind === 'dates') void state.load()
  else await state.refresh()
  if (!disposed) writeUrl()
}
async function locationChanged() {
  active.value = readPage()
  if (search !== location.search) {
    const generation = ++urlGeneration
    search = location.search
    await state.restore(new URLSearchParams(search))
    if (!disposed && generation === urlGeneration) writeUrl(false)
  }
}
function navigate(id:string) { if(active.value==='screen' && id!=='screen' && document.fullscreenElement) void document.exitFullscreen().catch(()=>{}); active.value=id; writeUrl(); window.scrollTo({top:0,behavior:'instant'}) }
async function imported(value:{cityId:string;datasetId:string; target?:string}) {
  await state.refresh(); state.chooseCity(value.cityId); datasetId.value=value.datasetId; state.chooseDataset()
  active.value=value.target === 'prediction' ? 'prediction' : 'traffic'; writeUrl()
}
async function fullscreen() { fullscreenError.value=''; try { if(document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen() } catch { fullscreenError.value='浏览器未允许全屏，仍可使用当前大屏视图。' } }
onMounted(async()=>{ window.addEventListener('hashchange',locationChanged); window.addEventListener('popstate',locationChanged); await state.refresh(); if(!disposed) writeUrl(false) })
onUnmounted(()=>{ disposed=true; window.removeEventListener('hashchange',locationChanged); window.removeEventListener('popstate',locationChanged) })
</script>
<template>
  <div class="product-shell" :class="{ 'screen-mode':active==='screen' }">
    <aside class="product-nav">
<a href="#overview" class="product-brand" @click.prevent="navigate('overview')">
<svg viewBox="0 0 30 32" aria-hidden="true">
<path d="M3 30V8l12-6 12 6v22M10 30V14l5-3 5 3v16M15 20v5"/>
</svg>
<span>城市交通<small>分析与预测</small>
</span>
</a>
<nav aria-label="主要功能">
<button v-for="p in pages" :key="p.id" :aria-current="active===p.id?'page':undefined" @click="navigate(p.id)">{{ p.label }}</button>
</nav>
<p class="nav-foot">城市观测 · 历史与预测</p>
</aside>
    <main class="product-main">
      <header class="product-heading">
<div>
<h1>{{ heading }}</h1>
<p>{{ active==='overview'?'城市级交通观测':active==='management'?'上传、确认来源与质量，再导入城市观测':city?.name ?? '等待城市目录' }}</p>
</div>
<div>
<span v-if="dataset" class="product-source">{{ source }}</span>
<template v-if="active==='screen'">
<button @click="fullscreen">全屏 / 退出</button>
<button @click="navigate('overview')">返回总览</button>
</template>
</div>
</header>
      <section v-show="active!=='screen'" class="shared-context" aria-label="分析条件">
        <label>当前城市<select :value="cityId" aria-label="城市选择" :disabled="catalogBusy || !cities.length" @change="change('city',($event.target as HTMLSelectElement).value)">
<option v-if="!cities.length" value="">暂无可选城市</option>
<option v-for="c in cities" :value="c.id" :key="c.id">{{c.name}}</option>
</select>
</label>
        <label class="dataset-picker">数据集<select v-model="datasetId" aria-label="数据集选择" :disabled="catalogBusy || !datasets.length" @change="change('dataset')">
<option v-for="d in datasets" :value="d.datasetId" :key="d.datasetId">{{d.datasetId}}</option>
</select>
</label>
        <template v-if="['overview','traffic','screen'].includes(active)">
<label>起始日期 UTC<input v-model="from" type="date" aria-label="起始日期" :disabled="catalogBusy || !dataset" @change="change('dates')">
</label>
<label>结束日期（不含）<input v-model="to" type="date" aria-label="结束日期" :disabled="catalogBusy || !dataset" @change="change('dates')">
</label>
</template>
        <button class="primary-action" :disabled="catalogBusy || busy" @click="change('refresh')">{{catalogBusy || busy?'读取中…':'刷新数据'}}</button>
      </section>
      <div v-if="active==='screen' && dataset" class="screen-context"><strong>{{ city?.name }}</strong><span>{{ datasetId }} · {{ source }}</span><span>分析时段 {{ from }} 至 {{ to }}（不含）UTC</span><button @click="navigate('traffic')">调整分析条件</button></div>
      <p v-if="notice" class="context-notice" role="status">{{notice}}</p>
<p v-if="fullscreenError" role="status">{{fullscreenError}}</p>
      <template v-if="active!=='management'">
        <p v-if="catalogBusy" class="shared-state" role="status">正在读取城市及有效观测范围…</p>
        <div v-else-if="visibleProblem" class="shared-state failure" role="alert">
<strong>数据连接暂不可用</strong>
<p>{{visibleProblem}}</p>
<button @click="change('refresh')">重试连接</button>
</div>
        <p v-else-if="!dataset" class="shared-state" role="status">暂无可分析数据，请刷新城市目录。</p>
        <template v-else-if="city && supportsAnalysis(dataset)">
          <OverviewC v-if="active==='overview'" embedded />
          <div :class="{ 'presentation-stage': active==='screen' }"><TrafficDashboard v-if="['traffic','screen'].includes(active)" :key="cityId+'/'+datasetId" :city-id="cityId" :city-name="city.name" :availability="dataset" :view="active==='screen'?'screen':'analysis'" :date-window="{from,to}" @window-changed="from=$event.from;to=$event.to;change('dates')" />
<PredictionPanel v-if="active==='screen'" :key="'screen/'+cityId+'/'+datasetId" :city-id="cityId" :dataset-id="datasetId" compact /></div>
          <template v-if="active==='prediction'">
<p class="prediction-window-note">当前城市与数据集沿用分析选择。预测窗口由已发布模型的数据截止日决定，不采用统计页的日期筛选。</p>
<PredictionPanel :key="cityId+'/'+datasetId" :city-id="cityId" :dataset-id="datasetId" />
</template>
          <details v-if="active==='traffic'" class="warehouse-entry">
<summary @click="warehouse=true">数仓快照与同窗比较</summary>
<WarehousePanel v-if="warehouse" :city-id="cityId" :dataset-id="datasetId" />
</details>
        </template>
        <p v-else class="shared-state">该数据集仅作目录登记，暂无允许公开读取的交通统计或预测。</p>
      </template>
      <KeepAlive>
<OperationsPanel v-if="active==='management'" @imported="imported" />
</KeepAlive>
    </main>
  </div>
</template>
