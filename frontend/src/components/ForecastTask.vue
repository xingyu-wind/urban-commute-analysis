<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { operation } from '../api/operations'
const props = defineProps<{ cityId: string; datasetId: string; hasRelease?: boolean }>()
const emit = defineEmits<{ published: [] }>()
const role = ref(''), task = ref<any>(null), message = ref(''), busy = ref(false)
let timer: ReturnType<typeof setInterval> | undefined, disposed = false, identityGeneration = 0
const labels: Record<string,string> = { WAITING: '等待运行', RUNNING: '正在训练、评估并校验发布', SUCCEEDED: '训练与发布成功', FAILED: '任务失败' }
const parse = (value: any) => typeof value === 'string' ? JSON.parse(value) : value
async function refresh(generation = identityGeneration) {
  const result = await operation('operations/forecasts?' + new URLSearchParams({ cityId: props.cityId, datasetId: props.datasetId }))
  if (disposed || generation !== identityGeneration) return
  const was = task.value?.status
  task.value = result[0] ?? null
  if (task.value) { task.value.result = parse(task.value.result); task.value.import_ids = parse(task.value.import_ids) }
  if (was !== 'SUCCEEDED' && task.value?.status === 'SUCCEEDED') emit('published')
}
async function start(retry = false) {
  busy.value = true; message.value = ''
  try {
    const path = retry ? `operations/forecasts/${task.value.id}/retry` : 'operations/forecasts'
    await operation(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cityId: props.cityId, datasetId: props.datasetId }) })
    await refresh()
  } catch (e) { message.value = e instanceof Error ? e.message : '预测任务失败' }
  finally { busy.value = false }
}
async function syncIdentity() {
  const generation = ++identityGeneration
  clearInterval(timer); role.value = ''; task.value = null; message.value = ''
  try {
    const identity = await operation('auth/me')
    if (disposed || generation !== identityGeneration) return
    role.value = identity.role
    await refresh(generation)
    if (!disposed && generation === identityGeneration) timer = setInterval(() => { void refresh(generation).catch(() => { message.value = '任务查询中断，请重新登录或刷新。' }) }, 2000)
  } catch { /* Anonymous users retain public prediction read access. */ }
}
onMounted(() => { window.addEventListener('commute-auth-changed', syncIdentity); void syncIdentity() })
onUnmounted(() => { disposed = true; identityGeneration++; clearInterval(timer); window.removeEventListener('commute-auth-changed', syncIdentity) })
</script>
<template>
  <div class="forecast-task">
    <p class="forecast-requirement">使用至少365个连续UTC日、每日四时段的实际入库观测进行训练与评估。</p>
    <p v-if="hasRelease && (busy || ['WAITING','RUNNING','FAILED'].includes(task?.status))" class="retained-release" role="status">下方是上一次成功发布的结果，不是本次新结果；本次成功后自动更新。</p>
    <button class="primary-action" v-if="role === 'ADMIN'" :disabled="busy || ['WAITING','RUNNING'].includes(task?.status)" @click="start()">{{ busy ? '正在检查历史…' : '生成七日预测' }}</button>
    <p v-else>{{ role === 'READER' ? '只读账号可查看任务与预测，无权发起训练。' : '发起训练请先在数据管理页登录管理员，再返回本页。' }}</p>
    <div v-if="task" data-testid="forecast-task-status" role="status">
      <p>{{ labels[task.status] }}</p>
      <p v-if="task.error_code">{{ ({ SERVER_RESTARTED: '服务在任务结束前停止，请重试；已发布结果保留。', WORKER_UNAVAILABLE: '训练进程异常退出，请重试并查看服务日志。', WORKER_TIMEOUT: '训练超过30分钟，进程已终止，可重试。', ADAPTER_REJECTED: '模型或发布校验未通过，请核对输入与运行环境。', QUEUE_FULL: '等待队列已满，请稍后重试。', TRAINING_FAILED: '后台任务执行失败，请检查运行日志。' } as Record<string,string>)[task.error_code] ?? task.error_code }}（任务失败不会替换当前成功发布）</p>
      <p v-if="task.result">实际训练及重算发布耗时 {{ task.result.elapsedSeconds }} 秒 · 模型 {{ task.result.model }}</p>
      <details><summary>本次任务与上传追溯</summary><p>任务编号 {{ task.id }}</p><p>城市 {{ task.city_id }} · 数据集 {{ task.dataset_id }}</p><p>上传编号 {{ task.import_ids?.join('、') }}</p><p>操作者 {{ task.operated_by }} · 更新时间 {{ task.updated_at }}</p><p v-if="task.result">发布任务 {{ task.result.publication.jobId }} · 数据截止 {{ task.result.dataCutoff }}</p>
        <div v-if="task.events?.length" data-testid="forecast-events"><p>执行记录（UTC，最近100条；重试后保留先前失败原因）</p><ul><li v-for="(event, i) in task.events" :key="i">{{ event.occurredAt }} · {{ event.actor }} · {{ event.action }} · {{ event.outcome }}</li></ul></div>
        <p v-else>该历史任务尚无本次版本新增的执行记录。</p>
      </details>
      <button v-if="role === 'ADMIN' && task.status === 'FAILED'" :disabled="busy" @click="start(true)">重试预测任务</button>
    </div>
    <p v-if="message" role="alert">{{ message }}</p>
  </div>
</template>
