// Actual browser, MySQL, Spring sessions and model workers. Secrets stay in memory.
import { chromium, expect as baseExpect } from '@playwright/test'
import { randomBytes } from 'node:crypto'
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import path from 'node:path'
import { browserChannels } from '../config/runtime.ts'
const base=process.env.REGISTRATION_BASE, out=process.env.REGISTRATION_OUT
const expect=baseExpect.configure({timeout:60000}), steps=[]
const record=name=>{steps.push(name);writeFileSync(path.join(out,'browser-results.json'),JSON.stringify({steps,noMocking:true},null,2));console.log('PASS '+name)}
let browser
for(const channel of browserChannels()) {try {browser=await chromium.launch({headless:true,channel});break}catch{}}
if(!browser)throw Error('No browser available')
const page=await browser.newPage({viewport:{width:1440,height:1080}})
const username='registration-browser-'+randomBytes(5).toString('hex'), password=randomBytes(24).toString('base64url')
async function post(route,body) {
  return page.evaluate(async({route,body})=>{
    const csrf=await(await fetch('/api/v1/auth/csrf')).json()
    const r=await fetch('/api/v1/'+route,{method:'POST',headers:{'Content-Type':'application/json',[csrf.headerName]:csrf.token},body:JSON.stringify(body)})
    return {status:r.status,body:await r.json()}
  },{route,body})
}
async function login() {
  await page.getByLabel('账号',{exact:true}).fill(username)
  await page.getByLabel('密码',{exact:true}).fill(password)
  await page.getByRole('button',{name:'登录账号',exact:true}).click()
  await expect(page.getByTestId('identity')).toContainText(username)
}
try {
  await expect.poll(async()=>{try{return (await page.request.get(base+'/health')).status()}catch{return 0}}).toBe(200)
  await page.goto(base+'/#management')
  await page.getByRole('button',{name:'注册',exact:true}).click()
  await page.setViewportSize({width:390,height:844})
  await expect(page.getByLabel('确认密码',{exact:true})).toBeVisible()
  if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('narrow registration overflow')
  await page.screenshot({path:path.join(out,'registration-narrow.png'),fullPage:true})
  await page.setViewportSize({width:1440,height:1080})
  await page.getByLabel('账号',{exact:true}).fill(username)
  await page.getByLabel('密码',{exact:true}).fill(password)
  await page.getByLabel('确认密码',{exact:true}).fill(password)
  await page.getByRole('button',{name:'注册账号',exact:true}).click()
  await expect(page.getByTestId('operations-message')).toContainText('注册成功')
  await expect(page.getByLabel('账号',{exact:true})).toHaveValue(username)
  if(await page.getByLabel('密码',{exact:true}).inputValue())throw Error('password not cleared')
  record('browser registration and username carried to login')
  await page.screenshot({path:path.join(out,'registered.png'),fullPage:true})
  await login();record('chosen password actual login')
  await page.getByRole('button',{name:'智能预测',exact:true}).click()
  await expect(page.getByRole('button',{name:'生成七日预测',exact:true})).toBeVisible()
  record('already mounted prediction recognizes login without page reload')
  await page.getByRole('button',{name:'数据管理',exact:true}).click()
  await page.reload();await expect(page.getByTestId('identity')).toContainText(username);record('refresh retains valid session')
  // Independent original synthetic variant in isolated DB; preserve shipped sample cities.
  const city='registration-city', dataset='registration-city-v1'
  const csv=readFileSync(path.resolve('frontend/public/demo/alpha-synthetic.csv'),'utf8').replaceAll('demo-alpha',city).replaceAll('ALPHA','REGISTRATION')
  await page.getByLabel('数据文件',{exact:true}).setInputFiles({name:'registration-synthetic.csv',mimeType:'text/csv',buffer:Buffer.from(csv)})
  await page.getByRole('button',{name:'上传并分析',exact:true}).click()
  await page.getByLabel('统计层级确认',{exact:true}).selectOption('CITY')
  await page.getByRole('checkbox').check()
  await page.getByRole('button',{name:'确认映射并检查质量',exact:true}).click()
  await expect(page.getByTestId('quality-report')).toContainText('READY')
  await page.getByRole('button',{name:'确认导入数据库',exact:true}).click()
  await expect(page.getByTestId('city-import-message')).toContainText('入库成功')
  record('new account actual upload confirmation and database import')
  await page.getByRole('button',{name:'查看分析',exact:true}).click()
  await expect(page.getByLabel('城市选择',{exact:true})).toHaveValue(city)
  await page.getByRole('button',{name:'智能预测',exact:true}).click()
  await expect(page.getByRole('button',{name:'生成七日预测',exact:true})).toBeVisible()
  record('analysis to prediction recognizes new ADMIN without browser reload')
  const acceptedResponse=page.waitForResponse(r=>r.url().endsWith('/operations/forecasts') && r.request().method()==='POST')
  await page.getByRole('button',{name:'生成七日预测',exact:true}).click()
  const accepted=await acceptedResponse
  if(accepted.status()!==200)throw Error('forecast rejected: '+(await accepted.json()).code)
  await expect(page.getByTestId('forecast-task-status')).toContainText('训练与发布成功',{timeout:900000})
  await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7)
  const prediction=await(await page.request.get(base+`/api/v1/predictions?cityId=${city}&datasetId=${dataset}`)).json()
  if(!prediction.data.release || prediction.data.predictions.length!==7)throw Error('actual forecast missing')
  writeFileSync(path.join(out,'actual-prediction.json'),JSON.stringify(prediction,null,2))
  await page.screenshot({path:path.join(out,'new-account-prediction.png'),fullPage:true})
  record('actual model training publication and seven result points')
  await page.getByRole('button',{name:'数据管理',exact:true}).click()
  await page.getByRole('button',{name:'退出',exact:true}).click()
  await expect(page.getByTestId('operations-message')).toContainText('已退出')
  if((await post('operations/forecasts',{cityId:city,datasetId:dataset})).status!==401)throw Error('logout authorization failed')
  await page.getByRole('button',{name:'智能预测',exact:true}).click()
  await expect(page.getByRole('button',{name:'生成七日预测',exact:true})).toHaveCount(0)
  record('logout denies protected action and clears prediction permissions')
  await page.getByRole('button',{name:'数据管理',exact:true}).click();await login()
  record('chosen password relogin')
  writeFileSync(path.join(out,'restart.request'),'restart')
  await expect.poll(()=>existsSync(path.join(out,'restart.ready')),{timeout:120000,intervals:[500]}).toBe(true)
  await page.reload()
  await expect(page.getByLabel('账号',{exact:true})).toBeVisible();await login()
  const after=await(await page.request.get(base+`/api/v1/predictions?cityId=${city}&datasetId=${dataset}`)).json()
  if(after.data.release.jobId!==prediction.data.release.jobId)throw Error('restart changed publication')
  record('backend restart retains registered account chosen password and prediction')
  // Existing bootstrap password still works after restart.
  await post('auth/logout',{})
  await page.reload()
  await page.getByLabel('账号',{exact:true}).fill(process.env.COMMUTE_BOOTSTRAP_ADMIN_USER)
  await page.getByLabel('密码',{exact:true}).fill(process.env.COMMUTE_BOOTSTRAP_ADMIN_PASSWORD)
  await page.getByRole('button',{name:'登录账号',exact:true}).click()
  await expect(page.getByTestId('identity')).toContainText('管理员');record('bootstrap administrator remains usable after restart')
  if(await page.evaluate(()=>Object.keys(localStorage).some(k=>/password|credential|token|username|identity/i.test(k))))throw Error('unexpected credential storage')
} finally {await browser.close()}
