import { createRequire } from 'node:module'
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
const require=createRequire(new URL('../frontend/package.json',import.meta.url))
const {chromium,expect}=require('@playwright/test')
const base=process.env.SERVICE_BASE??'http://127.0.0.1:5173',out=path.resolve(process.argv[2])
mkdirSync(out,{recursive:false})
const proof={passed:false,capturedAt:new Date().toISOString(),base,externalRequestsBlocked:[],errors:[],checks:[]}
const browser=await chromium.launch({channel:'chrome',headless:true}),context=await browser.newContext({viewport:{width:1366,height:900}})
await context.route('**/*',route=>{const u=new URL(route.request().url());if(['127.0.0.1','localhost','::1'].includes(u.hostname))return route.continue();proof.externalRequestsBlocked.push(u.origin+u.pathname);return route.abort()})
const page=await context.newPage();page.on('pageerror',e=>proof.errors.push(e.message))
try {
  await page.goto(base+'/?reproduction=CHICAGO_DAILY_V2#traffic')
  await expect(page.getByTestId('teacher-workbench')).toBeVisible({timeout:30000})
  await expect(page.locator('.teacher-metrics strong').first()).not.toHaveText('—',{timeout:30000})
  await expect(page.getByRole('heading',{name:'当地24小时规律',exact:true})).toBeVisible()
  const hive=await(await page.request.get(base+'/api/v1/reproduction/warehouse?datasetId=CHICAGO_DAILY_V2')).json()
  expect(hive.release.id).toBe('teacher-stage2-reference-chicago-20261116');expect(hive.items.daily.length).toBe(88)
  proof.checks.push('Actual built candidate renders local Chicago data, map/hourly analyses and new Hive publication with all external requests blocked')
  await page.getByRole('navigation').getByRole('button',{name:'智能预测',exact:true}).click()
  await expect(page.getByTestId('teacher-forecast')).toBeVisible()
  await expect(page.locator('.teacher-forecast .teacher-table').first().locator('tbody tr')).toHaveCount(7,{timeout:30000})
  await expect(page.locator('.teacher-forecast .teacher-table').last().locator('tbody tr')).toHaveCount(8)
  await page.screenshot({path:path.join(out,'offline-forecast.png'),fullPage:true})
  proof.checks.push('Seven published prediction points and all eight model metric rows remain available without external network')
  expect(proof.errors).toEqual([]);proof.passed=true;proof.exitCode=0
} finally {proof.browser=browser.version();writeFileSync(path.join(out,'summary.json'),JSON.stringify(proof,null,2));await browser.close()}
