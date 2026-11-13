<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { getPredictions } from '../api/prediction'
import type { PredictionResponse } from '../types/prediction'
import TrafficChart from './TrafficChart.vue'
import ForecastTask from './ForecastTask.vue'
const props = withDefaults(defineProps<{ cityId: string; datasetId?: string; compact?: boolean }>(), { datasetId: '', compact: false })
const result = ref<PredictionResponse | null>(null), error = ref(''), busy = ref(false)
let generation = 0
async function load() {
  const g = ++generation
  result.value = null; error.value = ''; busy.value = true
  try { const r = await getPredictions(props.cityId, props.datasetId); if (g === generation) result.value = r }
  catch (e) { if (g === generation) error.value = e instanceof Error ? e.message : '预测查询失败' }
  finally { if (g === generation) busy.value = false }
}
watch(() => [props.cityId, props.datasetId], () => { void load() }, { immediate: true })
onUnmounted(() => { generation++ })
const release = computed(() => result.value?.data.release)
const selectionReason = computed(() => {
  const validation = result.value?.data.evaluations.filter(e => e.split === 'validation') ?? []
  const selected = validation.find(e => e.modelName === release.value?.modelName)
  const baselines = validation.filter(e => ['naive', 'seasonal7'].includes(e.modelName)).sort((a, b) => a.mae - b.mae || a.rmse - b.rmse)
  if (!selected || !baselines[0]) return ''
  const baseline = baselines[0]
  const improvement = baseline.mae > 0 ? `${((baseline.mae - selected.mae) / baseline.mae * 100).toFixed(2)}%` : '基线误差为0，不计算百分比'
  return `本次选择 ${selected.modelName}，验证 MAE ${selected.mae.toFixed(6)}；最佳基线 ${baseline.modelName} 的验证 MAE ${baseline.mae.toFixed(6)}；相对改善 ${improvement}。按验证 MAE、RMSE、固定顺序及1%回退规则选择，测试集未参与选模。`
})
const option = computed(() => {
  const h = result.value?.data.history ?? [], p = result.value?.data.predictions ?? []
  return { animation: false, aria: { enabled: true }, tooltip: { trigger: 'axis', confine: true, renderMode: 'richText' },
    color: ['#176b6b', '#b47828'],
    legend: { top: 0, data: ['历史实际观测', '截止日后七日预测'], textStyle: { color: '#71859e' } },
    grid: { left: 45, right: 24, top: 50, bottom: 65 },
    dataZoom: [{ type: 'inside' }, { type: 'slider', height: 16, bottom: 6, textStyle: { color: '#71859e' } }],
    xAxis: { type: 'category', data: [...h, ...p].map(v => v.date), axisLabel: { color: '#71859e', formatter: (v: string) => v.slice(5) } },
    yAxis: { type: 'value', min: 0, max: 10, name: '拥堵指数 0–10', nameTextStyle: { color: '#71859e' }, axisLabel: { color: '#71859e' }, splitLine: { lineStyle: { color: '#94a3b833' } } },
    series: [{ name: '历史实际观测', type: 'line', connectNulls: false, symbolSize: 5, data: [...h.map(v => v.value), ...p.map(() => null)], lineStyle: { width: 2 }, areaStyle: { opacity: 0.05 } },
      { name: '截止日后七日预测', type: 'line', connectNulls: false, symbolSize: 6, data: [...h.map(() => null), ...p.map(v => v.value)], lineStyle: { type: 'dashed', width: 3 } }] }
})
</script>
<template>
  <section class="panel prediction-panel" :class="{ compact }" data-testid="prediction-panel" :aria-busy="busy">
    <div class="prediction-heading"><div><h2>七日拥堵预测{{ compact ? ' · 指数 0–10' : '' }}</h2></div><form @submit.prevent="load"><button :disabled="busy">{{ busy ? '查询中…' : '刷新预测' }}</button></form></div>

    <div class="forecast-context-line"><span>数据集 {{ datasetId }}</span><span v-if="release">模型数据截止 {{ release.dataCutoff.slice(0, 10) }} UTC（不含）</span><span v-else>尚无已发布模型截止时间</span></div>
    <ForecastTask v-if="!compact && datasetId" :city-id="cityId" :dataset-id="datasetId" :has-release="!!release" @published="load" />
    <p v-if="busy" class="state-box" role="status">正在读取已发布预测…</p>
    <div v-else-if="error" role="alert" class="state-box error-state"><p>{{ error }}</p><button @click="load">重试预测</button></div>
    <template v-else-if="result">
      <div class="prediction-context"><span v-if="result.meta.sourceType === 'synthetic_test'">合成演示数据</span><span>预测相对模型截止日，非系统今天后的实时预测</span></div>
      <div v-if="!release" class="chart-empty" role="status">暂无已发布模型或预测<p>此数据集尚未完成预测发布，可继续查看已有交通统计。</p></div>
      <template v-else>
        <div class="model-summary"><span data-testid="prediction-model">已发布模型 <strong>{{ release.modelName }}</strong></span><span>测试 MAE <strong>{{ release.metrics.mae.toFixed(4) }}</strong></span><span>测试 RMSE <strong>{{ release.metrics.rmse.toFixed(4) }}</strong></span><span>预测起点 <strong>{{ release.dataCutoff.slice(0, 10) }}</strong> UTC</span></div>
        <div class="prediction-content"><div v-if="!compact" class="forecast-chart"><TrafficChart :option="option" label="UTC 历史实际观测与截止日后七日预测；蓝绿实线为观测，琥珀虚线为预测，拥堵指数0至10" /></div>
          <table data-testid="prediction-points" class="prediction-points"><thead><tr><th>预测日期 UTC</th><th>拥堵指数 / 10</th></tr></thead><tbody><tr v-for="p in result.data.predictions" :key="p.date"><td>{{ p.date }}</td><td>{{ p.value.toFixed(6) }}</td></tr></tbody></table></div>
        <p v-if="!compact" class="prediction-limitation" data-testid="prediction-limitation">{{ release.limitation }}</p>
        <section v-if="!compact" class="model-comparison"><h3>模型比较</h3>
          <p data-testid="model-selection-reason">{{ selectionReason }}</p>
          <p>MAE / RMSE 为拥堵指数误差，越低越好。验证集用于选模，测试集仅作独立评估。</p>
          <div class="table-scroll"><table><thead><tr><th>评估数据</th><th>模型</th><th>MAE</th><th>RMSE</th></tr></thead><tbody><tr v-for="e in result.data.evaluations" :key="e.split + e.modelName" :class="{ 'selected-model': e.modelName === release.modelName }"><td>{{ e.split === 'validation' ? '验证集 · 选模' : '测试集 · 评估' }}</td><td>{{ e.modelName }}{{ e.modelName === release.modelName ? '（已选）' : '' }}</td><td>{{ e.mae.toFixed(4) }}</td><td>{{ e.rmse.toFixed(4) }}</td></tr></tbody></table></div>
        </section>
        <details v-if="!compact" class="model-details"><summary>技术追溯 · 模型版本、输入与批次</summary>
          <dl><dt>完整模型版本</dt><dd>{{ release.modelVersion }}</dd><dt>数据版本 / 输入 SHA-256</dt><dd>{{ release.datasetVersion }} / {{ release.inputSha256 }}</dd>
          <dt>训练时间 / 预测生成时间 UTC</dt><dd>{{ release.trainedAt }} / {{ release.generatedAt }}</dd>
          <dt>数据截止 UTC（不含此时点）</dt><dd>{{ release.dataCutoff }}</dd>
          <dt>发布历史观测截至 UTC</dt><dd>{{ result.meta.dataAsOf }}</dd>
          <dt>成功 ETL 批次 / 来源配置 SHA</dt><dd>{{ release.batchIds.join('、') }} / {{ release.sourceHashes.join('、') }}</dd></dl>
          <p>预测结果来自既有 MySQL 发布版本。每天至少四个时段，缺日或覆盖不足拒绝训练。仅用验证集选模，测试集不参与调参；合成误差不能解释为真实交通准确率。运行依赖固定于 ml/requirements.lock.txt，完整版本随离线包提供。</p>

        </details>
      </template>
    </template>
  </section>
</template>
