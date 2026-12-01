<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { createOverview } from './preview/useOverview'
import { supportsAnalysis } from './api/availability'
import TrafficDashboard from './components/TrafficDashboard.vue'
import PredictionPanel from './components/PredictionPanel.vue'
import OperationsPanel from './components/OperationsPanel.vue'
import WarehousePanel from './components/WarehousePanel.vue'
import TeacherWorkbench from './components/TeacherWorkbench.vue'
import ReproductionRecords from './components/ReproductionRecords.vue'
import { reproductionRequest, type ReproductionDataset } from './api/reproduction'
import './workbench.css'
const pages = [{id:'traffic',label:'交通分析'},{id:'prediction',label:'智能预测'},{id:'management',label:'数据管理'},{id:'screen',label:'运行大屏'}]
const readPage = () => [...pages.map(p => p.id), 'screen'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'traffic'
const active = ref(readPage()), state = createOverview({ syncUrl:false, autoLoad:false, statistics:false })
const { cities, cityId, datasetId, from, to, city, datasets, dataset, catalogBusy, busy, catalogProblem, notice } = state
const visibleProblem = catalogProblem
const heading = computed(() => active.value === 'screen' ? '交通大屏' : pages.find(p => p.id === active.value)?.label ?? '交通分析')
const warehouse = ref(false), fullscreenError = ref('')
const preferReproduction=!new URLSearchParams(location.search).has('city')
const reproductionCatalog=ref<ReproductionDataset[]>([]), reproductionId=ref(new URLSearchParams(location.search).get('reproduction')??'')
const reproductionDataset=computed(()=>reproductionCatalog.value.find(d=>d.id===reproductionId.value))
function currentReproductionId(id:string) {return reproductionCatalog.value.find(d=>d.id===id)?.id??reproductionCatalog.value.find(d=>d.logicalDatasetId===id)?.id??id}
async function loadReproductionCatalog() {
  try {
    reproductionCatalog.value=(await reproductionRequest('reproduction/catalog')).datasets??[]
    if(reproductionId.value) reproductionId.value=currentReproductionId(reproductionId.value)
    if(preferReproduction&&!reproductionId.value) reproductionId.value=(reproductionCatalog.value.find(d=>(d.logicalDatasetId??d.id)==='REF_68c77e15513256_HISTORY')??reproductionCatalog.value.find(d=>d.id.startsWith('REF_')&&d.id.includes('HISTORY'))??reproductionCatalog.value[0])?.id??''
  } catch { /* The original city catalog remains available when no new datasets have been loaded. */ }
}
function chooseReproduction() {writeUrl()}
function reproductionImported() {void loadReproductionCatalog().then(()=>{if(!disposed)writeUrl(false)})}
function openReproduction(value:{datasetId:string;target?:string}) {reproductionId.value=currentReproductionId(value.datasetId);active.value=value.target==='prediction'?'prediction':'traffic';writeUrl()}
let search = location.search, disposed = false, urlGeneration = 0
function writeUrl(push = true) {
  const url = new URL(location.href)
  if(reproductionId.value) url.searchParams.set('reproduction',reproductionId.value);else url.searchParams.delete('reproduction')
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
  // PreviewRoot owns the historical design routes and will unmount this shell.
  if (/^#preview-[abc]$/.test(location.hash)) return
  const next = readPage()
  if (active.value === 'screen' && next !== 'screen' && document.fullscreenElement) void document.exitFullscreen().catch(()=>{})
  active.value = next
  if (search !== location.search) {
    reproductionId.value=currentReproductionId(new URLSearchParams(location.search).get('reproduction')??'')
    const generation = ++urlGeneration
    search = location.search
    await state.restore(new URLSearchParams(search))
    if (!disposed && generation === urlGeneration) writeUrl(false)
  } else writeUrl(false)
}
function navigate(id:string) { if(active.value==='screen' && id!=='screen' && document.fullscreenElement) void document.exitFullscreen().catch(()=>{}); active.value=id; writeUrl(); window.scrollTo({top:0,behavior:'instant'}) }
async function imported(value:{cityId:string;datasetId:string; target?:string}) {
  reproductionId.value=''
  await state.refresh(); state.chooseCity(value.cityId); datasetId.value=value.datasetId; state.chooseDataset()
  active.value=value.target === 'prediction' ? 'prediction' : 'traffic'; writeUrl()
}
async function fullscreen() { fullscreenError.value=''; try { if(document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen() } catch { fullscreenError.value='浏览器未允许全屏，仍可使用当前大屏视图。' } }
onMounted(async()=>{ window.addEventListener('hashchange',locationChanged); window.addEventListener('popstate',locationChanged); window.addEventListener('commute-reproduction-imported',reproductionImported); void loadReproductionCatalog().then(()=>{if(!disposed)writeUrl(false)}); await state.refresh(); if(!disposed) writeUrl(false) })
onUnmounted(()=>{ disposed=true; window.removeEventListener('hashchange',locationChanged); window.removeEventListener('popstate',locationChanged);window.removeEventListener('commute-reproduction-imported',reproductionImported) })
</script>
<template>
  <div class="product-shell" :class="{ 'screen-mode':active==='screen' }">
    <aside class="product-nav">
<a href="#traffic" class="product-brand" @click.prevent="navigate('traffic')">
<svg viewBox="0 0 30 32" aria-hidden="true">
<path d="M3 30V8l12-6 12 6v22M10 30V14l5-3 5 3v16M15 20v5"/>
</svg>
<span>城市交通<small>分析与预测</small>
</span>
</a>
<nav aria-label="主要功能">
<button v-for="p in pages" :key="p.id" :class="{ 'screen-entry':p.id==='screen' }" :aria-current="active===p.id?'page':undefined" @click="navigate(p.id)">{{ p.label }}</button>
</nav>
<p class="nav-foot">城市观测 · 历史与预测</p>
</aside>
    <main class="product-main">
      <header class="product-heading">
<div>
<h1>{{ heading }}</h1>
<p>{{ active==='management'?'上传数据与查看导入任务':reproductionDataset?.cityName??city?.name ?? '等待城市目录' }}</p>
</div>
<div>
<template v-if="active==='screen'">
<button @click="fullscreen">全屏 / 退出</button>
<button @click="navigate('traffic')">返回分析</button>
</template>
</div>
</header>
      <section v-if="reproductionCatalog.length" class="shared-context reproduction-source" aria-label="数据来源选择">
        <label>分析数据<select v-model="reproductionId" aria-label="分析数据" @change="chooseReproduction"><option v-for="d in reproductionCatalog" :key="d.id" :value="d.id">{{d.cityName}} · {{d.name}}</option><option value="">原城市目录</option></select></label>
        <span v-if="reproductionDataset">{{reproductionDataset.minDate?.slice(0,10)}} 至 {{reproductionDataset.maxDate?.slice(0,10)}} · {{reproductionDataset.observationCount?.toLocaleString()}} 条</span>
      </section>
      <section v-show="active!=='screen'&&!reproductionDataset" class="shared-context" aria-label="分析条件">
        <label>当前城市<select :value="cityId" aria-label="城市选择" :disabled="catalogBusy || !cities.length" @change="change('city',($event.target as HTMLSelectElement).value)">
<option v-if="!cities.length" value="">暂无可选城市</option>
<option v-for="c in cities" :value="c.id" :key="c.id">{{c.name}}</option>
</select>
</label>
        <label class="dataset-picker">数据集<select v-model="datasetId" aria-label="数据集选择" :disabled="catalogBusy || !datasets.length" @change="change('dataset')">
<option v-for="d in datasets" :value="d.datasetId" :key="d.datasetId">{{d.datasetId}}</option>
</select>
</label>
        <template v-if="['traffic','screen'].includes(active)">
<label>起始日期 UTC<input v-model="from" type="date" aria-label="起始日期" :disabled="catalogBusy || !dataset" @change="change('dates')">
</label>
<label>结束日期（不含）<input v-model="to" type="date" aria-label="结束日期" :disabled="catalogBusy || !dataset" @change="change('dates')">
</label>
</template>
        <button class="primary-action" :disabled="catalogBusy || busy" @click="change('refresh')">{{catalogBusy || busy?'读取中…':'刷新数据'}}</button>
      </section>
      <div v-if="active==='screen' && dataset&&!reproductionDataset" class="screen-context"><strong>{{ city?.name }}</strong><span>{{ datasetId }}</span><span>分析时段 {{ from }} 至 {{ to }}（不含）UTC</span><button @click="navigate('traffic')">调整分析条件</button></div>
      <p v-if="notice" class="context-notice" role="status">{{notice}}</p>
<p v-if="fullscreenError" role="status">{{fullscreenError}}</p>
      <TeacherWorkbench v-if="reproductionDataset&&active!=='management'" :dataset="reproductionDataset" :view="active" @open="openReproduction" @prediction="navigate('prediction')" />
      <template v-else-if="active!=='management'">
        <p v-if="catalogBusy" class="shared-state" role="status">正在读取城市及有效观测范围…</p>
        <div v-else-if="visibleProblem" class="shared-state failure" role="alert">
<strong>数据连接暂不可用</strong>
<p>{{visibleProblem}}</p>
<button @click="change('refresh')">重试连接</button>
</div>
        <p v-else-if="!dataset" class="shared-state" role="status">暂无可分析数据，请刷新城市目录。</p>
        <template v-else-if="city && supportsAnalysis(dataset)">
          <div :class="{ 'presentation-stage': active==='screen' }"><TrafficDashboard v-if="['traffic','screen'].includes(active)" :key="cityId+'/'+datasetId" :city-id="cityId" :city-name="city.name" :availability="dataset" :view="active==='screen'?'screen':'analysis'" :date-window="{from,to}" @prediction="navigate('prediction')" @window-changed="from=$event.from;to=$event.to;change('dates')" />
<PredictionPanel v-if="active==='screen'" :key="'screen/'+cityId+'/'+datasetId" :city-id="cityId" :dataset-id="datasetId" compact /></div>
          <template v-if="active==='prediction'">

<PredictionPanel :key="cityId+'/'+datasetId" :city-id="cityId" :dataset-id="datasetId" />
</template>
          <details v-if="active==='traffic'" class="warehouse-entry">
<summary @click="warehouse=true">数仓快照与同窗比较</summary>
<WarehousePanel v-if="warehouse" :city-id="cityId" :dataset-id="datasetId" />
</details>
        </template>
        <p v-else class="shared-state">暂无交通数据，请选择其他数据集。</p>
      </template>
      <KeepAlive>
<OperationsPanel v-if="active==='management'" @imported="imported" />
</KeepAlive>
      <ReproductionRecords v-if="active==='management'&&reproductionCatalog.length" :datasets="reproductionCatalog" :current-dataset="reproductionId" @open="openReproduction" />
    </main>
  </div>
</template>
