<script setup lang="ts">
import { onMounted, onUnmounted, ref, type Ref } from 'vue'
import CityUploadWizard from './CityUploadWizard.vue'
import AccountPanel from './AccountPanel.vue'
const emit = defineEmits<{ imported: [value: { cityId: string; datasetId: string; target?:string }] }>()

const identity = ref<{ username: string; role: string } | null>(null)
const registering = ref(false), registrationEnabled = ref(false), confirmPassword = ref('')
const username = ref(''), password = ref(''), message = ref(''), busy = ref(false)
const tasks = ref<Record<string, unknown[]> | null>(null)
const proposal = ref<Record<string, unknown> | null>(null), importId = ref(''), confirmed = ref(false)
const review = ref(''), file = ref<File | null>(null)
const uploadReset=ref(0)
function newUpload() { file.value=null; uploadVersion++; uploadReset.value++; proposal.value=null; importId.value=''; confirmed.value=false; advancedConfirmed.value=false; review.value=''; uploadMessage.value=''; advancedMessage.value='' }
const tab = ref('current'), uploadMessage = ref(''), historyMessage = ref(''), advancedMessage = ref(''), advancedConfirmed = ref(false)
let uploadVersion = 0
function selectFile(event:Event) { file.value=($eventFile(event)); uploadVersion++; proposal.value=null; importId.value=''; confirmed.value=false; advancedConfirmed.value=false; review.value=''; uploadMessage.value=''; advancedMessage.value='' }
function $eventFile(event:Event) { return (event.target as HTMLInputElement).files?.[0] ?? null }
let csrf: { headerName: string; token: string } | null = null
async function request(path: string, init: RequestInit = {}) {
  if (init.method === 'POST') {
    const response = await fetch('/api/v1/auth/csrf', { credentials: 'same-origin' })
    if (!response.ok) throw new Error(`获取安全凭证失败 (${response.status})`)
    csrf = await response.json() as typeof csrf
    init.headers = { ...init.headers, [csrf!.headerName]: csrf!.token }
  }
  const response = await fetch('/api/v1/' + path, { ...init, credentials: 'same-origin' })
  if (response.status === 401) { identity.value = null; if(path!=='auth/me') window.dispatchEvent(new Event('commute-auth-changed')); throw new Error(path === 'auth/login' ? '账号或密码错误，请重新输入。' : '请登录，或会话已经失效 (401)') }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    const labels: Record<string, string> = { REGISTRATION_DISABLED: '本机演示注册已关闭，请使用已有账号登录。', USERNAME_EXISTS: '该用户名已存在，请换一个用户名（区分大小写）。', INVALID_USERNAME: '用户名须为3–64位英文字母、数字、下划线或短横线。', INVALID_PASSWORD: '密码须为16–72个字符，且UTF-8编码不超过72字节（中文通常占3字节）。', PASSWORD_MISMATCH: '两次密码不一致，请重新输入。', INVALID_REGISTRATION_FIELDS: '注册表单格式不正确，请重新填写。', REGISTRATION_RATE_LIMIT: '提交过于频繁，请稍候再试（最多等待一分钟）。', FORBIDDEN: '当前账号无操作权限或安全凭证已失效，请重试。', SERVICE_UNAVAILABLE: '服务暂时不可用，请稍后重试。', INTERNAL_ERROR: '服务异常，操作未完成，请稍后重试。', REGISTRATION_TOO_LARGE: '注册内容过长，请按表单要求填写。', INVALID_FILENAME: '文件名可含中文、空格和括号，须为 CSV/JSON，完整名称最多100个Unicode字符；不可含路径、控制字符或连续双点。', FILE_SIZE: '文件必须非空且不超过2 MiB。', FILE_TYPE: '文件类型不受支持，请选择 CSV 或平面 JSON。', ADAPTER_REJECTED: '文件未通过检查，请核对编码、表头、记录格式和行数限制。' }
    throw new Error(`${labels[error.code] ?? '操作被拒绝'} (${error.code ?? response.status})`)
  }
  return response.json()
}
async function perform(action: () => Promise<void>, feedback: Ref<string> = message) {
  if (busy.value) return
  busy.value = true; feedback.value = ''
  try { await action() } catch (e) { feedback.value = e instanceof TypeError ? '无法连接服务，请检查服务是否运行后重试。' : e instanceof Error ? e.message : '操作失败' }
  finally { busy.value = false }
}
async function refresh() { tasks.value = await request('operations/tasks') }
async function login() {
  await perform(async () => {
    try {
      await request('auth/login', { method: 'POST', body: new URLSearchParams({ username: username.value, password: password.value }) })
      identity.value = await request('auth/me'); window.dispatchEvent(new Event('commute-auth-changed')); message.value = '登录成功。'; await refresh()
    } finally { password.value = '' }
  })
}
async function register() {
  await perform(async () => {
    try {
      if (!/^[a-zA-Z0-9_-]{3,64}$/.test(username.value)) throw new Error('用户名须为3–64位英文字母、数字、下划线或短横线。')
      if (password.value.length < 16 || password.value.length > 72 || new TextEncoder().encode(password.value).length > 72) throw new Error('密码须为16–72个字符，且UTF-8编码不超过72字节。')
      if (password.value !== confirmPassword.value) throw new Error('两次密码不一致，请重新输入。')
      await request('auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: username.value, password: password.value, confirmPassword: confirmPassword.value }) })
      registering.value = false; message.value = '注册成功，请使用刚才设置的密码登录。'
    } finally { password.value = ''; confirmPassword.value = '' }
  })
}
function switchMode(value: boolean) { registering.value = value; password.value = ''; confirmPassword.value = ''; message.value = '' }
async function logout() {
  await perform(async () => {
    await request('auth/logout', { method: 'POST' }); identity.value = null; tasks.value = null
    proposal.value = null; file.value=null; uploadVersion++; importId.value = ''; confirmed.value = false; advancedConfirmed.value=false; review.value = ''; csrf = null
    window.dispatchEvent(new Event('commute-auth-changed')); message.value = '已退出登录。'
  })
}
async function upload() {
  const version=uploadVersion
  await perform(async () => {
    if (!file.value) throw new Error('先选择 CSV 或 JSON 文件')
    const body = new FormData(); body.append('file', file.value)
    const result = await request('operations/uploads', { method: 'POST', body })
    if(version!==uploadVersion) return
    importId.value=result.id; proposal.value=result.proposal; confirmed.value=false
    uploadMessage.value='上传与预览完成。请继续核对字段和来源。'
  }, uploadMessage)
}
async function confirm() {
  await perform(async () => {
    const parsed = JSON.parse(review.value)
    const result = await request(`operations/imports/${importId.value}/confirm`, { method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ review: parsed, acknowledgement: proposal.value?.proposalSha256 }) })
    confirmed.value = true; advancedConfirmed.value=true; advancedMessage.value = `已确认：${result.configurationSha256}，操作者 ${result.confirmedBy}`
  }, advancedMessage)
}
async function execute(retryId?: string) {
  await perform(async () => {
    const result = await request(`operations/imports/${retryId || importId.value}/${retryId ? 'retry' : 'execute'}`, { method: 'POST' })
    historyMessage.value = `任务 ${result.jobId}：${result.status}，适用性 ${result.quality.status}`; await refresh()
  }, historyMessage)
}
async function identityChanged() { try { identity.value=await request('auth/me') } catch { identity.value=null; tasks.value=null; proposal.value=null; importId.value=''; confirmed.value=false; advancedConfirmed.value=false; file.value=null; uploadVersion++ } }
function refreshHistory() { return perform(refresh,historyMessage) }
const copied=ref<unknown>(null)
async function copyTask(item:unknown) { try { await navigator.clipboard.writeText(JSON.stringify(item,null,2)); copied.value=item } catch { historyMessage.value='复制未获允许，请展开追溯并手动复制。' } }
function taskTime(item:any) { return item.updated_at ?? item.finished_at ?? item.published_at ?? item.started_at ?? '时间未提供' }
function contextOf(item:any) { return [item.city_id,item.dataset_id].filter(Boolean).join(' / ') || '此历史接口未提供城市上下文，详见追溯记录' }
onUnmounted(()=>window.removeEventListener('commute-auth-changed',identityChanged))
onMounted(async () => { window.addEventListener('commute-auth-changed',identityChanged)

  try { registrationEnabled.value = (await request('auth/registration')).enabled } catch { message.value = '无法获取注册状态，请稍后重试。' }
  try { identity.value = await request('auth/me'); await refresh() } catch { /* Anonymous entry displays the login form. */ }
})
</script>

<template>
  <section class="panel operations-panel" aria-labelledby="operations-title">
    <div class="management-heading">
<div>
<h2 id="operations-title">城市数据导入</h2>
<p>逐步核对文件、字段和质量；确认入库后再查看统计或发起预测。</p>
</div>
<div v-if="identity" class="identity-bar">
<span data-testid="identity">{{identity.username}} · {{identity.role==='ADMIN'?'管理员':'只读用户'}}</span>
<button :disabled="busy" @click="logout">退出</button>
</div>
</div>
    <div v-if="!identity" class="auth-area">
      <div aria-label="账号操作">
<button type="button" :aria-pressed="!registering" :disabled="busy" @click="switchMode(false)">登录</button>
<button v-if="registrationEnabled" type="button" :aria-pressed="registering" :disabled="busy" @click="switchMode(true)">注册</button>
</div>
      <p v-if="!registrationEnabled">注册当前不可用，请使用已有账号登录。</p>
<p>分析无需登录。管理员可导入和发起预测，只读账号可查看历史任务。</p>
      <form @submit.prevent="registering?register():login()" class="operations-form auth-form">
<label>账号<input v-model="username" autocomplete="username" required maxlength="64" :disabled="busy">
</label>
<label>密码<input v-model="password" type="password" :autocomplete="registering?'new-password':'current-password'" required maxlength="72" :disabled="busy">
</label>
<template v-if="registering">
<p>本机演示注册创建管理员。用户名3–64位英文字母、数字、下划线或短横线，区分大小写。密码16–72字符且UTF-8不超过72字节，请勿使用其他服务的密码。</p>
<label>确认密码<input v-model="confirmPassword" type="password" autocomplete="new-password" required maxlength="72" :disabled="busy">
</label>
</template>
<div>
<button class="primary-action" type="submit" :disabled="busy">{{busy?'正在提交…':registering?'注册账号':'登录账号'}}</button>
<p role="status" data-testid="operations-message">{{message}}</p>
</div>
</form>
    </div>
    <template v-else>
      <p v-if="message" role="status">{{message}}</p>
      <div class="management-tabs" aria-label="数据管理区域">
<button :aria-pressed="tab==='current'" @click="tab='current'">本次导入</button>
<button :aria-pressed="tab==='history'" @click="tab='history';refreshHistory()">历史任务</button>
<button :aria-pressed="tab==='account'" @click="tab='account'">账户管理</button>
</div>
      <div v-show="tab==='current'" class="current-upload">
        <p v-if="identity.role!=='ADMIN'" class="reader-notice">只读账号可以查看历史任务，无权上传、确认或入库。</p>
        <template v-else>
          <section class="upload-step" :class="{completed:proposal}">
<button v-if="proposal" type="button" @click="newUpload" :disabled="busy">选择新文件</button>
<details :open="!proposal">
<summary>{{proposal?'已完成：上传与预览':'当前步骤：选择文件'}}</summary>
<div class="step-heading">
<span class="step-number">1</span>
<div>
<h3>选择文件与预览</h3>
<p>{{proposal?'文件预览已生成。':'选择有权使用的城市级 CSV 或平面 JSON。'}}</p>
</div>
</div>
            <details class="sample-downloads">
<summary>下载模板与示例数据</summary>
<p>
<a href="/demo/template.csv" download>模板</a> · <a href="/demo/alpha-synthetic.csv" download>ALPHA 城演示数据</a> · <a href="/demo/beta-synthetic.csv" download>BETA 城演示数据</a> · <a href="/demo/problem-synthetic.csv" download>问题样例</a>
</p>
</details>
            <p class="file-rules">支持中文、空格、括号等常见下载文件名，如 alpha-synthetic (1).csv。限2 MiB、20,000行、400列；不可含路径或控制字符。</p>
            <label>数据文件<input :key="uploadReset" type="file" accept=".csv,.json" :disabled="busy" @change="selectFile">
</label>
<div class="action-feedback">
<button class="primary-action" :disabled="busy || !file" @click="upload">{{busy?'正在处理…':'上传并分析'}}</button>
<p role="status" data-testid="upload-message">{{uploadMessage}}</p>
</div>
</details>
          </section>
          <CityUploadWizard v-if="proposal" :key="importId" :proposal="proposal" :import-id="importId" :locked="advancedConfirmed" @confirmed="confirmed=true" @changed="refresh" @imported="emit('imported',$event)" />
          <details v-if="proposal" class="advanced-research">
<summary>高级研究 JSON 路径</summary>

<details>
<summary>提案与候选映射</summary>
<pre data-testid="proposal">{{JSON.stringify(proposal,null,2)}}</pre>
</details>
<label>完整映射审查 JSON<textarea v-model="review" rows="10" spellcheck="false" aria-label="完整映射审查 JSON" :disabled="confirmed || busy" />
</label>
<button :disabled="busy || confirmed || !review.trim()" @click="confirm">确认映射与使用权</button>
<p role="status">{{advancedMessage}}</p>
<button :disabled="busy || !advancedConfirmed" @click="execute()">执行导入校验</button>
<p role="status">{{historyMessage}}</p>
</details>
        </template>
      </div>
      <section v-if="tab==='history'" class="operations-tasks" aria-label="历史任务记录">
<header>
<h3>历史任务记录</h3>

<button :disabled="busy" @click="refreshHistory()">刷新任务</button>
<p role="status">{{historyMessage}}</p>
</header>
<template v-if="tasks">
<details v-for="name in ['imports','etl','hive','ml']" :key="name" :open="name==='imports'">
<summary>{{({imports:'导入校验',etl:'ETL 批次',hive:'Hive 发布',ml:'ML 任务'} as Record<string,string>)[name]}} · {{tasks[name]?.length ?? 0}} 条</summary>
<p v-if="!tasks[name]?.length">暂无任务</p>
<article v-for="(item,index) in tasks[name]" :key="index" class="task-card">
<div class="task-summary">
<strong>{{(item as any).status}}</strong>
<time>{{taskTime(item)}}</time>
</div>
<p>{{contextOf(item)}}</p>
<p v-if="(item as any).error_code">历史失败原因：{{(item as any).error_code}}</p>
<details>
<summary>任务详情</summary>
<pre>{{JSON.stringify(item,null,2)}}</pre>
<button @click="copyTask(item)">{{copied===item?'已复制':'复制追溯 JSON'}}</button>
</details>
<button v-if="identity.role==='ADMIN' && name==='imports' && (item as any).status==='FAILED' && Number((item as any).attempts)<3" :disabled="busy" @click="execute(String((item as any).import_id))">重试失败导入</button>
</article>
</details>
</template>
</section>
      <AccountPanel v-if="tab==='account'" :role="identity.role" />
    </template>
  </section>
</template>
<style scoped>
.operations-panel {min-width:0;max-width:100%;}.operations-panel :is(p,span,dd) {overflow-wrap:anywhere;}.management-heading {display:flex;justify-content:space-between;gap:24px;align-items:start;margin-bottom:20px;}.management-heading p {color:var(--muted);margin-top:6px;}.identity-bar {display:flex;gap:12px;align-items:center;flex-wrap:wrap;font-size:14px;}.operations-form {display:grid;gap:16px;}.auth-area {background:#fff;padding:24px;border-radius:8px;max-width:740px;}.auth-area>p {margin:14px 0;}.auth-form {max-width:560px;}.management-tabs {display:flex;gap:12px;border-bottom:1px solid #d4dfdc;padding:0 0 16px;margin-bottom:24px;}.management-tabs [aria-pressed=true] {background:#176b6b;color:#fff;border-color:#176b6b;}.upload-step {background:#fff;padding:24px;border-radius:8px;}.step-heading {display:flex;gap:14px;align-items:start;margin-bottom:16px;}.step-number {background:#e6f1ec;color:#176b6b;min-width:32px;text-align:center;border-radius:4px;font-size:18px;}.step-heading p,.file-rules {color:var(--muted);}.file-rules {margin:12px 0 16px;}.sample-downloads {margin-block:10px;}.sample-downloads a {color:#176b6b;}.action-feedback {display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:16px;}label {display:grid;gap:6px;min-width:0;}input,textarea {width:100%;max-width:100%;}pre {white-space:pre-wrap;overflow-wrap:anywhere;background:#eef3f0;padding:16px;max-height:360px;overflow:auto;font-size:13px;}.advanced-research {margin-top:24px;border-top:1px solid #d4dfdc;padding-top:16px;}.advanced-research label {margin-block:16px;}.task-card {padding:18px 0;border-bottom:1px solid #d4dfdc;overflow-wrap:anywhere;}.task-summary {display:flex;gap:16px;align-items:center;flex-wrap:wrap;}.task-summary time {font-size:14px;color:var(--muted);}.operations-tasks>details {margin-top:18px;}.reader-notice {padding:24px;background:#fff;}summary {padding-block:8px;cursor:pointer;}button {margin:0;}@media(max-width:650px){.management-heading{display:block;}.identity-bar{margin-top:16px;}.upload-step,.auth-area{padding:18px;}.action-feedback{display:block;}.action-feedback p{margin-top:10px;}}
</style>
