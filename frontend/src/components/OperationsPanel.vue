<script setup lang="ts">
import { onMounted, ref } from 'vue'
import CityUploadWizard from './CityUploadWizard.vue'
const emit = defineEmits<{ imported: [value: { cityId: string; datasetId: string }] }>()

const identity = ref<{ username: string; role: string } | null>(null)
const registering = ref(false), registrationEnabled = ref(false), confirmPassword = ref('')
const username = ref(''), password = ref(''), message = ref(''), busy = ref(false)
const tasks = ref<Record<string, unknown[]> | null>(null)
const proposal = ref<Record<string, unknown> | null>(null), importId = ref(''), confirmed = ref(false)
const review = ref(''), file = ref<File | null>(null)
let csrf: { headerName: string; token: string } | null = null
async function request(path: string, init: RequestInit = {}) {
  if (init.method === 'POST') {
    const response = await fetch('/api/v1/auth/csrf', { credentials: 'same-origin' })
    if (!response.ok) throw new Error(`获取安全凭证失败 (${response.status})`)
    csrf = await response.json() as typeof csrf
    init.headers = { ...init.headers, [csrf!.headerName]: csrf!.token }
  }
  const response = await fetch('/api/v1/' + path, { ...init, credentials: 'same-origin' })
  if (response.status === 401) { identity.value = null; window.dispatchEvent(new Event('commute-auth-changed')); throw new Error(path === 'auth/login' ? '账号或密码错误，请重新输入。' : '请登录，或会话已经失效 (401)') }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    const labels: Record<string, string> = { REGISTRATION_DISABLED: '本机演示注册已关闭，请使用已有账号登录。', USERNAME_EXISTS: '该用户名已存在，请换一个用户名（区分大小写）。', INVALID_USERNAME: '用户名须为3–64位英文字母、数字、下划线或短横线。', INVALID_PASSWORD: '密码须为16–72个字符，且UTF-8编码不超过72字节（中文通常占3字节）。', PASSWORD_MISMATCH: '两次密码不一致，请重新输入。', INVALID_REGISTRATION_FIELDS: '注册表单格式不正确，请重新填写。', REGISTRATION_RATE_LIMIT: '提交过于频繁，请稍候再试（最多等待一分钟）。', FORBIDDEN: '当前账号无操作权限或安全凭证已失效，请重试。', SERVICE_UNAVAILABLE: '服务暂时不可用，请稍后重试。', INTERNAL_ERROR: '服务异常，操作未完成，请稍后重试。', REGISTRATION_TOO_LARGE: '注册内容过长，请按表单要求填写。', INVALID_FILENAME: '请使用英文字母、数字、下划线、点或短横线命名 CSV/JSON 文件，名称不要超过100个字符。', FILE_SIZE: '文件必须非空且不超过2 MiB。', FILE_TYPE: '文件类型不受支持，请选择 CSV 或平面 JSON。', ADAPTER_REJECTED: '文件未通过检查，请核对编码、表头、记录格式和行数限制。' }
    throw new Error(`${labels[error.code] ?? '操作被拒绝'} (${error.code ?? response.status})`)
  }
  return response.json()
}
async function perform(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true; message.value = ''
  try { await action() } catch (e) { message.value = e instanceof TypeError ? '无法连接服务，请检查服务是否运行后重试。' : e instanceof Error ? e.message : '操作失败' }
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
    proposal.value = null; importId.value = ''; confirmed.value = false; review.value = ''; csrf = null
    window.dispatchEvent(new Event('commute-auth-changed')); message.value = '已退出登录。'
  })
}
async function upload() {
  await perform(async () => {
    if (!file.value) throw new Error('先选择 CSV 或 JSON 文件')
    const body = new FormData(); body.append('file', file.value)
    const result = await request('operations/uploads', { method: 'POST', body })
    importId.value = result.id; proposal.value = result.proposal; confirmed.value = false
    message.value = '分析完成。请核对字段、单位、时区、来源许可及用途后确认。'
  })
}
async function confirm() {
  await perform(async () => {
    const parsed = JSON.parse(review.value)
    const result = await request(`operations/imports/${importId.value}/confirm`, { method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ review: parsed, acknowledgement: proposal.value?.proposalSha256 }) })
    confirmed.value = true; message.value = `已确认：${result.configurationSha256}，操作者 ${result.confirmedBy}`
  })
}
async function execute(retryId?: string) {
  await perform(async () => {
    const result = await request(`operations/imports/${retryId || importId.value}/${retryId ? 'retry' : 'execute'}`, { method: 'POST' })
    message.value = `任务 ${result.jobId}：${result.status}，适用性 ${result.quality.status}`; await refresh()
  })
}
onMounted(async () => {
  try { registrationEnabled.value = (await request('auth/registration')).enabled } catch { message.value = '无法获取注册状态，请稍后重试。' }
  try { identity.value = await request('auth/me'); await refresh() } catch { /* Anonymous entry displays the login form. */ }
})
</script>

<template>
  <section class="panel operations-panel" aria-labelledby="operations-title">
    <h2 id="operations-title">权限与运行管理</h2>
    <p>管理员可上传并确认映射；只读账号可查看任务。分析功能无需登录。</p>
    <p><a href="/demo/template.csv" download>下载模板</a> · <a href="/demo/alpha-synthetic.csv" download>下载演示数据 A（原创合成城市）</a> · <a href="/demo/beta-synthetic.csv" download>下载演示数据 B</a> · <a href="/demo/problem-synthetic.csv" download>下载问题样例</a></p>
    <div v-if="!identity">
      <div aria-label="账号操作">
        <button type="button" :aria-pressed="!registering" :disabled="busy" @click="switchMode(false)">登录</button>
        <button v-if="registrationEnabled" type="button" :aria-pressed="registering" :disabled="busy" @click="switchMode(true)">注册</button>
      </div>
      <p v-if="!registrationEnabled">注册当前不可用，请使用已有账号登录。</p>
      <form @submit.prevent="registering ? register() : login()" class="operations-form">
        <p v-if="registering">本机演示账号拥有管理员权限，可上传、确认、入库及发起预测。首次注册，以后直接登录；请勿填写其他服务的密码。</p>
        <label>账号<input v-model="username" autocomplete="username" required maxlength="64" :disabled="busy"></label>
        <p v-if="registering">用户名：3–64位英文字母、数字、下划线或短横线，区分大小写（例如 Demo 与 demo 是不同账号）。</p>
        <label>密码<input v-model="password" type="password" :autocomplete="registering ? 'new-password' : 'current-password'" required maxlength="72" :disabled="busy"></label>
        <template v-if="registering">
          <p>密码：16–72个字符，UTF-8编码最多72字节；英文字母、数字占1字节，中文通常占3字节。旧账号登录规则不变。</p>
          <label>确认密码<input v-model="confirmPassword" type="password" autocomplete="new-password" required maxlength="72" :disabled="busy"></label>
        </template>
        <button type="submit" :disabled="busy">{{ busy ? '正在提交…' : registering ? '注册账号' : '登录账号' }}</button>
      </form>
    </div>
    <template v-else>
      <p data-testid="identity">{{ identity.username }} · {{ identity.role === 'ADMIN' ? '管理员' : '只读用户' }}</p>
      <button :disabled="busy" @click="logout">退出</button>
      <button :disabled="busy" @click="perform(refresh)">刷新任务</button>
      <div v-if="identity.role === 'ADMIN'" class="operations-form">
        <h3>1. 上传与字段分析</h3>
        <p>限 2 MiB、20,000 行、400 列的 CSV / 平面 JSON；文件名使用英文字符。仅上传有权使用的文件，原始文件保留于私有目录。</p>
        <label>数据文件<input type="file" accept=".csv,.json" @change="file = ($event.target as HTMLInputElement).files?.[0] ?? null"></label>
        <button :disabled="busy || !file" @click="upload">上传并分析</button>
        <template v-if="proposal">
          <CityUploadWizard :key="importId" :proposal="proposal" :import-id="importId" @changed="refresh" @imported="emit('imported', $event)" />
          <details><summary>高级研究 JSON 配置（仅隔离研究路径）</summary>
          <p>字段分析完成，建议状态：{{ proposal.state }}。建议本身不可执行。</p>
          <details><summary>查看字段、候选映射及未确认项</summary><pre data-testid="proposal">{{ JSON.stringify(proposal, null, 2) }}</pre></details>
          <h3>2. 核对与确认映射</h3>
          <p>填写完整审查 JSON：字段、目标与单位、时区、频率、空间粒度、缺失策略、数据集版本、来源及许可用途。确认绑定当前文件哈希，保存后不可改写。</p>
          <label>完整映射审查 JSON<textarea v-model="review" rows="15" spellcheck="false" aria-label="完整映射审查 JSON" /></label>
          <button :disabled="busy || confirmed || !review.trim()" @click="confirm">确认映射与使用权</button>
          <h3>3. 导入与质量检查</h3>
          <p>复用 S7 标准化和任务适用性检查。成功仅产生隔离研究输入；训练和正式发布仍使用既有受控离线流程。</p>
          <button :disabled="busy || !confirmed" @click="execute()">执行导入校验</button>
          </details>
        </template>
      </div>
      <div v-if="tasks" class="operations-tasks">
        <template v-for="name in ['imports', 'etl', 'hive', 'ml']" :key="name">
          <h3>{{ { imports: '导入校验', etl: 'ETL 批次', hive: 'Hive 发布', ml: 'ML 任务' }[name] || name }}</h3>
          <p v-if="!tasks[name]?.length">暂无任务</p>
          <div v-for="(item, index) in tasks[name]" :key="index" class="task-card">
            <p><strong>{{ (item as Record<string, unknown>).status }}</strong> · {{ (item as Record<string, unknown>).id || (item as Record<string, unknown>).batch_id || (item as Record<string, unknown>).release_id || (item as Record<string, unknown>).job_id }}</p>
            <p v-if="(item as Record<string, unknown>).error_code">失败原因：{{ (item as Record<string, unknown>).error_code }}</p>
            <details><summary>版本、批次与操作追溯</summary><pre>{{ JSON.stringify(item, null, 2) }}</pre></details>
            <button v-if="identity.role === 'ADMIN' && name === 'imports' && (item as Record<string, unknown>).status === 'FAILED' && Number((item as Record<string, unknown>).attempts) < 3"
              :disabled="busy" @click="execute(String((item as Record<string, unknown>).import_id))">重试失败导入</button>
          </div>
        </template>
      </div>
    </template>
    <p role="status" data-testid="operations-message">{{ message }}</p>
  </section>
</template>

<style scoped>
.operations-panel { margin-block: 1.5rem; padding: clamp(16px, 3vw, 32px); min-width: 0; }
.operations-form { display: grid; gap: 12px; margin-block: 20px; }
.operations-form > * { min-width: 0; }
label { display: grid; gap: 6px; }
input, textarea { max-width: 100%; min-width: 0; padding: 10px; border: 1px solid #bdc8cf; border-radius: 6px; font: inherit; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f5f7; padding: 12px; max-height: 380px; overflow: auto; font-size: 12px; }
button { padding: 8px 14px; margin: 4px; cursor: pointer; }
button:disabled { cursor: default; opacity: .5; }
.task-card { border: 1px solid #dce3e7; padding: 12px; margin-block: 10px; border-radius: 6px; overflow-wrap: anywhere; }
summary { cursor: pointer; padding-block: 6px; }
</style>
