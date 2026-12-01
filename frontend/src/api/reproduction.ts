export interface ReproductionDataset {
  id: string; name: string; cityId: string; cityName: string; sourceType: string;
  timezone: string; metric: string; unit: string; minDate: string; maxDate: string; observationCount: number
  logicalDatasetId?: string; taskFamily?: string
}
type JsonObject = Record<string, unknown>
const object = (value: unknown): value is JsonObject => typeof value === 'object' && value !== null && !Array.isArray(value)
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)
const sourceTypes = new Set(['teacher_reference_unverified', 'official_public_historical', 'official_open_data', 'baidu_authorized_live', 'baidu_official_response_offline', 'synthetic_test'])
function date(value: unknown): value is string {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value+'T00:00:00Z')) && new Date(value+'T00:00:00Z').toISOString().slice(0,10)===value
}
function validIdentity(value: JsonObject) {
  if (!['datasetId','cityId','timezone','unit'].every(k => typeof value[k]==='string' && value[k])) return false
  if (!sourceTypes.has(String(value.sourceType))) return false
  try { new Intl.DateTimeFormat('zh-CN',{timeZone:String(value.timezone)}).format() } catch { return false }
  return true
}
export function validateReproductionCatalog(value: unknown): { datasets: ReproductionDataset[] } {
  if (!object(value) || !Array.isArray(value.datasets)) throw new Error('数据目录格式不正确，请刷新后重试。')
  for (const row of value.datasets) {
    if (!object(row) || !validIdentity({...row,datasetId:row.id}) || !['id','name','cityName','metric'].every(k=>typeof row[k]==='string'&&row[k]) || !finite(row.observationCount) || row.observationCount<0 || !Number.isInteger(row.observationCount)) throw new Error('数据目录身份不完整，请刷新后重试。')
    const units:Record<string,string[]>= {congestionIndex:['指数','index'],speedKmh:['km/h','mph'],volume:['辆/小时','vehicles/hour']}
    if (!units[String(row.metric)]?.includes(String(row.unit))) throw new Error('数据指标与单位不匹配。')
    if (row.observationCount>0 && (!date(row.minDate)||!date(row.maxDate)||row.minDate>row.maxDate)) throw new Error('数据日期范围不正确。')
  }
  return value as unknown as { datasets: ReproductionDataset[] }
}
export function validateReproductionForecast(value: unknown): unknown {
  if (!object(value) || !Array.isArray(value.tasks) || !('release' in value)) throw new Error('预测结果格式不正确，请刷新后重试。')
  if (!value.tasks.every(t=>object(t)&&typeof t.id==='string'&&['WAITING','RUNNING','SUCCEEDED','FAILED'].includes(String(t.status)))) throw new Error('预测任务状态不正确。')
  if (value.release===null) return value
  const r=value.release
  if (!object(r)||!validIdentity(r)||!date(r.dataAsOf)||!date(r.dataCutoff)||!Array.isArray(r.predictions)||r.predictions.length!==7||!object(r.metrics)||!object(r.evaluation)) throw new Error('预测身份或日期不完整，请刷新后重试。')
  for (const split of ['validation','test']) {
    const candidates=r.evaluation[split]
    if (!object(candidates)||!['naive','seasonal7','random_forest','xgboost'].every(k=>object(candidates[k]))) throw new Error('模型候选评估不完整。')
  }
  for (const [i,p] of r.predictions.entries()) {
    const expected=new Date(Date.parse(r.dataAsOf+'T00:00:00Z')+(i+1)*86400000).toISOString().slice(0,10)
    if (!object(p)||p.date!==expected||!finite(p.value)||p.value<0) throw new Error('七日预测日期或数值不正确。')
  }
  for (const stats of [r.metrics,...['validation','test'].flatMap(split=>object(r.evaluation)&&object(r.evaluation[split])?Object.values(r.evaluation[split] as JsonObject):[])]) {
    if (!object(stats)||!['mse','rmse','mae'].every(k=>finite(stats[k])&&(stats[k] as number)>=0)||!(stats.r2===null||finite(stats.r2))||!finite(stats.sampleCount)||!Number.isInteger(stats.sampleCount)||stats.sampleCount<1) throw new Error('模型评估指标不正确。')
  }
  if (r.dataCutoff!==r.predictions[0]?.date) throw new Error('预测起点与数据截止不一致。')
  return value
}
export async function reproductionRequest(path: string, init: RequestInit = {}) {
  if (init.method && init.method !== 'GET') {
    const token = await fetch('/api/v1/auth/csrf', { credentials: 'same-origin' })
    if (!token.ok) throw new Error('安全凭证读取失败，请重试。')
    const csrf = await token.json()
    init.headers = { ...init.headers, [csrf.headerName]: csrf.token }
  }
  const response = await fetch('/api/v1/' + path, { ...init, credentials: 'same-origin' })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const labels:Record<string,string>={INSUFFICIENT_CONTINUOUS_HISTORY:'连续历史不足，请选择有完整历史的城市或区域。',NOT_RETRYABLE:'该任务不能再次重试，请刷新任务状态。',LAST_ADMIN_REQUIRED:'至少保留一个启用的管理员账号。',SELF_ROLE_CHANGE:'请用另一管理员账号修改当前账号权限。',INVALID_CURRENT_PASSWORD:'当前密码不正确。',PASSWORD_LENGTH_12_72:'密码须为12–72个字符。',INVALID_PROFILE:'资料格式不正确，请检查名称、介绍或头像。',USERNAME_EXISTS:'用户名已存在，请更换。',INVALID_AVATAR:'请选择符合格式和尺寸要求的头像。'}
    throw new Error(response.status === 401 ? '请在数据管理中登录后操作。' : response.status === 403 ? '当前账号没有操作权限。' : `${labels[body.code]??body.code??body.message??'读取失败，请重试。'} (${response.status})`)
  }
  if (response.status===204) return null
  const value=await response.json()
  if (path.split('?')[0]==='reproduction/catalog') return validateReproductionCatalog(value)
  if (path.split('?')[0]==='reproduction/forecast') return validateReproductionForecast(value)
  return value
}
export const jsonBody = (body: unknown, method = 'POST'): RequestInit => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
