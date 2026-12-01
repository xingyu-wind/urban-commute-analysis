<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import TrafficChart from './TrafficChart.vue'
import { reproductionRequest, jsonBody, type ReproductionDataset } from '../api/reproduction'
import { matchesRoadSelection, type SpatialKind } from '../reproductionSelection'
const props = defineProps<{ dataset: ReproductionDataset; view: string }>()
const emit = defineEmits<{ prediction: [];open:[value:{datasetId:string;target?:string}] }>()
const analysis = ref<any>(null), forecast = ref<any>(null), error = ref(''), taskMessage = ref(''), busy = ref(false), training = ref(false)
const warehouse=ref<any>(null), warehouseProblem=ref(''), warehouseTopic=ref('daily')
const from = ref(''), to = ref(''), selected = ref(''), zoom = ref(1), panX = ref(0), panY = ref(0), heat = ref(true), mapLayer = ref('roads'), forecastTarget = ref('')
const selectedType = ref<SpatialKind>('REGION')
function clearSelection() { selected.value=''; selectedType.value='REGION' }
function selectSpatial(kind: SpatialKind, id: string) {
  if (selectedType.value===kind && selected.value===id) clearSelection()
  else { selectedType.value=kind; selected.value=id }
}
function spatialSelected(kind: SpatialKind, id: string) { return selectedType.value===kind && selected.value===id }
let generation = 0, timer: ReturnType<typeof setTimeout> | undefined
const rows = (key: string): any[] => Array.isArray(analysis.value?.[key]) ? analysis.value[key] : []
const fmt = (value: unknown, digits = 2) => typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString('zh-CN', { maximumFractionDigits: digits }) : '—'
async function load() {
  const current = ++generation; busy.value = true; error.value = ''
  try {
    const result = await reproductionRequest(`reproduction/analysis?${new URLSearchParams({datasetId:props.dataset.id,from:from.value,to:to.value})}`)
    if (current === generation) { analysis.value = result;clearSelection();mapLayer.value=result.roads?.length?'roads':'regions'; sessionStorage.setItem('traffic-window:'+props.dataset.id, JSON.stringify({from:from.value,to:to.value})) }
  } catch(e) { if (current === generation) error.value = e instanceof Error ? e.message : '分析读取失败' }
  finally { if (current === generation) busy.value = false }
}
async function loadForecast() {
  const id = props.dataset.id, target=forecastTarget.value
  try {
    const result = await reproductionRequest(`reproduction/forecast?${new URLSearchParams({datasetId:id,...(target?{targetId:target}:{})})}`)
    if (id !== props.dataset.id || target !== forecastTarget.value) return
    forecast.value = result
    const active = (result.tasks ?? []).some((t:any) => ['WAITING','PENDING','QUEUED','RUNNING'].includes(t.status))
    training.value = active
    if (active) timer = setTimeout(loadForecast, 2000)
  } catch(e) { taskMessage.value = e instanceof Error ? e.message : '预测读取失败' }
}
async function loadWarehouse(){
  const id=props.dataset.id;warehouseProblem.value=''
  try{const value=await reproductionRequest(`reproduction/warehouse?datasetId=${encodeURIComponent(id)}`);if(id===props.dataset.id)warehouse.value=value}
  catch(e){if(id===props.dataset.id)warehouseProblem.value=e instanceof Error?e.message:'数仓结果读取失败'}
}
async function train(retryId?:string) {
  if (training.value) return
  training.value = true; taskMessage.value = ''
  try {
    await reproductionRequest(retryId ? `operations/reproduction/tasks/${encodeURIComponent(retryId)}/retry` : 'operations/reproduction/forecast', jsonBody({datasetId:props.dataset.id,...(forecastTarget.value?{targetId:forecastTarget.value}:{})}))
    taskMessage.value = '训练任务已提交。'; await loadForecast()
  } catch(e) { training.value=false; taskMessage.value=e instanceof Error?e.message:'训练提交失败' }
}
watch(()=>props.dataset.id,()=>{ clearTimeout(timer); analysis.value=null; forecast.value=null; warehouse.value=null; clearSelection(); zoom.value=1; panX.value=0;panY.value=0;forecastTarget.value='';taskMessage.value=''; let saved:any={};try{saved=JSON.parse(sessionStorage.getItem('traffic-window:'+props.dataset.id)??(props.dataset.logicalDatasetId?sessionStorage.getItem('traffic-window:'+props.dataset.logicalDatasetId):null)??'{}')}catch{} from.value=saved.from??props.dataset.minDate?.slice(0,10)??'';to.value=saved.to??props.dataset.maxDate?.slice(0,10)??''; void load(); void loadForecast();void loadWarehouse() },{immediate:true})
watch(forecastTarget,()=>{clearTimeout(timer);forecast.value=null;void loadForecast()})
onUnmounted(()=>{generation++; clearTimeout(timer)})
const summary = computed(()=>analysis.value?.summary??{})
const metricLabel=computed(()=>({congestionIndex:'参考拥堵指数',speedKmh:'平均速度',volume:'平均小时流量'}[props.dataset.metric]??props.dataset.metric))
const mileageRatio = computed(()=>{
  if(summary.value.congestedMileageRatio!=null)return summary.value.congestedMileageRatio
  const values=Array.isArray(analysis.value?.mileage)?analysis.value.mileage:[]
  const total=values.reduce((sum:number,r:any)=>sum+(r.totalKm??0),0)
  return total?values.reduce((sum:number,r:any)=>sum+(r.congestedKm??0),0)/total:null
})
const chartText=computed(()=>props.view==='screen'?'#c7ded6':'#48695e')
const chartColors=computed(()=>props.view==='screen'?['#7fcab9','#e5bb72']:['#176b6b','#b47828'])
function chart(key:string, labelKey:string, label:string, kind='line',valueKey='value') {
  let values=rows(key)
  if(key==='daily'&&values.length){const byDate=new Map(values.map(r=>[r.date,r]));const stamps=values.map(r=>r.date).sort();const start=Date.parse(stamps[0]+'T00:00:00Z'),end=Date.parse(stamps[stamps.length-1]+'T00:00:00Z');if(Number.isFinite(start)&&Number.isFinite(end)&&(end-start)/86400000<=10000){values=[];for(let stamp=start;stamp<=end;stamp+=86400000){const date=new Date(stamp).toISOString().slice(0,10);values.push(byDate.get(date)??{date,value:null,speed:null,count:null})}}}
  return {animation:false,aria:{enabled:true},textStyle:{color:chartText.value},color:chartColors.value,tooltip:{trigger:'axis',confine:true},grid:{left:55,right:20,top:35,bottom:45},xAxis:{type:'category',data:values.map(r=>r[labelKey]??r.name??r.date??r.period??r.hour),axisLabel:{hideOverlap:true,color:chartText.value}},yAxis:{type:'value',name:valueKey==='count'?'个':props.dataset.unit,scale:true,axisLabel:{color:chartText.value},nameTextStyle:{color:chartText.value}},series:[{name:label,type:kind,data:values.map(r=>key==='regions'?{id:r.id,value:r.value??r.speed??null}:valueKey==='count'?r.count:r.value??r.speed??null),connectNulls:false,symbolSize:4}]} as any
}
const mapKind=computed<SpatialKind>(()=>mapLayer.value==='regions'?'REGION':'ROAD')
const mapPoints = computed(()=>(mapLayer.value==='regions'?rows('regions'):[...rows('map'), ...rows('roads').filter(r=>!rows('map').length)]).filter(r=>Number.isFinite(r.longitude)&&Number.isFinite(r.latitude)))
function coordinates(r:any):number[][] {const c=r.coordinates??r.geometry?.coordinates;return Array.isArray(c)&&Array.isArray(c[0])?c:[]}
function polyline(r:any){return coordinates(r).map(([lon,lat])=>{const p=xy(lon!,lat!);return `${p.x},${p.y}`}).join(' ')}
const bounds = computed(()=>{
  const points=mapPoints.value.flatMap(r=>[{x:r.longitude,y:r.latitude},...coordinates(r).map(([x,y])=>({x:x!,y:y!})),...(Number.isFinite(r.endLongitude)&&Number.isFinite(r.endLatitude)?[{x:r.endLongitude,y:r.endLatitude}]:[])])
  const xs=points.map(p=>p.x),ys=points.map(p=>p.y)
  return {minX:Math.min(...xs),maxX:Math.max(...xs),minY:Math.min(...ys),maxY:Math.max(...ys)}
})
function xy(lon:number,lat:number) {const b=bounds.value;return {x:40+(lon-b.minX)/(b.maxX-b.minX||1)*920,y:440-(lat-b.minY)/(b.maxY-b.minY||1)*400}}
const severeSpeed=computed(()=>analysis.value?.dataset?.severeSpeedKmh??16.09344),congestedSpeed=computed(()=>analysis.value?.dataset?.congestedSpeedKmh??32.18688)
const mapColor=(r:any)=>r.speed!=null?(r.speed<severeSpeed.value?'#ba4e40':r.speed<congestedSpeed.value?'#b47828':'#20817a'):'#176b6b'
const hourlyOption=computed(()=>{const values=rows('hourlyWeekdays');if(!values.length)return chart('hourly','hour','小时指标');const hours=[...new Set(values.map(r=>String(r.hour).padStart(2,'0')))].sort();return {animation:false,aria:{enabled:true},textStyle:{color:chartText.value},color:chartColors.value,legend:{top:0,left:'center',textStyle:{color:chartText.value},data:['工作日','周末']},tooltip:{trigger:'axis',confine:true},grid:{left:55,right:20,top:45,bottom:45},xAxis:{type:'category',data:hours,axisLabel:{color:chartText.value}},yAxis:{type:'value',name:props.dataset.unit,scale:true,axisLabel:{color:chartText.value},nameTextStyle:{color:chartText.value}},series:['工作日','周末'].map(kind=>({name:kind,type:'line',connectNulls:false,data:hours.map(h=>values.find(r=>r.kind===kind&&String(r.hour).padStart(2,'0')===h)?.value??null)}))} as any})
let drag:{x:number;y:number;left:number;top:number}|null=null
function beginPan(e:PointerEvent){if(e.button!==0||(e.target as Element).closest('[role=button]'))return;const el=e.currentTarget as SVGSVGElement;drag={x:e.clientX,y:e.clientY,left:panX.value,top:panY.value};el.setPointerCapture(e.pointerId)}
function movePan(e:PointerEvent){if(!drag)return;const el=e.currentTarget as SVGSVGElement,scale=1000/el.getBoundingClientRect().width;panX.value=drag.left+(e.clientX-drag.x)*scale;panY.value=drag.top+(e.clientY-drag.y)*scale}
function endPan(){drag=null}
const modelLabel=(name:string)=>({naive:'末值基线',seasonal7:'七日基线',random_forest:'随机森林',xgboost:'XGBoost'}[name]??name)
const statusLabel=(status:string)=>({WAITING:'等待训练',PENDING:'等待训练',QUEUED:'等待训练',RUNNING:'正在训练',SUCCEEDED:'训练完成',FAILED:'训练失败'}[status]??status)
const release=computed(()=>forecast.value?.release)
const predictions=computed(()=>release.value?.predictions??release.value?.forecast??[])
const evaluations=computed(()=>release.value?.evaluations??['validation','test'].flatMap(split=>Object.entries(release.value?.evaluation?.[split]??{}).map(([modelName,metrics])=>({modelName,split,...(metrics as object)}))))
const history=computed(()=>release.value?.history??[])
const predictionOption=computed(()=>({animation:false,textStyle:{color:chartText.value},tooltip:{trigger:'axis',confine:true},legend:{top:0,left:'center',textStyle:{color:chartText.value},data:['历史观测','七日预测']},grid:{left:55,right:20,top:40,bottom:45},xAxis:{type:'category',data:[...history.value,...predictions.value].map((r:any)=>r.date),axisLabel:{color:chartText.value}},yAxis:{type:'value',scale:true,name:release.value?.unit??props.dataset.unit,axisLabel:{color:chartText.value},nameTextStyle:{color:chartText.value}},series:[{name:'历史观测',type:'line',data:[...history.value.map((r:any)=>r.value),...predictions.value.map(()=>null)],color:chartColors.value[0]},{name:'七日预测',type:'line',data:[...history.value.map(()=>null),...predictions.value.map((r:any)=>r.value)],color:chartColors.value[1],lineStyle:{type:'dashed'}}]} as any))
const tableRoads=computed(()=>rows('roads').filter(r=>matchesRoadSelection(r,selected.value?{kind:selectedType.value,id:selected.value}:null)).slice(0,100))
const selectedName=computed(()=>selected.value?(rows(selectedType.value==='REGION'?'regions':'roads').find(r=>r.id===selected.value)?.name??selected.value):'')
const warehouseRows=computed(()=>Array.isArray(warehouse.value?.items?.[warehouseTopic.value])?warehouse.value.items[warehouseTopic.value]:[])
const warehouseColumns=computed(()=>Object.keys(warehouseRows.value[0]??{}).filter(k=>!['datasetId','cityId'].includes(k)))
const warehouseLabels:Record<string,string>={date:'日期',kind:'日期类型',hour:'当地小时',sampleCount:'采样数',observationCount:'观测行数',speedKmh:'速度 km/h',congestionIndex:'参考拥堵指数',volume:'小时流量',observedAt:'观测时间',observedRoads:'观测路段数',observedLengthKm:'观测里程 km',congestedLengthShare:'拥堵里程比例',severeRoads:'严重拥堵路段数',derivedTravelSeconds:'推导通行秒数',stoppedRoads:'停滞路段数'}
function warehouseValue(value:unknown){return typeof value==='number'?fmt(value,6):value==='WEEKDAY'?'工作日':value==='WEEKEND'?'周末':value??'—'}
</script>
<template>
  <div class="teacher-workbench" :class="{ 'teacher-screen': view==='screen' }" data-testid="teacher-workbench">
    <form v-if="view!=='prediction'" class="teacher-toolbar" @submit.prevent="load">
      <label>起始日期<input v-model="from" type="date" required></label><label>结束日期<input v-model="to" type="date" required></label>
      <span>{{dataset.cityName}} · {{dataset.timezone}} · {{dataset.unit}}</span><button :disabled="busy">{{busy?'读取中…':'查询分析'}}</button><button type="button" @click="emit('prediction')">查看七日预测</button>
    </form>
    <p v-if="error" role="alert">{{error}} <button @click="load">重试</button></p>
    <template v-if="analysis && view!=='prediction'">
      <div class="teacher-metrics" :class="{'screen-metrics':view==='screen'}">
        <article><span>{{metricLabel || '指标均值'}}</span><strong>{{fmt(summary.meanValue??summary.value)}}</strong><small>{{dataset.unit}}</small></article>
        <article v-if="dataset.metric==='speedKmh'"><span>严重拥堵实体</span><strong>{{fmt(summary.severeCount,0)}}</strong><small>个</small></article><article v-else-if="dataset.metric==='volume'"><span>覆盖日期</span><strong>{{fmt(rows('daily').length,0)}}</strong><small>天</small></article><article v-else><span>平均速度</span><strong>{{fmt(summary.meanSpeed??summary.speed)}}</strong><small>km/h</small></article>
        <template v-if="view==='screen'"><article><span>拥堵里程占比</span><strong>{{fmt(mileageRatio==null?null:mileageRatio*100)}}</strong><small>%</small></article><article><span>通行耗时比</span><strong>{{fmt(summary.delayRatio)}}</strong><small>倍</small></article></template><article v-else><span>有效观测</span><strong>{{fmt(summary.observations??summary.count,0)}}</strong><small>条</small></article>
      </div>
      <p v-if="rows('coverage').length" class="topic-coverage"><span v-for="(c,i) in rows('coverage')" :key="i">{{({hourly:'小时规律',roads:'道路观测'} as Record<string,string>)[c.topic]??c.topic}}：{{c.from}} 至 {{c.to}}</span></p><div class="teacher-grid">
        <section class="teacher-topic wide"><h2>每日趋势</h2><TrafficChart v-if="rows('daily').length" :option="chart('daily','date','每日指标')" label="每日交通指标趋势"/><p v-else class="teacher-empty">暂无日级观测</p></section>
        <section v-if="view==='traffic'" class="teacher-topic"><h2>全局慢行区域 Top20</h2><div class="teacher-ranking"><button v-for="(r,i) in rows('slowestRegionsGlobal')" :key="r.datasetId+':'+r.id" @click="emit('open',{datasetId:r.datasetId})"><span>{{i+1}}　{{r.city}} · {{r.name}}</span><strong>{{fmt(r.speed)}} <small>km/h</small></strong></button><p v-if="!rows('slowestRegionsGlobal').length" class="teacher-empty">暂无区域排名</p></div></section><section class="teacher-topic"><h2>最慢区域 Top20</h2><div class="teacher-ranking"><button v-for="(r,i) in rows('slowestRegions').slice(0,20)" :key="r.id??i" @click="selectSpatial('REGION',r.id)" :aria-pressed="spatialSelected('REGION',r.id)"><span>{{i+1}}　{{r.name}}</span><strong>{{fmt(r.speed)}} <small>km/h</small></strong></button><p v-if="!rows('slowestRegions').length" class="teacher-empty">暂无区域观测</p></div></section>
        <section class="teacher-topic"><h2>路网空间分布</h2><div class="map-actions"><label v-if="rows('regions').some(r=>r.coordinateSystem==='WGS84')">空间图层<select v-model="mapLayer" aria-label="空间图层" @change="clearSelection();zoom=1;panX=0;panY=0"><option value="roads" :disabled="!rows('roads').length">道路</option><option value="regions">区域</option></select></label><button @click="zoom=Math.min(zoom+0.5,4)" aria-label="放大地图">＋</button><button @click="zoom=Math.max(zoom-0.5,1)" aria-label="缩小地图">−</button><button @click="zoom=1;panX=0;panY=0;clearSelection()">复位</button><button @click="panX-=80" aria-label="向左平移地图">←</button><button @click="panX+=80" aria-label="向右平移地图">→</button><button @click="heat=!heat" :aria-pressed="heat">热力</button><span>缓行 &lt;{{fmt(congestedSpeed,1)}}　严重 &lt;{{fmt(severeSpeed,1)}} km/h</span></div><div v-if="mapPoints.length" class="teacher-map"><svg viewBox="0 0 1000 480" role="img" aria-label="道路经纬度空间分布，可拖动或选择道路查看指标" @pointerdown="beginPan" @pointermove="movePan" @pointerup="endPan" @pointercancel="endPan"><defs><radialGradient id="traffic-heat"><stop offset="0" stop-color="#bc4d36" stop-opacity=".55"/><stop offset="1" stop-color="#d49c42" stop-opacity="0"/></radialGradient></defs><path v-for="n in 9" :key="'grid-x'+n" :d="`M${n*100} 0V480`" stroke="#cadbd2" stroke-width="1"/><path v-for="n in 4" :key="'grid-y'+n" :d="`M0 ${n*100}H1000`" stroke="#cadbd2" stroke-width="1"/><text x="20" y="25" fill="#527466" font-size="13">{{dataset.cityName}}　道路坐标图</text><g :transform="`translate(${500*(1-zoom)+panX},${240*(1-zoom)+panY}) scale(${zoom})`"><g v-if="heat" aria-hidden="true"><circle v-for="(r,i) in mapPoints.filter(r=>r.speed!=null&&r.speed<congestedSpeed)" :key="'heat'+(r.id??i)" :cx="xy(r.longitude,r.latitude).x" :cy="xy(r.longitude,r.latitude).y" :r="18+22*(1-Math.max(0,r.speed)/congestedSpeed)" fill="url(#traffic-heat)"/></g><g v-for="(r,i) in mapPoints" :key="r.id??i" tabindex="0" role="button" :aria-label="r.name" :data-entity-id="r.id" :data-entity-type="mapKind" @click="selectSpatial(mapKind,r.id)" :aria-pressed="spatialSelected(mapKind,r.id)" @keydown.enter="selectSpatial(mapKind,r.id)"><title>{{r.name}}：{{fmt(r.speed)}} km/h</title><polyline v-if="coordinates(r).length" :points="polyline(r)" fill="none" :stroke="mapColor(r)" :stroke-width="spatialSelected(mapKind,r.id)?7:3"/><line v-else-if="r.endLongitude!=null" :x1="xy(r.longitude,r.latitude).x" :y1="xy(r.longitude,r.latitude).y" :x2="xy(r.endLongitude,r.endLatitude).x" :y2="xy(r.endLongitude,r.endLatitude).y" :stroke="mapColor(r)" :stroke-width="spatialSelected(mapKind,r.id)?7:3"/><circle :cx="xy(r.longitude,r.latitude).x" :cy="xy(r.longitude,r.latitude).y" :r="spatialSelected(mapKind,r.id)?9:5" :fill="mapColor(r)" fill-opacity=".7"/></g></g></svg></div><p v-else class="teacher-empty">暂无地图点位</p></section>
        <section class="teacher-topic"><h2>区域指标分布</h2><TrafficChart v-if="rows('regions').length" :option="chart('regions','name','区域指标','bar')" label="区域交通指标分布" @select="selectSpatial('REGION',$event)"/><p v-else class="teacher-empty">暂无区域指标</p></section>
        <section class="teacher-topic" data-testid="region-efficiency"><h2>行政区通行效率</h2><div class="teacher-ranking"><button v-for="(r,i) in [...rows('regions')].sort((a,b)=>(b.speed??0)-(a.speed??0))" :key="r.id??i" @click="selectSpatial('REGION',r.id)" :aria-pressed="spatialSelected('REGION',r.id)"><span>{{r.name}}</span><strong>{{fmt(r.speed)}} <small>km/h</small></strong></button><p v-if="!rows('regions').length" class="teacher-empty">暂无行政区速度</p></div></section>
        <section class="teacher-topic"><h2>当地24小时规律</h2><TrafficChart v-if="rows('hourly').length" :option="hourlyOption" label="当地24小时规律"/><p v-else class="teacher-empty">暂无小时观测</p></section>
        <section class="teacher-topic"><h2>早晚高峰与平峰</h2><dl v-if="rows('peaks').length" class="teacher-facts"><template v-for="p in rows('peaks')" :key="p.kind"><dt>{{p.kind}}</dt><dd>{{fmt(p.value)}} {{dataset.unit}}</dd></template></dl><p v-else class="teacher-empty">暂无高峰时段观测</p></section><section class="teacher-topic"><h2>工作日与周末</h2><TrafficChart v-if="rows('weekdays').length" :option="chart('weekdays','kind','日期类型指标','bar')" label="工作日与周末指标比较"/><p v-else class="teacher-empty">暂无日期分类观测</p></section>
        <section class="teacher-topic"><h2>周变化</h2><TrafficChart v-if="rows('weekly').length" :option="chart('weekly','period','周指标')" label="每周指标变化"/><p v-else class="teacher-empty">暂无周级观测</p></section>
        <section class="teacher-topic"><h2>月变化</h2><TrafficChart v-if="rows('monthly').length" :option="chart('monthly','period','月指标','bar')" label="每月指标变化"/><p v-else class="teacher-empty">暂无月级观测</p></section>
        <section class="teacher-topic"><h2>每周严重拥堵实体</h2><TrafficChart v-if="rows('severeWeekly').length" :option="chart('severeWeekly','period','严重拥堵实体','bar','count')" label="每周严重拥堵实体数量"/><p v-else class="teacher-empty">暂无周级统计</p></section><section class="teacher-topic"><h2>每月严重拥堵实体</h2><TrafficChart v-if="rows('severeMonthly').length" :option="chart('severeMonthly','period','严重拥堵实体','bar','count')" label="每月严重拥堵实体数量"/><p v-else class="teacher-empty">暂无月级统计</p></section><section class="teacher-topic wide"><h2>最新路段观测</h2><div v-if="rows('latestRoads').length" class="teacher-table"><table><thead><tr><th>观测时间</th><th>路段</th><th>速度 km/h</th><th>运行状态</th></tr></thead><tbody><tr v-for="(r,i) in rows('latestRoads').slice(0,20)" :key="r.id??i"><td>{{r.observedAt??r.date}}</td><td>{{r.name}}</td><td>{{fmt(r.speed)}}</td><td>{{r.speed==null?'—':r.speed<severeSpeed?'严重拥堵':r.speed<congestedSpeed?'缓行':'通畅'}}</td></tr></tbody></table></div><p v-else class="teacher-empty">暂无路段观测</p></section><section class="teacher-topic wide" data-testid="road-operations"><h2>路段运行</h2><p v-if="selected" class="road-selection" role="status">{{selectedType==='REGION'?'所选区域':'所选路段'}}：{{selectedName}}</p><button v-if="selected" @click="clearSelection()">显示全部路段</button><div class="teacher-table"><table><thead><tr><th>路段</th><th>{{metricLabel}} {{dataset.unit}}</th><th v-if="dataset.metric!=='speedKmh'">速度 km/h</th><th>长度 km</th><th>通行时间 min</th></tr></thead><tbody><tr v-for="(r,i) in tableRoads" :key="r.id??i" :data-road-id="r.id"><td>{{r.name}}</td><td>{{fmt(r.value)}}</td><td v-if="dataset.metric!=='speedKmh'">{{fmt(r.speed)}}</td><td>{{fmt(r.lengthKm)}}</td><td>{{fmt(r.travelMinutes)}}</td></tr></tbody></table><p v-if="!tableRoads.length" class="teacher-empty">暂无路段观测</p></div></section>
        <section class="teacher-topic"><h2>拥堵与效率</h2><dl class="teacher-facts"><dt>拥堵里程占比</dt><dd>{{fmt(mileageRatio==null?null:mileageRatio*100)}} %</dd><dt>严重拥堵实体</dt><dd>{{fmt(summary.severeCount??analysis.severe?.count,0)}}</dd><dt>{{dataset.metric==='speedKmh'?'速度':'指标'}}与通行时间相关系数</dt><dd>{{fmt(analysis.durationCorrelation?.correlation,4)}}</dd></dl></section>
        <section class="teacher-topic"><h2>城市指标比较</h2><TrafficChart v-if="rows('comparison').length" :option="chart('comparison','city','城市指标','bar')" label="同源城市指标比较"/><p v-else class="teacher-empty">暂无同期城市观测</p></section>
      </div>
      <section class="teacher-topic teacher-warehouse" data-testid="teacher-warehouse">
        <div class="teacher-forecast-head"><h2>Hive专题结果</h2><button @click="loadWarehouse">刷新数仓</button></div>
        <p v-if="warehouseProblem" role="alert">{{warehouseProblem}}</p>
        <template v-if="warehouse?.release">
          <p class="teacher-model-meta">发布时间 {{warehouse.release.created_at}}</p>
          <label>统计专题<select v-model="warehouseTopic"><option value="daily">每日统计</option><option value="weekday">工作日与周末</option><option value="hour">当地小时</option><option value="roadLength">路段里程</option></select></label>
          <div class="teacher-table"><table v-if="warehouseRows.length"><thead><tr><th v-for="key in warehouseColumns" :key="key">{{warehouseLabels[key]??key}}</th></tr></thead><tbody><tr v-for="(row,i) in warehouseRows" :key="i"><td v-for="key in warehouseColumns" :key="key">{{warehouseValue(row[key])}}</td></tr></tbody></table><p v-else class="teacher-empty">暂无该专题结果</p></div>
        </template><p v-else-if="!warehouseProblem" class="teacher-empty">暂无已发布数仓结果</p>
      </section>
    </template>
    <section v-if="['prediction','screen'].includes(view)" class="teacher-topic teacher-forecast" data-testid="teacher-forecast">
      <div class="teacher-forecast-head"><label v-if="rows('regions').length">预测范围<select v-model="forecastTarget" aria-label="预测范围"><option value="">城市汇总</option><option v-for="r in rows('regions')" :key="r.id" :value="r.id">{{r.name}}</option></select></label><h2>七日预测 · {{release?.unit??dataset.unit}}</h2><button v-if="view==='prediction'" :disabled="training" @click="train()">{{training?'训练中…':'训练并生成预测'}}</button><button @click="loadForecast">刷新结果</button></div>
      <p v-if="taskMessage" role="status">{{taskMessage}}</p>
      <div v-for="t in forecast?.tasks??[]" :key="t.id" class="teacher-task" :data-task-id="t.id"><span>{{statusLabel(t.status)}} · {{t.createdAt??t.created_at??t.id}}</span><span v-if="t.error??t.error_code">{{t.error??t.error_code}}</span><button v-if="t.status==='FAILED'" :disabled="training" @click="train(t.id)">重试训练</button></div>
      <template v-if="release"><p class="teacher-model-meta">模型 {{modelLabel(release.selectedModel??release.modelName)}}　数据截止 {{release.dataAsOf??release.dataCutoff??release.cutoff}}　发布时间 {{release.publishedAt??release.generatedAt??release.createdAt}}</p><TrafficChart :option="predictionOption" label="历史与未来七日预测"/><div class="teacher-table"><table><thead><tr><th>日期</th><th>预测值 {{release?.unit??dataset.unit}}</th></tr></thead><tbody><tr v-for="p in predictions" :key="p.date"><td>{{p.date}}</td><td>{{fmt(p.value,6)}}</td></tr></tbody></table></div><p v-if="release.selectionReason??release.evaluation?.selectionReason">按验证集误差选模</p><div class="teacher-table"><table><thead><tr><th>模型</th><th>集合</th><th>样本数</th><th>MSE</th><th>RMSE</th><th>MAE</th><th>R²</th></tr></thead><tbody><tr v-for="(e,i) in evaluations" :key="i"><td>{{modelLabel(e.modelName??e.model)}}</td><td>{{e.split==='validation'?'验证集':e.split==='test'?'测试集':e.split}}</td><td>{{e.n??e.sampleCount}}</td><td>{{fmt(e.mse,5)}}</td><td>{{fmt(e.rmse,5)}}</td><td>{{fmt(e.mae,5)}}</td><td>{{fmt(e.r2,5)}}</td></tr></tbody></table></div></template><p v-else class="teacher-empty">暂无预测结果，请生成预测。</p>
    </section>
  </div>
</template>
<style scoped>
.teacher-workbench{--teacher-ink:#193d39;--teacher-line:#d7e4df;color:var(--teacher-ink);min-width:0}.teacher-toolbar{display:flex;gap:14px;align-items:end;flex-wrap:wrap;margin:12px 0 22px}.teacher-toolbar label{display:grid;gap:5px}.teacher-toolbar span{font-size:13px;align-self:center;color:#58766d}.teacher-metrics{display:grid;grid-template-columns:repeat(3,1fr);border-block:1px solid var(--teacher-line);margin-bottom:22px}.teacher-metrics article{padding:20px 24px;border-right:1px solid var(--teacher-line)}.teacher-metrics article:last-child{border:0}.teacher-metrics span{display:block;font-size:14px}.teacher-metrics strong{font-size:36px;font-weight:600;line-height:1.5;font-variant-numeric:tabular-nums}.teacher-metrics small{margin-left:10px;color:#58766d}.topic-coverage{display:flex;gap:16px;flex-wrap:wrap;color:#58766d;font-size:12px;margin-bottom:16px}.teacher-warehouse{margin-top:20px}.teacher-screen .map-actions span{color:#b6cec5}.teacher-screen .topic-coverage{color:#aec6bd}.teacher-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}.teacher-topic{min-width:0;background:#fff;border:1px solid var(--teacher-line);border-radius:8px;padding:20px}.teacher-topic h2{font-size:18px;margin:0 0 18px;font-weight:600}.wide{grid-column:1/-1}.teacher-topic .traffic-chart{height:280px}.teacher-empty{padding:30px 0;text-align:center;color:#71867d}.teacher-ranking{max-height:280px;overflow:auto}.teacher-ranking button{display:flex;justify-content:space-between;width:100%;gap:16px;border:0;border-bottom:1px solid #e4ede8;border-radius:0;background:none;padding:11px 0;color:inherit;text-align:left}.teacher-ranking strong{white-space:nowrap;font-weight:500}.teacher-ranking small{color:#71867d}.teacher-map{overflow:auto;background:#edf4f1;border:1px solid #d7e4df;border-radius:5px}.teacher-map svg{width:100%;min-width:320px;display:block;touch-action:none;cursor:grab}.teacher-map svg:active{cursor:grabbing}.screen-metrics{grid-template-columns:repeat(4,minmax(0,1fr))}.teacher-map [role=button]{cursor:pointer;outline:none}.teacher-map [role=button]:focus circle{stroke:#132d29;stroke-width:3}.map-actions{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:12px}.map-actions span{font-size:11px;color:#58766d}.teacher-table{overflow:auto;max-height:420px}.teacher-table table{width:100%;border-collapse:collapse;text-align:left;white-space:nowrap;font-size:13px}.teacher-table th,.teacher-table td{padding:11px 13px;border-bottom:1px solid #e1eae5}.teacher-table th{color:#58766d;font-weight:500;background:#f4f8f6}.teacher-facts{display:grid;grid-template-columns:1fr auto;gap:20px;font-size:14px}.teacher-facts dd{margin:0;font-weight:600}.teacher-forecast{margin-top:20px}.teacher-forecast-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.teacher-forecast-head h2{flex:1;margin:0}.teacher-model-meta{font-size:13px;color:#58766d;line-height:1.8}.teacher-task{display:flex;gap:14px;align-items:center;margin:12px 0;font-size:13px}.teacher-screen{--teacher-ink:#dbece7;--teacher-line:#2d4c49}.teacher-screen .teacher-topic{background:#173432}.teacher-screen .teacher-toolbar span,.teacher-screen .teacher-model-meta,.teacher-screen .teacher-empty{color:#aec6bd}.teacher-screen .teacher-table th{background:#224441;color:#dbece7}.teacher-screen .teacher-table td{border-color:#2d4c49}.teacher-screen .teacher-map{background:#dce9e3}.teacher-screen .teacher-metrics small{color:#aec6bd}@media(max-width:760px){.screen-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.teacher-grid{grid-template-columns:1fr}.wide{grid-column:auto}.teacher-metrics article{padding:14px 10px}.teacher-metrics strong{font-size:25px}.teacher-metrics small{display:block;margin:0}.teacher-topic{padding:15px}.teacher-toolbar input{max-width:150px}}
</style>


