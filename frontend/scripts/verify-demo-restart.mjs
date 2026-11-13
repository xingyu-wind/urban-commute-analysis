// Public read-only browser check after restart, or an explicitly selected formal source instance.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
const base=process.env.PRODUCT_BASE, out=path.resolve(process.argv[2])
if(!base || (!process.env.TEST_DB_SCHEMA?.startsWith('s3test_') && process.env.PRODUCT_READ_ONLY_CURRENT_SOURCE!=='1'))throw Error('Isolated runner or explicit read-only formal instance required')
mkdirSync(out,{recursive:true})
const browser=await chromium.launch({channel:'chrome',headless:true}),page=await browser.newPage({viewport:{width:1920,height:1080}}),errors=[]
page.on('pageerror',e=>errors.push(e.message))
try {
  const query='?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19'
  await page.goto(base+'/'+query+'#traffic');await expect(page.getByTestId('kpi-speed')).toContainText('46.92',{timeout:30000})
  await page.screenshot({path:path.join(out,'traffic.png')})
  await page.getByRole('button',{name:'智能预测',exact:true}).click();await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7)
  await expect(page.locator('.forecast-task')).toContainText('请先')
  await page.screenshot({path:path.join(out,'prediction.png')})
  await page.setViewportSize({width:390,height:844});await page.evaluate(()=>window.scrollTo(0,0));await expect(page.locator('.model-comparison')).toBeAttached();expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(390)
  expect(await page.locator('.model-comparison table').evaluate(el=>el.getBoundingClientRect().width)).toBeGreaterThanOrEqual(520)
  await page.screenshot({path:path.join(out,'prediction-mobile.png'),fullPage:true})
  await page.locator('.model-comparison .table-scroll').evaluate(el=>{el.scrollLeft=el.scrollWidth})
  expect(await page.locator('.model-comparison .table-scroll').evaluate(el=>el.scrollLeft)).toBeGreaterThan(0)
  await page.locator('.model-comparison').screenshot({path:path.join(out,'model-mobile-scrolled.png')})
  await page.setViewportSize({width:1920,height:1080});await page.evaluate(()=>window.scrollTo(0,0))
  await page.getByRole('button',{name:'全屏大屏',exact:true}).click();await expect(page.getByTestId('prediction-points').locator('tbody tr')).toHaveCount(7)
  await page.screenshot({path:path.join(out,'screen.png')})
  expect(errors).toEqual([])
  writeFileSync(path.join(out,'result.json'),JSON.stringify({passed:true,base,readOnly:true,anonymousRead:true,pageErrors:errors},null,2))
}finally{await browser.close()}
