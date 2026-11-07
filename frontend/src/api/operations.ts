export async function operation(path: string, init: RequestInit = {}): Promise<any> {
  if (init.method === 'POST') {
    const res = await fetch('/api/v1/auth/csrf', { credentials: 'same-origin' })
    if (!res.ok) throw new Error('无法获取安全凭证')
    const csrf = await res.json()
    init.headers = { ...init.headers, [csrf.headerName]: csrf.token }
  }
  const res = await fetch('/api/v1/' + path, { ...init, credentials: 'same-origin' })
  const data = await res.json()
  if (!res.ok) {
    const labels: Record<string, string> = {
      INSUFFICIENT_HISTORY_OR_COVERAGE: '历史不足或覆盖不完整：需至少365个连续UTC日，每天四个6小时时段，且同日采集。',
      NO_IMPORTED_CITY_DATA: '该城市和数据集尚无成功导入的数据。', QUALITY_REJECTED: '存在错误记录，整份文件拒绝入库，请修正后重新上传。',
      MODEL_RUNTIME_MISMATCH: 'Python 模型环境未通过正式依赖检查，请按启动说明修复环境。',
      FILE_METADATA_CONFLICT: '确认配置与文件声明的城市、数据集、版本、单位、时区或采样粒度不一致，请重新核对，不能静默覆盖。',
      CITY_LEVEL_REQUIRED: '文件包含区域、道路或其他目标记录，不能当作城市观测导入。',
      AMBIGUOUS_FIELD_MAPPING: '多个指标选择了同一字段，请分别明确选择观测时间、速度和拥堵字段。',
      CONFIRM_COLLECTION_TIME: '文件存在采集时间字段时必须使用原字段；只有未提供采集时间时才能明确声明即时采集，不能覆盖原采集时间。',
      DATA_CONFLICT: '与既有数据存在冲突，本次观测写入已回滚。', SERVER_RESTARTED: '服务在任务完成前停止，请重试。',
      ADAPTER_REJECTED: '文件或配置未通过校验，请核对字段、单位、时间与数据来源。',
      ALREADY_STARTED: '任务已经发起，请查看已有任务。', UNAUTHORIZED: '请先在数据管理页登录管理员账号。', FORBIDDEN: '当前账号无管理写入权限。',
    }
    throw new Error(`${labels[data.code] ?? '操作被拒绝'} (${data.code ?? res.status})`)
  }
  return data
}
