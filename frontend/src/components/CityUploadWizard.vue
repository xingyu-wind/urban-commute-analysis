<script setup lang="ts">
import { computed, ref, onUnmounted, nextTick } from 'vue'
import { operation } from '../api/operations'
const props = defineProps<{ proposal: Record<string, any>; importId: string; locked?:boolean }>()
const emit = defineEmits<{ imported: [value: { cityId: string; datasetId: string; target?:string }]; changed: []; confirmed: [] }>()
const qualityElement=ref<HTMLElement>(), resultElement=ref<HTMLElement>()
let disposed=false
onUnmounted(()=>{disposed=true})
const city = computed(() => props.proposal.city)
const metadata = city.value?.metadata ?? {}
const mapping = ref<Record<string, string>>(Object.fromEntries(['observed_at', 'collected_at', 'speed', 'congestion'].map(k => [k, city.value?.suggestions[k]?.length === 1 ? city.value.suggestions[k][0] : ''])))
const form = ref({ city_id: metadata.city_id ?? '', city_name: metadata.city_name ?? '', dataset_id: metadata.dataset_id ?? '', dataset_version: metadata.dataset_version ?? '',
  source_type: metadata.source_type ?? '', speed_unit: metadata.speed_unit ?? '', congestion_unit: metadata.congestion_unit ?? '', timezone: metadata.timezone ?? '', sampling: metadata.sampling ?? '',
  collected_policy: mapping.value.collected_at ? 'field' : '', level: '' })
const acknowledged = ref(false), confirmed = ref(false), busy = ref(false), message = ref(''), quality = ref<any>(null), imported = ref<any>(null)
async function perform(action: () => Promise<void>) { if(busy.value || disposed) return; busy.value = true; message.value = ''; try { await action() } catch (e) { message.value = e instanceof TypeError ? '无法连接服务，请保留当前输入并重试。' : e instanceof Error ? e.message : '操作失败' } finally { busy.value = false } }
async function confirm() {
  if(confirmed.value || props.locked) return
  await perform(async () => {
    const result = await operation(`operations/imports/${props.importId}/confirm`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ review: { mode: 'city-upload-v1', ...form.value, mapping: mapping.value, rights_confirmed: acknowledged.value }, acknowledgement: props.proposal.proposalSha256 }) })
    if(disposed) return
    quality.value = result.quality; confirmed.value = true; emit('confirmed')
    message.value = quality.value.status === 'READY' ? '质量检查完成，可以确认导入数据库。' : '检查发现错误，整份拒绝入库；请修正并重新上传。'
    await nextTick(); qualityElement.value?.scrollIntoView?.({block:'start',behavior:'instant'})
  })
}
async function execute() {
  await perform(async () => {
    const result = await operation(`operations/imports/${props.importId}/execute`, { method: 'POST' })
    if(disposed) return
    imported.value = result
    message.value = `入库成功：新增 ${imported.value.batch.written_count}，既有相同记录 ${imported.value.batch.existing_count}，文件内重复 ${imported.value.quality.duplicate_count}。`
    emit('changed'); await nextTick(); resultElement.value?.scrollIntoView?.({block:'start',behavior:'instant'})
  })
}
</script>
<template>
  <div v-if="city" class="city-wizard">
    <p v-if="locked" class="locked-message">此文件已通过高级研究路径确认，配置不可修改。城市正式入库请重新上传文件。</p>
    <template v-else>
      <section class="wizard-step mapping-step">
<div class="step-title">
<span>2</span>
<div>
<h3>确认字段与来源</h3>
<p>{{city.rowCount}} 条记录。已识别字段只作建议，单位、时间、来源及城市层级仍需人工核对。</p>
</div>
</div>
        <details>
<summary>查看文件预览（前五条）</summary>
<div class="table-scroll" tabindex="0">
<table>
<thead>
<tr>
<th v-for="f in city.fields" :key="f">{{f}}</th>
</tr>
</thead>
<tbody>
<tr v-for="(row,i) in city.preview" :key="i">
<td v-for="f in city.fields" :key="f">{{row[f]}}</td>
</tr>
</tbody>
</table>
</div>
</details>
        <details v-if="confirmed">
<summary>映射已确认 · 只读，查看配置</summary>
<p>此确认绑定当前文件且不可改写；如需修改，请重新选择并上传文件。</p>
<dl>
<template v-for="(value,key) in form" :key="key">
<dt>{{key}}</dt>
<dd>{{value}}</dd>
</template>
</dl>
</details>
        <form v-else @submit.prevent="confirm">
          <div class="mapping-groups">
<fieldset :disabled="busy">
<legend>时间与指标字段 · 必填项需核对</legend>
<label v-for="(label,field) in {observed_at:'观测时间字段',collected_at:'采集时间字段',speed:'平均速度字段',congestion:'拥堵指数字段'}" :key="field">{{label}}<select v-model="mapping[field]" :aria-label="label" :required="field!=='collected_at'">
<option value="">请选择</option>
<option v-for="f in city.fields" :key="f">{{f}}</option>
</select>
<small v-if="city.suggestions[field]?.length>1">存在多个候选，请明确选择。</small>
</label>
</fieldset>
          <fieldset :disabled="busy">
<legend>单位与时间解释 · 必须确认</legend>
<label>速度单位<select v-model="form.speed_unit" required>
<option value="">请选择</option>
<option>km/h</option>
<option>m/s</option>
<option>mph</option>
</select>
</label>
<label>拥堵量表<select v-model="form.congestion_unit" required>
<option value="">请选择</option>
<option>0-10</option>
<option>0-100</option>
</select>
</label>
<label>时间解释<select v-model="form.timezone" required>
<option value="">请选择</option>
<option value="UTC">UTC（无偏移时间按UTC解释）</option>
<option value="explicit_offset">每条时间必须带明确偏移</option>
</select>
</label>
<label>采集时间策略<select v-model="form.collected_policy" required aria-label="采集时间策略">
<option value="">请选择</option>
<option value="field">使用独立采集时间字段</option>
<option value="same_as_observed" :disabled="!!mapping.collected_at || !!city.suggestions.collected_at?.length">明确声明即时采集，等于观测时间</option>
</select>
<small>文件已提供采集时间时必须使用原字段，不可覆盖为即时采集。</small>
</label>
</fieldset>
          <fieldset :disabled="busy">
<legend>城市与数据集 · 不受页面分析筛选影响</legend>
<label>城市编号<input v-model="form.city_id" required maxlength="64" pattern="[a-z][a-z0-9]*(-[a-z0-9]+)*">
</label>
<label>城市名称<input v-model="form.city_name" required maxlength="100">
</label>
<label>数据集编号<input v-model="form.dataset_id" required maxlength="64">
</label>
<label>数据版本<input v-model="form.dataset_version" required maxlength="64">
</label>
</fieldset>
          <fieldset :disabled="busy">
<legend>来源与覆盖 · 必须人工确认</legend>
<label>来源类型<select v-model="form.source_type" required>
<option value="">请选择</option>
<option value="synthetic_test">synthetic_test 原创合成演示</option>
</select>
</label>
<label>采样粒度<input v-model="form.sampling" required maxlength="120">
</label>
<label>统计层级<select v-model="form.level" required aria-label="统计层级确认">
<option value="">必须确认原文件是城市观测</option>
<option value="CITY">CITY 城市观测</option>
</select>
</label>
<p>此正式表单支持原创合成城市观测。其他研究来源使用独立高级配置路径。</p>
</fieldset>
</div>
          <label class="ack">
<input v-model="acknowledged" type="checkbox" required :disabled="busy">我已核对字段、单位、城市层级、时间策略和使用权，确认是原创合成数据。</label>
<button class="primary-action" :disabled="busy || !acknowledged">{{busy?'正在检查质量…':'确认映射并检查质量'}}</button>
<p v-if="!confirmed" role="status" class="action-message">{{message}}</p>
        </form>
      </section>
      <section v-if="quality && !imported" ref="qualityElement" class="wizard-step quality-step" data-testid="quality-report">
<div class="step-title">
<span>3</span>
<div>
<h3>质量报告 · {{quality.status==='READY'?'可以入库统计':'存在阻断错误'}}</h3>
<p>状态 {{quality.status}}。确认配置已锁定，修订必须重新上传。</p>
</div>
</div>
<dl class="quality-counts">
<template v-for="(value,label) in {总数:quality.input_count,有效:quality.accepted_count,文件内重复:quality.duplicate_count,缺失:quality.missingCount,错误:quality.rejected_count}" :key="label">
<div>
<dt>{{label}}</dt>
<dd>{{value}}</dd>
</div>
</template>
</dl>
<p>UTC日期覆盖：{{quality.coverage.join(' 至 ')}}（结束不含）。</p>
<details v-if="quality.errors.length">
<summary>错误行与原因 · {{quality.errors.length}} 条</summary>
<ul>
<li v-for="(e,i) in quality.errors" :key="i">数据行 {{e.row}}：{{e.reason}}</li>
</ul>
</details>
<p>文件内重复来自同一文件；数据库已有记录要到入库时核对。质量通过仅表示可用于统计，不代表可预测；预测另须365个连续UTC日且每天四个时段、同日采集。</p>
<button class="primary-action" :disabled="busy || quality.status!=='READY'" @click="execute">{{busy?'正在入库…':'确认导入数据库'}}</button>
<p role="status" class="action-message" data-testid="city-import-message">{{message}}</p>
<p v-if="quality.status!=='READY'">本次整份拒绝入库。请展开错误原因，修正文件后重新上传。</p>
</section>
      <section v-if="imported" ref="resultElement" class="wizard-step import-result" data-testid="import-result">
<div class="step-title">
<span>4</span>
<div>
<h3>入库成功</h3>
<p>{{form.city_name}} / {{imported.datasetId}}</p>
</div>
</div>
<dl class="quality-counts">
<div>
<dt>新增观测</dt>
<dd>{{imported.batch.written_count}}</dd>
</div>
<div>
<dt>既有相同记录</dt>
<dd>{{imported.batch.existing_count}}</dd>
</div>
<div>
<dt>文件内重复</dt>
<dd>{{imported.quality.duplicate_count}}</dd>
</div>
</dl>
<p v-if="imported.batch.written_count===0">新增0条是正常去重：既有相同观测保留，不重复写入，不表示导入失败。</p>
<p>入库完成，不会自动启动训练。查看分析将切换至本次城市、数据集和实际有效日期。</p>
<div class="result-actions">
<button class="primary-action" @click="emit('imported',{cityId:imported.cityId,datasetId:imported.datasetId})">查看分析</button>
<button @click="emit('imported',{cityId:imported.cityId,datasetId:imported.datasetId,target:'prediction'})">前往预测</button>
</div>
<details>
<summary>质量与入库技术追溯</summary>
<pre>{{JSON.stringify({quality,result:imported},null,2)}}</pre>
</details>
</section>
    </template>
  </div>
</template>
<style scoped>
.city-wizard {min-width:0;}.wizard-step {background:#fff;padding:24px;margin-top:20px;border-radius:8px;min-width:0;}.step-title {display:flex;gap:14px;align-items:start;margin-bottom:18px;}.step-title>span {background:#e6f1ec;color:#176b6b;min-width:32px;text-align:center;border-radius:4px;font-size:18px;}.step-title p {color:var(--muted);margin-top:5px;}.mapping-groups {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;margin:20px 0;}fieldset {min-width:0;border:1px solid #d4dfdc;border-radius:6px;padding:18px;display:grid;gap:14px;}legend {font-size:15px;font-weight:600;padding:0 6px;}label {display:grid;gap:6px;min-width:0;}input,select {width:100%;min-width:0;}small {font-size:14px;color:var(--muted);}.ack {display:flex;align-items:start;gap:10px;margin-block:20px;}.ack input {width:18px;min-height:20px;margin-top:4px;flex:none;}.quality-counts {display:flex;gap:30px;flex-wrap:wrap;margin:20px 0;}.quality-counts dt {font-size:14px;color:var(--muted);}.quality-counts dd {font-size:30px;font-weight:600;margin:4px 0;}.quality-step p {margin:12px 0;}.action-message {margin:12px 0;}.table-scroll {overflow-x:auto;max-width:100%;}.table-scroll table {font-size:14px;}.table-scroll td,.table-scroll th {white-space:nowrap;padding:10px;border-bottom:1px solid #d4dfdc;}.result-actions {display:flex;gap:16px;margin:20px 0;flex-wrap:wrap;}summary {cursor:pointer;padding:10px 0;}pre {white-space:pre-wrap;overflow-wrap:anywhere;max-height:360px;overflow:auto;font-size:13px;}dl:not(.quality-counts) {font-size:14px;}.locked-message {padding:20px;background:#f4ead5;}@media(max-width:700px){.mapping-groups{grid-template-columns:minmax(0,1fr);}.wizard-step{padding:18px;}.quality-counts{gap:20px;}.quality-counts dd{font-size:26px;}}
</style>
