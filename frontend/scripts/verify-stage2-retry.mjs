import { chromium, expect as baseExpect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
const base=process.env.SERVICE_BASE??'http://127.0.0.1:5173',out=path.resolve(process.argv[2]??'outputs/stage2-retry')
const taskId=process.env.COMMUTE_BROWSER_RETRY_TASK_ID
if(!taskId||!process.env.COMMUTE_VERIFY_USER||!process.env.COMMUTE_VERIFY_PASSWORD)throw new Error('Provide in-memory browser credentials and the failed task id')
mkdirSync(out,{recursive:true})
const expect=baseExpect.configure({timeout:30000}),browser=await chromium.launch({channel:'chrome',headless:true}),page=await browser.newPage({viewport:{width:1366,height:900}})
const report={base,capturedAt:new Date().toISOString(),taskId,passed:false,errors:[],states:[]}
page.on('pageerror',error=>report.errors.push(error.message))
page.on('response',async response=>{if(response.ok()&&response.url().includes('/reproduction/forecast?')){try{const data=await response.json(),task=(data.tasks??[]).find(item=>item.id===taskId);if(task&&report.states.at(-1)!==task.status)report.states.push(task.status)}catch{ /* A closing page may cancel a response body. */ }}})
try{
  await page.goto(base+'/#management')
  await page.locator('.auth-form').getByLabel('账号',{exact:true}).fill(process.env.COMMUTE_VERIFY_USER)
  await page.locator('.auth-form').getByLabel('密码',{exact:true}).evaluate((element,value)=>{element.value=value;element.dispatchEvent(new Event('input',{bubbles:true}))},process.env.COMMUTE_VERIFY_PASSWORD)
  await page.getByRole('button',{name:'登录账号',exact:true}).click()
  await expect(page.getByTestId('identity')).toContainText(process.env.COMMUTE_VERIFY_USER)
  const beforeResponse=await page.request.get(base+'/api/v1/operations/reproduction/tasks/'+taskId)
  expect(beforeResponse.status()).toBe(200);const before=await beforeResponse.json();expect(before.status).toBe('FAILED');report.states.push(before.status)
  await page.getByLabel('分析数据',{exact:true}).selectOption(before.dataset_id)
  await page.getByRole('navigation').getByRole('button',{name:'智能预测',exact:true}).click()
  if(before.target_id)await page.getByLabel('预测范围',{exact:true}).selectOption(before.target_id)
  const task=page.locator(`[data-task-id="${taskId}"]`)
  await expect(task).toContainText('训练失败')
  await task.screenshot({path:path.join(out,'failed-before-retry.png')})
  await task.getByRole('button',{name:'重试训练',exact:true}).click()
  await expect(task).toContainText('训练完成',{timeout:600000})
  await expect(page.locator('.teacher-forecast .teacher-table').first().locator('tbody tr')).toHaveCount(7)
  await expect(page.locator('.teacher-forecast .teacher-table').last().locator('tbody tr')).toHaveCount(8)
  const afterResponse=await page.request.get(base+'/api/v1/operations/reproduction/tasks/'+taskId),after=await afterResponse.json()
  expect(after.status).toBe('SUCCEEDED');expect(after.attempts).toBe(before.attempts+1);if(report.states.at(-1)!==after.status)report.states.push(after.status)
  report.datasetId=after.dataset_id;report.modelVersion=after.result.modelVersion;report.attempts=after.attempts;report.predictions=after.result.predictions.length;report.metrics=after.result.metrics
  await page.screenshot({path:path.join(out,'retry-success.png'),fullPage:true})
  expect(report.errors).toEqual([]);report.passed=true
}finally{writeFileSync(path.join(out,'browser-retry.json'),JSON.stringify(report,null,2));await browser.close()}
