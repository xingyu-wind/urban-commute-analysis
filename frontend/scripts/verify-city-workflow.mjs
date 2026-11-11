// Real browser + live Java + dedicated MySQL + actual Python models. No mocking.
import { chromium, expect as baseExpect } from '@playwright/test'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { browserChannels } from '../config/runtime.ts'
import { execFileSync } from 'node:child_process'

const root=process.cwd(), output=path.resolve(process.argv[2]), mode=process.argv[3]??'full'
mkdirSync(path.dirname(output),{recursive:true})
mkdirSync(output,{recursive:false})
const expect=baseExpect.configure({timeout:60000}), base='http://127.0.0.1:5173'
const evidence={noRequestMocking:true, mode, startedAt:new Date().toISOString(), steps:[], cities:{}, pageErrors:[]}
const save=()=>writeFileSync(path.join(output,'summary.json'),JSON.stringify(evidence,null,2))
const step=(name,value={})=>{evidence.steps.push({name,...value});save();console.log('PASS '+name)}
let browser, page
async function get(route) { const r=await page.request.get(base+route);expect(r.ok()).toBe(true);return r.json() }
async function post(route,body) {
  return page.evaluate(async({route,body})=>{
    const csrf=await(await fetch('/api/v1/auth/csrf')).json()
    const r=await fetch(route,{method:'POST',headers:{'Content-Type':'application/json',[csrf.headerName]:csrf.token},body:JSON.stringify(body)})
    return {status:r.status,data:await r.json()}
  },{route,body})
}
async function login(role) {
  if((await page.request.get(base+'/api/v1/auth/me')).status()===200) await post('/api/v1/auth/logout',{})
  await page.goto(base+'/?acceptance='+Date.now()+'#management')
  await expect(page.getByLabel('账号',{exact:true})).toBeVisible()
  await page.getByLabel('账号',{exact:true}).fill(process.env['CITY_'+role+'_USER'])
  await page.getByLabel('密码',{exact:true}).fill(process.env['CITY_'+role+'_PASSWORD'])
  await page.getByRole('button',{name:'登录账号',exact:true}).click()
  await expect(page.getByTestId('identity')).toContainText(role==='ADMIN'?'管理员':'只读用户')
}
async function apiImport(content,name='failure-test.csv',execute=true,reviewOverride={},expectedConfirmation=200) {
  const upload=await page.evaluate(async({content,name})=>{
    const csrf=await(await fetch('/api/v1/auth/csrf')).json(),body=new FormData()
    body.append('file',new File([content],name,{type:'text/csv'}))
    const response=await fetch('/api/v1/operations/uploads',{method:'POST',headers:{[csrf.headerName]:csrf.token},body})
    return {status:response.status,data:await response.json()}
  },{content,name})
  expect(upload.status).toBe(200)
  const {id,proposal}=upload.data,city=proposal.city
  const mapping=Object.fromEntries(Object.entries(city.suggestions).map(([k,v])=>[k,v[0]??'']))
  const review={mode:'city-upload-v1',mapping,...city.metadata,collected_policy:'field',level:'CITY',rights_confirmed:true,...reviewOverride}
  const confirmed=await post(`/api/v1/operations/imports/${id}/confirm`,{review,acknowledgement:proposal.proposalSha256})
  expect(confirmed.status).toBe(expectedConfirmation)
  if(expectedConfirmation!==200)return confirmed
  return execute?post(`/api/v1/operations/imports/${id}/execute`,{}):{id,confirmed}
}
async function upload(name) {
  await page.getByRole('button',{name:'数据管理',exact:true}).click()
  await page.getByLabel('数据文件',{exact:true}).setInputFiles(path.join(root,'frontend/public/demo',name))
  await page.getByRole('button',{name:'上传并分析',exact:true}).click()
  await expect(page.getByRole('button',{name:'确认映射并检查质量',exact:true})).toBeVisible()
  await page.getByLabel('统计层级确认',{exact:true}).selectOption('CITY')
  await page.getByRole('checkbox').check()
  await page.getByRole('button',{name:'确认映射并检查质量',exact:true}).click()
  await expect(page.getByTestId('quality-report')).toBeVisible()
  return page.getByTestId('quality-report').innerText()
}
async function importFile(name) {
  const report=await upload(name)
  expect(report).toContain('READY')
  const response=page.waitForResponse(r=>r.url().includes('/execute')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'确认导入数据库',exact:true}).click()
  const result=await(await response).json()
  expect(result.status).toBe('SUCCEEDED')
  await expect(page.getByTestId('city-import-message')).toContainText('入库成功')
  return result
}
async function verifyStats(variant) {
  const query=new URLSearchParams({cityId:`demo-${variant}`,datasetId:`demo-${variant}-v1`,from:'2026-10-12T00:00:00Z',to:'2026-10-19T00:00:00Z'})
  const summary=await get('/api/v1/traffic/summary?'+query), series=await get('/api/v1/traffic/series?'+query+'&granularity=day')
  // Independent CSV arithmetic in JS, without using Python/DB aggregation.
  const lines=readFileSync(path.join(root,`frontend/public/demo/${variant}-synthetic.csv`),'utf8').replace(/^\uFEFF/,'').trim().split(/\r?\n/)
  const headers=lines.shift().split(','), index=Object.fromEntries(headers.map((k,i)=>[k,i]))
  const rows=lines.map(l=>l.split(',')).filter(r=>r[index.observed_at]>='2026-10-12'&&r[index.observed_at]<'2026-10-19')
  const speed=rows.reduce((n,r)=>n+Number(r[index.avg_speed_kmh]),0)/rows.length
  const congestion=rows.reduce((n,r)=>n+Number(r[index.congestion_index]),0)/rows.length
  expect(summary.data.metrics.sampleCount).toBe(rows.length)
  expect(summary.data.metrics.avgSpeedKmh).toBeCloseTo(speed,2)
  expect(summary.data.metrics.congestionIndex).toBeCloseTo(congestion,2)
  expect(series.data.items).toHaveLength(7)
  for(const item of series.data.items) {
    const day=rows.filter(r=>r[index.observed_at].slice(0,10)===item.bucket.slice(0,10))
    expect(item.metrics.sampleCount).toBe(4)
    expect(item.metrics.congestionIndex).toBeCloseTo(day.reduce((n,r)=>n+Number(r[index.congestion_index]),0)/4,2)
  }
  writeFileSync(path.join(output,variant+'-statistics.json'),JSON.stringify({summary,series,independent:{rows:rows.length,speed,congestion}},null,2))
  await expect(page.getByTestId('kpi-speed')).toContainText(summary.data.metrics.avgSpeedKmh.toFixed(2))
  await expect(page.getByTestId('kpi-congestion')).toContainText(summary.data.metrics.congestionIndex.toFixed(2))
  step(variant+'-statistics-csv-api-ui',{rows:rows.length,speed,congestion})
  return summary
}
async function forecast(variant) {
  await page.getByRole('button',{name:'智能预测',exact:true}).click()
  const response=page.waitForResponse(r=>r.url().endsWith('/operations/forecasts')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'生成七日预测',exact:true}).click()
  const accepted=await(await response).json()
  expect(['WAITING','RUNNING','SUCCEEDED']).toContain(accepted.status)
  const duplicate=await post('/api/v1/operations/forecasts',{cityId:`demo-${variant}`,datasetId:`demo-${variant}-v1`})
  expect(duplicate.status).toBe(200);expect(duplicate.data.id).toBe(accepted.id)
  step(variant+'-actual-training-started',{taskId:accepted.id,duplicateId:duplicate.data.id})
  await expect.poll(async()=>{
    const tasks=await get('/api/v1/operations/forecasts?'+new URLSearchParams({cityId:`demo-${variant}`,datasetId:`demo-${variant}-v1`}))
    if(tasks[0]?.status==='FAILED') throw Error('Actual training failed: '+tasks[0].error_code)
    return tasks[0]?.status
  },{timeout:900000,intervals:[2000]}).toBe('SUCCEEDED')
  await expect(page.getByTestId('forecast-task-status')).toContainText('训练与发布成功')
  await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7)
  const prediction=await get('/api/v1/predictions?'+new URLSearchParams({cityId:`demo-${variant}`,datasetId:`demo-${variant}-v1`}))
  expect(prediction.data.release).not.toBeNull();expect(prediction.data.evaluations).toHaveLength(8)
  const points=await page.getByTestId('prediction-points').locator('tbody tr').allTextContents()
  prediction.data.predictions.forEach((p,i)=>{expect(points[i]).toContain(p.date);expect(points[i]).toContain(p.value.toFixed(6))})
  const chart=await page.evaluate(async()=>{
    const url=performance.getEntriesByType('resource').map(e=>e.name).find(n=>/echarts_core\.js(?:\?|$)/.test(n))
    if(!url) throw Error('Actual ECharts module URL missing')
    const {getInstanceByDom}=await import(url)
    const instance=getInstanceByDom(document.querySelector('[data-testid="prediction-panel"] .forecast-chart .traffic-chart'))
    const option=instance.getOption()
    return {x:option.xAxis[0].data,series:option.series.map(s=>({name:s.name,data:s.data,lineStyle:s.lineStyle}))}
  })
  const chartProps=await page.locator('.forecast-chart').evaluate(el=>{
    const inner=el.firstElementChild
    return inner?.__vueParentComponent?.props?.option??null
  })
  expect(chartProps.series[1].data.slice(-7)).toEqual(prediction.data.predictions.map(p=>p.value))
  expect(chart.series[1].data.slice(-7)).toEqual(prediction.data.predictions.map(p=>p.value))
  writeFileSync(path.join(output,variant+'-prediction.json'),JSON.stringify({prediction,points,chartProps,chart},null,2))
  await page.screenshot({path:path.join(output,variant+'-prediction.png'),fullPage:true})
  evidence.cities[variant]={taskId:accepted.id,prediction};save()
  step(variant+'-prediction-api-table-chart')
  return prediction
}
try {
  for(const channel of browserChannels()) {try { browser=await chromium.launch({headless:true,...(channel==='chromium'?{}:{channel})});break }catch{}}
  if(!browser) throw Error('Chromium unavailable')
  page=await browser.newPage({viewport:{width:1440,height:1080}})
  page.on('response',async r=>{ if(r.url().includes('/confirm')&&r.status()>=400) console.log('CONFIRM_REJECTED',JSON.stringify({body:await r.json(),review:r.request().postDataJSON()?.review})) })
  page.on('pageerror',e=>evidence.pageErrors.push(e.message))
  await page.goto(base)
  if(mode==='boundaries') {
    await login('ADMIN')
    const original=readFileSync(path.join(root,'frontend/public/demo/alpha-synthetic.csv'),'utf8')
    for(const [name,override,code] of [
      ['unit',{speed_unit:'m/s'},'FILE_METADATA_CONFLICT'],
      ['collection',{collected_policy:'same_as_observed'},'CONFIRM_COLLECTION_TIME'],
    ]) {
      const rejected=await apiImport(original,`${name}-boundary.csv`,false,override,422)
      expect(rejected.data.code).toBe(code)
      step(name+'-declaration-boundary',{status:rejected.status,code})
    }
    const regional=original.trim().split(/\r?\n/).slice(0,5).map((line,i)=>line+(i===0?',region_id':',east-region')).join('\r\n')
    const rejected=await apiImport(regional,'region-boundary.csv',false,{},422)
    expect(rejected.data.code).toBe('CITY_LEVEL_REQUIRED')
    step('regional-records-refused',{status:rejected.status,code:rejected.data.code})
    const report=await upload('template.csv');expect(report).toContain('READY')
    await expect(page.getByLabel('采集时间策略',{exact:true}).locator('option[value="same_as_observed"]')).toBeDisabled()
    await page.screenshot({path:path.join(output,'explicit-metadata-confirmation.png'),fullPage:true})
    step('existing-collection-field-cannot-be-overridden-in-form')
    evidence.taskResponses=await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1')
  } else if(mode==='failures') {
    await login('ADMIN')
    const original=readFileSync(path.join(root,'frontend/public/demo/alpha-synthetic.csv'),'utf8')
    const before=await get('/api/v1/predictions?cityId=demo-alpha&datasetId=demo-alpha-v1')
    const metadata=await apiImport(original,'metadata-conflict.csv',false,{speed_unit:'m/s'},422)
    expect(metadata.data.code).toBe('FILE_METADATA_CONFLICT')
    step('declared-unit-cannot-be-overridden',{status:metadata.status,code:metadata.data.code})
    const collection=await apiImport(original,'collection-override.csv',false,{collected_policy:'same_as_observed'},422)
    expect(collection.data.code).toBe('CONFIRM_COLLECTION_TIME')
    step('supplied-collection-time-cannot-be-overridden',{status:collection.status,code:collection.data.code})
    const regional=original.trim().split(/\r?\n/).slice(0,5).map((line,i)=>line+(i===0?',region_id':',east-region')).join('\r\n')
    const regionalRejected=await apiImport(regional,'regional-records.csv',false,{},422)
    expect(regionalRejected.data.code).toBe('CITY_LEVEL_REQUIRED')
    step('regional-observations-cannot-be-city',{status:regionalRejected.status,code:regionalRejected.data.code})
    const short=original.trim().split(/\r?\n/).slice(0,5).join('\r\n').replaceAll('demo-alpha','demo-short').replaceAll('ALPHA','SHORT')
    const imported=await apiImport(short,'short-synthetic.csv');expect(imported.data.batch.written_count+imported.data.batch.existing_count).toBe(4)
    const noModel=await get('/api/v1/predictions?cityId=demo-short&datasetId=demo-short-v1');expect(noModel.data.release).toBeNull()
    const insufficient=await post('/api/v1/operations/forecasts',{cityId:'demo-short',datasetId:'demo-short-v1'})
    expect(insufficient.status).toBe(422);expect(insufficient.data.code).toBe('INSUFFICIENT_HISTORY_OR_COVERAGE')
    step('short-history-stats-accepted-forecast-refused',{status:insufficient.status,code:insufficient.data.code})
    const lines=original.trim().split(/\r?\n/),cells=lines[1].split(',');cells[cells.length-1]=(Number(cells.at(-1))+.01).toFixed(2);lines[1]=cells.join(',')
    const conflict=await apiImport(lines.join('\r\n'),'conflict-synthetic.csv')
    expect(conflict.status).toBe(422);expect(conflict.data.code).toBe('DATA_CONFLICT')
    const availability=await get('/api/v1/traffic/availability?cityId=demo-alpha')
    expect(availability.data.datasets.find(d=>d.datasetId==='demo-alpha-v1').levels.CITY.sampleCount).toBe(4368)
    step('conflict-rolls-back-all-observations',{code:conflict.data.code})
    const duplicate=await apiImport(original,'duplicate-for-worker-failure.csv');expect(duplicate.data.status).toBe('SUCCEEDED')
    const started=await post('/api/v1/operations/forecasts',{cityId:'demo-alpha',datasetId:'demo-alpha-v1'});expect(started.status).toBe(200)
    const id=started.data.id
    await expect.poll(async()=>{
      const tasks=await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1')
      return tasks[0]?.status
    }).toBe('RUNNING')
    // Kill only the allowlisted bridge worker created for THIS task, after
    // verifying its full command line and Java parent. Never a port owner.
    const processes=JSON.parse(execFileSync('powershell.exe',['-NoProfile','-Command',"Get-CimInstance Win32_Process | Where-Object { $_.Name -in @('python.exe','java.exe') } | Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress"],{encoding:'utf8',windowsHide:true}))
    const worker=processes.find(p=>p.Name==='python.exe'&&p.CommandLine?.includes('s8_adapter_bridge.py')&&p.CommandLine.includes('forecast-'+id)&&processes.some(parent=>parent.ProcessId===p.ParentProcessId&&parent.Name==='java.exe'&&parent.CommandLine.includes('urban-commute-backend')))
    expect(worker).toBeTruthy()
    execFileSync('powershell.exe',['-NoProfile','-Command',`Stop-Process -Id ${Number(worker.ProcessId)}`],{windowsHide:true})
    let failed
    await expect.poll(async()=>{
      failed=(await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1'))[0]
      return failed.status
    }).toBe('FAILED')
    expect(failed.error_code).toBe('WORKER_UNAVAILABLE')
    const after=await get('/api/v1/predictions?cityId=demo-alpha&datasetId=demo-alpha-v1')
    expect(after.data.release.jobId).toBe(before.data.release.jobId)
    step('actual-worker-terminated-failed-pointer-preserved',{taskId:id,error:failed.error_code,priorPublication:before.data.release.jobId})
    const retry=await post(`/api/v1/operations/forecasts/${id}/retry`,{});expect(retry.status).toBe(200)
    await expect.poll(async()=>(await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1'))[0].status,{timeout:900000,intervals:[2000]}).toBe('SUCCEEDED')
    const audited=(await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1'))[0]
    expect(audited.events.some(e=>e.action==='FORECAST_FINISHED'&&e.outcome==='WORKER_UNAVAILABLE')).toBe(true)
    expect(audited.events.some(e=>e.action==='FORECAST_RETRY')).toBe(true)
    expect(audited.events.some(e=>e.action==='FORECAST_FINISHED'&&e.outcome==='SUCCEEDED')).toBe(true)
    step('failed-attempt-audit-survives-successful-retry',{taskId:id,events:audited.events})
    step('actual-worker-failure-retry-succeeded',{taskId:id})
    // Start another real task and leave it running for the supervised restart test.
    await apiImport(original,'duplicate-for-restart.csv')
    const pending=await post('/api/v1/operations/forecasts',{cityId:'demo-alpha',datasetId:'demo-alpha-v1'});expect(pending.status).toBe(200)
    evidence.interruptedTask=pending.data.id
    step('real-task-pending-for-restart',{taskId:pending.data.id,status:pending.data.status})
  } else if(mode==='restart') {
    await page.getByLabel('城市选择',{exact:true}).selectOption('demo-alpha')
    await page.getByRole('button',{name:'交通分析',exact:true}).click();await verifyStats('alpha')
    await page.getByRole('button',{name:'智能预测',exact:true}).click()
    await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7)
    const prediction=await get('/api/v1/predictions?cityId=demo-alpha&datasetId=demo-alpha-v1')
    evidence.cities.alpha={prediction};step('restart-persistent-city-and-seven-points')
    await login('ADMIN')
    const tasks=await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1')
    const last=tasks[0]
    await page.getByRole('button',{name:'智能预测',exact:true}).click()
    await page.getByLabel('城市选择',{exact:true}).selectOption('demo-alpha')
    if(last.status==='FAILED' && last.error_code==='SERVER_RESTARTED') {
      expect(last.events.some(e=>e.action==='FORECAST_RECOVERED'&&e.outcome==='SERVER_RESTARTED')).toBe(true)
      step('restart-interrupted-task-classified',{taskId:last.id,status:last.status,error:last.error_code})
      await expect(page.getByTestId('forecast-task-status')).toContainText('服务在任务结束前停止')
      await page.screenshot({path:path.join(output,'restart-failed-task.png'),fullPage:true})
      await page.getByRole('button',{name:'重试预测任务',exact:true}).click()
      await expect(page.getByTestId('forecast-task-status')).toContainText('训练与发布成功',{timeout:900000})
      await page.locator('.forecast-task details summary').click()
      await expect(page.getByTestId('forecast-events')).toContainText('SERVER_RESTARTED')
      await expect(page.getByTestId('forecast-events')).toContainText('SUCCEEDED')
      step('restart-failure-audit-visible-after-retry')
    } else step('restart-no-pending-task',{status:last.status})
    await page.locator('.model-details summary').click()
    await expect(page.getByTestId('model-selection-reason')).toContainText('random_forest')
    await expect(page.locator('.model-details table tbody tr')).toHaveCount(8)
    await page.screenshot({path:path.join(output,'model-comparison-trace.png'),fullPage:true})
    step('restart-actual-comparison-visible')
    const report=await upload('problem-synthetic.csv');expect(report).toContain('REJECTED')
    await page.setViewportSize({width:390,height:844})
    const width=await page.evaluate(()=>({page:document.documentElement.scrollWidth,viewport:innerWidth}))
    expect(width.page).toBeLessThanOrEqual(width.viewport)
    await page.screenshot({path:path.join(output,'quality-mobile.png'),fullPage:true})
    step('city-quality-form-mobile',{width})
  } else {
    const anon=await post('/api/v1/operations/forecasts',{cityId:'demo-alpha',datasetId:'demo-alpha-v1'})
    expect(anon.status).toBe(401);step('anonymous-forecast-denied',{status:anon.status})
    await login('ADMIN')
    const a=await importFile('alpha-synthetic.csv');expect(a.batch.written_count+a.batch.existing_count).toBe(4368)
    await page.getByRole('button',{name:'查看分析',exact:true}).click()
    await expect(page.getByLabel('城市选择',{exact:true})).toHaveValue('demo-alpha')
    await verifyStats('alpha');await page.screenshot({path:path.join(output,'alpha-analysis.png'),fullPage:true})
    await forecast('alpha')
    const b=await importFile('beta-synthetic.csv');expect(b.batch.written_count+b.batch.existing_count).toBe(4368)
    await page.getByRole('button',{name:'查看分析',exact:true}).click();await verifyStats('beta')
    await forecast('beta')
    await page.getByLabel('城市选择',{exact:true}).selectOption('demo-alpha')
    await expect(page.getByTestId('prediction-model')).toBeVisible()
    await expect(page.getByTestId('prediction-points')).toContainText(evidence.cities.alpha.prediction.data.predictions[0].value.toFixed(6))
    expect(evidence.cities.alpha.prediction.data.predictions).not.toEqual(evidence.cities.beta.prediction.data.predictions)
    step('city-switch-isolation')
    const duplicate=await importFile('alpha-synthetic.csv')
    expect(duplicate.batch.written_count).toBe(0);expect(duplicate.batch.existing_count).toBe(4368);step('duplicate-upload-no-extra-observations',duplicate.batch)
    const bad=await upload('problem-synthetic.csv')
    expect(bad).toContain('REJECTED');expect(bad).toContain('错误 3');expect(bad).toContain('重复 1');expect(bad).toContain('缺失 1')
    await expect(page.getByRole('button',{name:'确认导入数据库',exact:true})).toBeDisabled()
    await page.screenshot({path:path.join(output,'problem-quality.png'),fullPage:true});step('problem-report-and-rejection')
    const template=await importFile('template.csv');expect(template.batch.existing_count).toBe(4)
    await page.getByRole('button',{name:'查看分析',exact:true}).click()
    await login('READER')
    await expect(page.getByLabel('数据文件',{exact:true})).toHaveCount(0)
    const reader=await post('/api/v1/operations/forecasts',{cityId:'demo-alpha',datasetId:'demo-alpha-v1'})
    expect(reader.status).toBe(403);step('reader-forecast-denied',{status:reader.status})
    const uploadDenied=await post('/api/v1/operations/uploads',{})
    expect(uploadDenied.status).toBe(403);step('reader-upload-denied',{status:uploadDenied.status})
  }
  expect(evidence.pageErrors).toEqual([])
  evidence.passed=true
} catch(e) { evidence.passed=false;evidence.failure=e.stack;if(page) await page.screenshot({path:path.join(output,'failure.png'),fullPage:true}).catch(()=>{});throw e }
finally { save();if(browser) await browser.close() }
