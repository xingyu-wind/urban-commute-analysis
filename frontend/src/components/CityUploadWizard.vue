<script setup lang="ts">
import { computed, ref } from 'vue'
import { operation } from '../api/operations'
const props = defineProps<{ proposal: Record<string, any>; importId: string }>()
const emit = defineEmits<{ imported: [value: { cityId: string; datasetId: string }]; changed: [] }>()
const city = computed(() => props.proposal.city)
const metadata = city.value?.metadata ?? {}
const mapping = ref<Record<string, string>>(Object.fromEntries(['observed_at', 'collected_at', 'speed', 'congestion'].map(k => [k, city.value?.suggestions[k]?.length === 1 ? city.value.suggestions[k][0] : ''])))
const form = ref({ city_id: metadata.city_id ?? '', city_name: metadata.city_name ?? '', dataset_id: metadata.dataset_id ?? '', dataset_version: metadata.dataset_version ?? '',
  source_type: metadata.source_type ?? '', speed_unit: metadata.speed_unit ?? '', congestion_unit: metadata.congestion_unit ?? '', timezone: metadata.timezone ?? '', sampling: metadata.sampling ?? '',
  collected_policy: mapping.value.collected_at ? 'field' : '', level: '' })
const acknowledged = ref(false), confirmed = ref(false), busy = ref(false), message = ref(''), quality = ref<any>(null), imported = ref<any>(null)
async function perform(action: () => Promise<void>) { busy.value = true; message.value = ''; try { await action() } catch (e) { message.value = e instanceof Error ? e.message : '操作失败' } finally { busy.value = false } }
async function confirm() {
  await perform(async () => {
    const result = await operation(`operations/imports/${props.importId}/confirm`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ review: { mode: 'city-upload-v1', ...form.value, mapping: mapping.value, rights_confirmed: acknowledged.value }, acknowledgement: props.proposal.proposalSha256 }) })
    quality.value = result.quality; confirmed.value = true
    message.value = quality.value.status === 'READY' ? '质量检查完成，可以确认导入数据库。' : '检查发现错误，整份拒绝入库；请修正并重新上传。'
  })
}
async function execute() {
  await perform(async () => {
    imported.value = await operation(`operations/imports/${props.importId}/execute`, { method: 'POST' })
    message.value = `入库成功：新增 ${imported.value.batch.written_count}，既有相同记录 ${imported.value.batch.existing_count}，文件内重复 ${imported.value.quality.duplicate_count}。`
    emit('changed')
  })
}
</script>
<template>
  <div v-if="city" class="city-wizard">
    <h3>2. 确认城市级字段与来源</h3>
    <p>{{ city.rowCount }} 条记录。字段名称只提供建议；单位、空间层级和来源需人工确认。支持原创 synthetic_test；其他来源可使用高级研究配置，暂不接入本轮城市表单。</p>
    <details open><summary>文件预览（前五条）</summary><div class="table-scroll"><table><thead><tr><th v-for="f in city.fields" :key="f">{{ f }}</th></tr></thead><tbody><tr v-for="(row, i) in city.preview" :key="i"><td v-for="f in city.fields" :key="f">{{ row[f] }}</td></tr></tbody></table></div></details>
    <form @submit.prevent="confirm">
      <fieldset :disabled="confirmed || busy">
        <label v-for="(label, field) in { observed_at: '观测时间字段', collected_at: '采集时间字段', speed: '平均速度字段', congestion: '拥堵指数字段' }" :key="field">{{ label }}
          <select v-model="mapping[field]" :aria-label="label" :required="field !== 'collected_at'"><option value="">请选择</option><option v-for="f in city.fields" :key="f" :value="f">{{ f }}</option></select>
          <small v-if="city.suggestions[field]?.length > 1">存在多个候选，必须明确选择。</small>
        </label>
        <label>城市编号<input v-model="form.city_id" required maxlength="64" pattern="[a-z][a-z0-9]*(-[a-z0-9]+)*"></label>
        <label>城市名称<input v-model="form.city_name" required maxlength="100"></label>
        <label>数据集编号<input v-model="form.dataset_id" required maxlength="64" pattern="[a-z][a-z0-9]*(-[a-z0-9]+)*"></label>
        <label>数据版本<input v-model="form.dataset_version" required maxlength="64"></label>
        <label>速度单位<select v-model="form.speed_unit" required><option value="">请选择</option><option>km/h</option><option>m/s</option><option>mph</option></select></label>
        <label>拥堵量表<select v-model="form.congestion_unit" required><option value="">请选择</option><option>0-10</option><option>0-100</option></select></label>
        <label>时间解释<select v-model="form.timezone" required><option value="">请选择</option><option value="UTC">UTC（无偏移时间按 UTC 解释）</option><option value="explicit_offset">每条时间必须带明确偏移</option></select></label>
        <label>采样粒度<input v-model="form.sampling" required maxlength="120" placeholder="例如：每天四个6小时时段"></label>
        <label>采集时间策略<select v-model="form.collected_policy" required aria-label="采集时间策略" aria-describedby="collection-policy-help"><option value="">请选择</option><option value="field">使用独立采集时间字段</option><option value="same_as_observed" :disabled="!!mapping.collected_at || !!city.suggestions.collected_at?.length">明确声明即时采集，等于观测时间</option></select><small id="collection-policy-help">文件已提供采集时间时须使用原字段，不可覆盖为即时采集。</small></label>
        <label>来源类型<select v-model="form.source_type" required><option value="">请选择</option><option value="synthetic_test">synthetic_test 原创合成演示</option></select></label>
        <label>统计层级<select v-model="form.level" required aria-label="统计层级确认"><option value="">必须确认原文件是城市观测</option><option value="CITY">CITY 城市观测</option></select></label>
        <label class="ack"><input v-model="acknowledged" type="checkbox" required>我已核对上述字段、单位、城市层级、时间策略，确认有权使用且为原创合成数据。</label>
      </fieldset>
      <button :disabled="busy || confirmed || !acknowledged">确认映射并检查质量</button>
    </form>
    <div v-if="quality" data-testid="quality-report">
      <h3>3. 数据质量报告</h3>
      <p>状态 {{ quality.status }} · 总数 {{ quality.input_count }} · 有效 {{ quality.accepted_count }} · 重复 {{ quality.duplicate_count }} · 缺失 {{ quality.missingCount }} · 错误 {{ quality.rejected_count }}</p>
      <p>UTC 覆盖 {{ quality.coverage.join(' → ') }}（结束不含）</p>
      <ul v-if="quality.errors.length"><li v-for="e in quality.errors" :key="e.row">数据行 {{ e.row }}：{{ e.reason }}</li></ul>
      <p>质量检查允许历史较短的数据用于统计；预测另须至少365个连续UTC日、每天四个时段且同日采集。</p>
      <button :disabled="busy || quality.status !== 'READY' || !!imported" @click="execute">确认导入数据库</button>
    </div>
    <button v-if="imported" @click="emit('imported', { cityId: imported.cityId, datasetId: imported.datasetId })">查看分析</button>
    <p role="status" data-testid="city-import-message">{{ message }}</p>
  </div>
</template>
<style scoped>
.city-wizard, details { min-width: 0; max-width: 100%; }
fieldset { min-width: 0; display: grid; grid-template-columns: repeat(auto-fit,minmax(220px,1fr)); gap: 12px; border: 0; padding: 0; margin: 20px 0; }
label { display: grid; gap: 6px; } input, select { min-width: 0; padding: 8px; font: inherit; } .ack { grid-column: 1 / -1; display: flex; align-items: center; }
.table-scroll { overflow: auto; max-width: 100%; } th,td { padding: 6px; white-space: nowrap; border: 1px solid #ddd; font-size: 12px; } button { margin: 8px 0; padding: 8px 14px; }
</style>
