// Full browser workflow on the NEW isolated schema supplied by run_product_acceptance.py.
// No traces, HAR, auth bodies, cookies, passwords or tokens are written to evidence.
import { chromium, expect as baseExpect } from '@playwright/test'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
const root=process.cwd(), out=path.resolve(process.argv[2]), base=process.env.PRODUCT_BASE
if(!base || !process.env.TEST_DB_SCHEMA?.startsWith('s3test_')) throw Error('Isolated runner required')
mkdirSync(out,{recursive:true})
const expect=baseExpect.configure({timeout:30000}), browser=await chromium.launch({channel:'chrome',headless:true})
const context=await browser.newContext({viewport:{width:1366,height:768}}), page=await context.newPage()
const result={passed:false,noSuccessMocks:true,steps:[],screenshots:[],pageErrors:[],dataImpact:'new isolated schema only',startedAt:new Date().toISOString()}
page.on('pageerror',e=>result.pageErrors.push(e.message))
const save=()=>writeFileSync(path.join(out,'browser-results.json'),JSON.stringify(result,null,2))
const step=(name,details={})=>{result.steps.push({name,...details});save();console.log('PASS '+name)}
const nav=async name=>{await page.getByRole('navigation',{name:'主要功能'}).getByRole('button',{name,exact:true}).click()}
async function get(route){const r=await page.request.get(base+route);expect(r.ok()).toBe(true);return r.json()}
async function post(route,body){return page.evaluate(async({route,body})=>{const token=await(await fetch('/api/v1/auth/csrf')).json();const r=await fetch(route,{method:'POST',headers:{'Content-Type':'application/json',[token.headerName]:token.token},body:JSON.stringify(body)});return {status:r.status,data:await r.json()}},{route,body})}
const content=name=>readFileSync(path.join(root,'frontend/public/demo',name),'utf8')
async function uploadApi(name,raw,mime='text/csv') {
  return page.evaluate(async({name,raw,mime})=>{const token=await(await fetch('/api/v1/auth/csrf')).json(),form=new FormData();form.append('file',new File([raw],name,{type:mime}));const r=await fetch('/api/v1/operations/uploads',{method:'POST',headers:{[token.headerName]:token.token},body:form});return {status:r.status,data:await r.json()}},{name,raw,mime})
}
async function importApi(raw,name='api.csv',expected=200) {
  const u=await uploadApi(name,raw);expect(u.status).toBe(200)
  const {id,proposal}=u.data,c=proposal.city
  const review={mode:'city-upload-v1',...c.metadata,mapping:Object.fromEntries(Object.entries(c.suggestions).map(([k,v])=>[k,v[0]??''])),collected_policy:'field',level:'CITY',rights_confirmed:true}
  const confirmed=await post(`/api/v1/operations/imports/${id}/confirm`,{review,acknowledgement:proposal.proposalSha256});expect(confirmed.status).toBe(200)
  const response=await post(`/api/v1/operations/imports/${id}/execute`,{});expect(response.status).toBe(expected);return response
}
async function screenshot(name,viewport={width:1366,height:768},fullPage=false){await page.setViewportSize(viewport);await page.waitForTimeout(250);await page.mouse.move(viewport.width-5,5);if(fullPage)await page.evaluate(()=>window.scrollTo(0,0));expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(viewport.width);await page.screenshot({path:path.join(out,name+'.png'),fullPage});result.screenshots.push({name,viewport,fullPage});save()}
async function captureMatrix(prefix,focusSelector) {
  for(const v of [{width:1920,height:1080},{width:1366,height:768},{width:390,height:844}]) {
    await page.setViewportSize(v)
    if(prefix.endsWith('-final')) await page.evaluate(()=>window.scrollTo(0,0))
    else if(focusSelector) await page.locator(focusSelector).scrollIntoViewIfNeeded()
    await screenshot(`${prefix}-${v.width}x${v.height}`,v,v.width===390 || prefix.includes('fields'))
  }
  await page.setViewportSize({width:1366,height:768})
}
async function secretInput(label,value){await page.getByLabel(label,{exact:true}).evaluate((el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))},value)}
async function login(role='ADMIN') {
  await nav('数据管理');await expect(page.getByLabel('账号',{exact:true})).toBeVisible()
  await page.getByLabel('账号',{exact:true}).fill(process.env['PRODUCT_'+role+'_USER'])
  await secretInput('密码',process.env['PRODUCT_'+role+'_PASSWORD']);await page.getByRole('button',{name:'登录账号',exact:true}).click()
  await expect(page.getByTestId('identity')).toContainText(role==='ADMIN'?'管理员':'只读用户')
}
async function chooseFile(name,raw=content('alpha-synthetic.csv')) {
  await nav('数据管理');await page.getByRole('button',{name:'本次导入',exact:true}).click()
  if(await page.getByRole('button',{name:'选择新文件',exact:true}).count()) await page.getByRole('button',{name:'选择新文件',exact:true}).click()
  await page.getByLabel('数据文件',{exact:true}).setInputFiles({name,mimeType:'text/csv',buffer:Buffer.from(raw)})
  await expect(page.getByTestId('import-result')).toHaveCount(0);await expect(page.getByTestId('quality-report')).toHaveCount(0)
}
async function confirmUi() {
  await page.getByRole('button',{name:'上传并分析',exact:true}).click()
  await expect(page.getByRole('button',{name:'确认映射并检查质量',exact:true})).toBeVisible()
  await page.getByLabel('统计层级确认',{exact:true}).selectOption('CITY');await page.getByRole('checkbox').check()
  await page.getByRole('button',{name:'确认映射并检查质量',exact:true}).click();await expect(page.getByTestId('quality-report')).toBeVisible()
}
async function executeUi(){const response=page.waitForResponse(r=>r.url().includes('/execute')&&r.request().method()==='POST');await page.getByRole('button',{name:'确认导入数据库',exact:true}).click();const r=await response;expect(r.status()).toBe(200);const data=await r.json();await expect(page.getByTestId('import-result')).toContainText('入库成功');return data}
async function verifyStats(variant='alpha') {
  const filter=new URLSearchParams({cityId:`demo-${variant}`,datasetId:`demo-${variant}-v1`,from:'2026-10-12T00:00:00Z',to:'2026-10-19T00:00:00Z'})
  const api=await get('/api/v1/traffic/summary?'+filter)
  const lines=content(`${variant}-synthetic.csv`).trim().split(/\r?\n/),headers=lines.shift().split(','),idx=Object.fromEntries(headers.map((v,i)=>[v,i]));const rows=lines.map(l=>l.split(',')).filter(r=>r[idx.observed_at]>='2026-10-12'&&r[idx.observed_at]<'2026-10-19')
  const speed=rows.reduce((n,r)=>n+Number(r[idx.avg_speed_kmh]),0)/rows.length,congestion=rows.reduce((n,r)=>n+Number(r[idx.congestion_index]),0)/rows.length
  expect(api.data.metrics.sampleCount).toBe(rows.length);expect(api.data.metrics.avgSpeedKmh).toBeCloseTo(speed,5);expect(api.data.metrics.congestionIndex).toBeCloseTo(congestion,5)
  writeFileSync(path.join(out,variant+'-reconciliation.json'),JSON.stringify({api,csv:{count:rows.length,speed,congestion}},null,2));return api
}
try {
  await page.goto(base+'/#management');await login()
  await page.locator('.sample-downloads summary').count().then(async count=>{if(count)await page.locator('.sample-downloads summary').click()})
  const downloadEvent=page.waitForEvent('download');await page.getByRole('link',{name:'ALPHA 城演示数据',exact:true}).click();const download=await downloadEvent;expect(download.suggestedFilename()).toBe('alpha-synthetic.csv');expect(readFileSync(await download.path(),'utf8')).toBe(content('alpha-synthetic.csv'));step('browser downloads original ALPHA sample with correct filename and bytes',{filename:download.suggestedFilename()})
  await chooseFile('alpha-synthetic (1).csv')
  await captureMatrix('management-file','.action-feedback')
  await page.getByRole('button',{name:'上传并分析',exact:true}).click();await expect(page.getByLabel('统计层级确认')).toBeVisible()
  await captureMatrix('management-fields','.mapping-step')
  await page.getByLabel('统计层级确认').selectOption('CITY');await page.getByRole('checkbox').check();await page.getByRole('button',{name:'确认映射并检查质量',exact:true}).click()
  await expect(page.getByTestId('quality-report')).toContainText('READY');await captureMatrix('management-quality','[data-testid=quality-report]')
  const imported=await executeUi();expect(imported.batch.written_count).toBe(4368);step('UI upload normal browser filename, immutable confirmation, quality and actual 4368-row import',{batch:imported.batch})
  await captureMatrix('management-success','[data-testid=import-result]')
  await page.getByRole('button',{name:'查看分析',exact:true}).click();await expect(page.getByTestId('kpi-speed')).toBeVisible()
  expect(new URL(page.url()).searchParams.get('city')).toBe('demo-alpha')
  const api=await verifyStats();await expect(page.getByTestId('kpi-speed')).toContainText(api.data.metrics.avgSpeedKmh.toFixed(2));step('CSV/API/analysis agree after View analysis updates actual imported context')
  await captureMatrix('traffic-final','.traffic-workspace')
  await nav('交通分析');await expect(page.getByTestId('kpi-speed')).toContainText('46.92');await expect(page.getByRole('heading',{name:'城市历史趋势'})).toBeVisible()
  for(const viewport of [{width:1920,height:1080},{width:1366,height:768},{width:390,height:844}]) await screenshot(`overview-${viewport.width}x${viewport.height}`,viewport,viewport.width===390)
  await page.setViewportSize({width:1366,height:768})
  const beta=await importApi(content('beta-synthetic.csv'),'BETA 城市数据.csv');expect(beta.data.batch.written_count).toBeGreaterThan(0)
  await page.getByRole('button',{name:'刷新数据',exact:true}).click();await expect(page.getByLabel('城市选择')).toBeEnabled()
  await page.getByLabel('城市选择').selectOption('demo-beta');await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1')
  await page.getByLabel('起始日期',{exact:true}).fill('2026-10-11');await page.getByLabel('起始日期',{exact:true}).dispatchEvent('change')
  await expect(page.getByTestId('kpi-speed')).toBeVisible();await nav('交通分析');await expect(page.getByLabel('起始日期',{exact:true})).toHaveValue('2026-10-11')
  await nav('智能预测');await expect(page.locator('.prediction-window-note')).toContainText('不采用统计页');await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta')
  await expect(page.getByTestId('prediction-points')).toHaveCount(0);await expect(page.locator('.prediction-panel')).toContainText('暂无已发布模型');await screenshot('prediction-empty-beta')
  await nav('数据管理');await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');await expect(page.getByTestId('import-result')).toContainText('demo-alpha-v1')
  await page.getByTestId('import-result').getByRole('button',{name:'查看分析',exact:true}).click();await expect(page.getByLabel('城市选择')).toHaveValue('demo-alpha');await expect(page.getByLabel('起始日期',{exact:true})).toHaveValue('2026-10-12')
  await nav('交通分析');await page.getByLabel('城市选择').selectOption('demo-beta');await expect(page.getByTestId('kpi-speed')).toBeVisible();await page.goBack();await expect(page.getByLabel('城市选择')).toHaveValue('demo-alpha');await page.goForward();await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');await page.reload();await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');await expect(page.getByTestId('kpi-speed')).toBeVisible()
  await page.goto(base+'/?city=missing&dataset=wrong&from=bad&to=2026-02-30#overview');await expect(page.locator('.context-notice')).toContainText('已恢复');await expect(page.getByTestId('kpi-speed')).toBeVisible()
  step('cross-page dates/city/dataset, independent upload state, imported context, back/forward/reload and invalid URL recovery')
  // A held real response must not replace the newer selection.
  let release;const gate=new Promise(resolve=>{release=resolve})
  await page.route('**/traffic/summary?*',async route=>{if(route.request().url().includes('demo-alpha')){await gate}await route.continue()})
  await page.getByLabel('城市选择').selectOption('demo-alpha');await page.getByLabel('城市选择').selectOption('demo-beta');await expect(page.getByTestId('kpi-speed')).toBeVisible();release();await page.unrouteAll({behavior:'wait'});await page.waitForTimeout(300);await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');const betaCheck=await verifyStats('beta');await expect(page.getByTestId('kpi-speed')).toContainText(betaCheck.data.metrics.avgSpeedKmh.toFixed(2));step('late old-city response cannot replace new selection')
  await chooseFile('城市交通 数据 (1).csv');await confirmUi();const duplicate=await executeUi();expect(duplicate.batch.written_count).toBe(0);expect(duplicate.batch.existing_count).toBe(4368);await expect(page.getByTestId('import-result')).toContainText('正常去重');step('Chinese display filename accepted and 0 new / 4368 existing is explicit normal deduplication',{batch:duplicate.batch})
  await screenshot('management-dedup-1920x1080',{width:1920,height:1080})
  await page.getByRole('button',{name:'前往预测',exact:true}).click();await expect(page.getByLabel('城市选择')).toHaveValue('demo-alpha')
  const accepted=page.waitForResponse(r=>r.url().endsWith('/operations/forecasts')&&r.request().method()==='POST');await page.getByRole('button',{name:'生成七日预测',exact:true}).click();const task=(await(await accepted).json());step('explicit actual forecast started from this imported dataset',{taskId:task.id})
  await expect(page.getByTestId('forecast-task-status')).toBeVisible();await screenshot('prediction-training')
  await expect.poll(async()=>{const tasks=await get('/api/v1/operations/forecasts?cityId=demo-alpha&datasetId=demo-alpha-v1');if(tasks[0]?.status==='FAILED')throw Error('Actual forecast failed: '+tasks[0].error_code);return tasks[0]?.status},{timeout:900000,intervals:[2000]}).toBe('SUCCEEDED')
  await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7);const prediction=await get('/api/v1/predictions?cityId=demo-alpha&datasetId=demo-alpha-v1');expect(prediction.data.release.dataCutoff).toContain('2026-10-19');writeFileSync(path.join(out,'actual-prediction.json'),JSON.stringify(prediction,null,2));step('actual train/evaluate/publish succeeds and seven prediction rows are visible',{model:prediction.data.release.modelName,dataCutoff:prediction.data.release.dataCutoff})
  await expect(page.locator('.model-comparison tbody tr')).toHaveCount(prediction.data.evaluations.length)
  for(const [index,point] of prediction.data.predictions.entries())await expect(page.getByTestId('prediction-points').locator('tbody tr').nth(index)).toHaveText(point.date+point.value.toFixed(6))
  for(const evaluation of prediction.data.evaluations){const row=page.locator('.model-comparison tbody tr').filter({hasText:evaluation.split==='validation'?'验证集':'测试集'}).filter({hasText:evaluation.modelName});await expect(row).toContainText(evaluation.mae.toFixed(4));await expect(row).toContainText(evaluation.rmse.toFixed(4))}
  expect(await page.locator('.model-details').getAttribute('open')).toBeNull()
  await captureMatrix('prediction-final','.prediction-panel')
  await page.locator('.model-comparison').scrollIntoViewIfNeeded();await screenshot('prediction-model-comparison');await page.locator('.model-details summary').click();await screenshot('prediction-trace');await page.locator('.model-details summary').click()
  await page.getByRole('button',{name:'进入大屏',exact:true}).click();await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7)
  for(const viewport of [{width:1920,height:1080},{width:1366,height:768}]){await page.evaluate(()=>window.scrollTo(0,0));await screenshot(`screen-final-${viewport.width}x${viewport.height}`,viewport);expect(await page.getByTestId('prediction-points').evaluate(el=>el.getBoundingClientRect().bottom)).toBeLessThanOrEqual(viewport.height)}
  await page.getByRole('button',{name:'全屏 / 退出',exact:true}).click();await expect.poll(()=>page.evaluate(()=>!!document.fullscreenElement)).toBe(true)
  await page.getByRole('button',{name:'全屏 / 退出',exact:true}).click();await expect.poll(()=>page.evaluate(()=>!!document.fullscreenElement)).toBe(false)
  await page.evaluate(()=>{document.documentElement.requestFullscreen=()=>Promise.reject(new Error('Disabled for fallback check'))})
  await page.getByRole('button',{name:'全屏 / 退出',exact:true}).click();await expect(page.getByText('浏览器未允许全屏，仍可使用当前大屏视图。')).toBeVisible()
  await page.route('**/traffic/summary?*',r=>r.abort('connectionfailed'));await page.reload();await expect(page.locator('.traffic-error')).toBeVisible();await expect(page.getByTestId('kpi-speed')).toHaveCount(0);await screenshot('screen-request-failure');await page.unroute('**/traffic/summary?*');await page.getByRole('button',{name:'重试分析',exact:true}).click();await expect(page.getByTestId('kpi-speed')).toBeVisible()
  await page.getByRole('button',{name:'返回分析',exact:true}).click();await page.getByLabel('城市选择').selectOption('demo-beta');await nav('智能预测');await expect(page.getByTestId('prediction-points')).toHaveCount(0);await expect(page.locator('.prediction-panel')).not.toContainText(prediction.data.release.modelVersion);step('three-page viewport matrix, actual fullscreen enter/exit, API fallback, failure clears metrics and BETA has no ALPHA prediction')
  // Blocked quality never enables import.
  await chooseFile('problem.csv',content('problem-synthetic.csv'));await confirmUi();await expect(page.getByTestId('quality-report')).toContainText('REJECTED');await expect(page.getByRole('button',{name:'确认导入数据库',exact:true})).toBeDisabled();await screenshot('management-quality-rejected-1366x768');step('real problem sample is rejected at quality step')
  await chooseFile('normal-again.csv');await expect(page.getByRole('button',{name:'确认映射并检查质量',exact:true})).toHaveCount(0);step('new file removes previous proposal, immutable confirmation, quality and result')
  await page.route('**/operations/uploads',r=>r.abort('connectionfailed'));await page.getByRole('button',{name:'上传并分析',exact:true}).click();await expect(page.getByTestId('upload-message')).toContainText('无法连接服务');await expect(page.getByTestId('upload-message')).toBeInViewport();await captureMatrix('management-nearby-network-error','.action-feedback');await page.unroute('**/operations/uploads');step('network failure stays next to upload button and permits retry')
  for(const [name,raw,mime,status] of [['../escape.csv','a,b,c\n1,2,3','text/csv',400],['a..b.csv','a,b,c\n1,2,3','text/csv',400],['bad.exe','a,b,c\n1,2,3','text/csv',400],['城'.repeat(97)+'.csv','a,b,c\n1,2,3','text/csv',400],['large.csv','x'.repeat(2*1024*1024+1),'text/csv',413],['wrong.csv','a,b,c\n1,2,3','image/png',415],['broken.csv','a,b,c\n1,2','text/csv',422]]){const r=await uploadApi(name,raw,mime);expect(r.status).toBe(status);step('server rejects '+(name.length>110?'overlong filename':name),{status,code:r.data.code})}
  const rows=content('alpha-synthetic.csv').trim().split(/\r?\n/),header=rows[0].split(','),first=rows[1].split(',');first[header.indexOf('avg_speed_kmh')]='1';const conflict=await importApi(header.join(',')+'\n'+first.join(',')+'\n','conflict.csv',422);expect(conflict.data.code).toBe('DATA_CONFLICT')
  await nav('数据管理');await page.getByRole('button',{name:'历史任务',exact:true}).click();await expect(page.locator('.operations-tasks')).toContainText('历史失败原因：DATA_CONFLICT');await captureMatrix('management-history','.operations-tasks');await page.getByRole('button',{name:'本次导入',exact:true}).click();await expect(page.locator('.current-upload')).not.toContainText('DATA_CONFLICT');step('historical conflict remains isolated from current upload and data unaffected')
  await chooseFile(path.basename(process.env.ADVANCED_INPUT_PATH),readFileSync(process.env.ADVANCED_INPUT_PATH,'utf8'));await page.getByRole('button',{name:'上传并分析',exact:true}).click();await page.locator('.advanced-research summary').first().click();await page.getByLabel('完整映射审查 JSON').fill(readFileSync(process.env.ADVANCED_REVIEW_PATH,'utf8'));await page.getByRole('button',{name:'确认映射与使用权',exact:true}).click();await expect(page.getByRole('button',{name:'执行导入校验',exact:true})).toBeEnabled();await page.getByRole('button',{name:'执行导入校验',exact:true}).click();await expect(page.locator('.advanced-research')).toContainText('SUCCEEDED');step('advanced research JSON confirmation and real isolated import still work')
  // Registration and permissions. No screenshot is taken with password inputs populated.
  await page.getByRole('button',{name:'退出',exact:true}).click();await page.getByRole('button',{name:'注册',exact:true}).click();await page.getByLabel('账号',{exact:true}).fill('rollout-registered');await secretInput('密码',process.env.PRODUCT_REG_PASSWORD);await secretInput('确认密码',process.env.PRODUCT_REG_PASSWORD);await page.getByRole('button',{name:'注册账号',exact:true}).click();await expect(page.getByTestId('operations-message')).toContainText('注册成功');await secretInput('密码',process.env.PRODUCT_REG_PASSWORD);await page.getByRole('button',{name:'登录账号',exact:true}).click();await expect(page.getByTestId('identity')).toContainText('rollout-registered');await page.getByRole('button',{name:'退出',exact:true}).click();await expect(page.getByLabel('账号',{exact:true})).toBeVisible();expect((await page.request.get(base+'/api/v1/auth/me')).status()).toBe(401);step('actual browser registration/login/logout')
  const denied=await uploadApi('anonymous.csv','a,b,c\n1,2,3');expect(denied.status).toBe(401)
  await login('READER');await expect(page.getByLabel('数据文件')).toHaveCount(0);const reader=await uploadApi('reader.csv','a,b,c\n1,2,3');expect(reader.status).toBe(403);await nav('智能预测');await expect(page.getByRole('button',{name:'生成七日预测',exact:true})).toHaveCount(0);await expect(page.locator('.forecast-task')).toContainText('只读账号');step('anonymous and READER denied writes; forecast permissions update without page reload')
  await page.getByRole('button',{name:'进入大屏',exact:true}).click();await expect(page.locator('.traffic-chart svg').first()).toBeVisible();await page.getByRole('button',{name:'返回分析',exact:true}).click();await expect(page.getByTestId('kpi-speed')).toBeVisible()
  await nav('数据管理');await page.getByRole('button',{name:'退出',exact:true}).click();await login('ADMIN');await chooseFile('ready.csv');await screenshot('management-file-1920x1080',{width:1920,height:1080},true);await screenshot('management-file-390x844',{width:390,height:844},true)
  await confirmUi();await screenshot('management-fields-quality-390x844',{width:390,height:844},true)
  await nav('交通分析');await page.getByLabel('城市选择').selectOption('demo-alpha');await expect(page.getByTestId('kpi-speed')).toBeVisible();for(const viewport of [{width:1920,height:1080},{width:1366,height:768},{width:390,height:844}])await screenshot(`overview-${viewport.width}x${viewport.height}`,viewport,viewport.width===390)
  expect(result.pageErrors).toEqual([]);result.passed=true;step('existing traffic/prediction/screen routes and desktop/mobile layouts remain usable')
} finally {result.finishedAt=new Date().toISOString();save();await browser.close()}
