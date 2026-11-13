// Read-only check of the final managed demonstration service. Never submits auth or data writes.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import path from 'node:path'
const base=process.env.PRODUCT_BASE??'http://127.0.0.1:5173',out=path.resolve(process.argv[2]??'outputs/formal-shell')
mkdirSync(out,{recursive:true})
const browser=await chromium.launch({channel:'chrome',headless:true}),page=await browser.newPage()
const report={base,passed:false,errors:[],writes:[],layouts:[],checks:[]}
page.on('console',m=>{if(m.type()==='error')report.errors.push({message:m.text(),url:m.location().url})});page.on('pageerror',e=>report.errors.push({message:e.message}));page.on('request',r=>{if(!['GET','HEAD'].includes(r.method()))report.writes.push(r.method())})
try {
  await page.goto(base+'/?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19#overview');await expect(page.getByTestId('metric-speed')).toHaveText('46.92')
  for(const v of [{width:1920,height:1080},{width:1366,height:768},{width:390,height:844}]) {
    await page.setViewportSize(v);await page.mouse.move(v.width-2,2);await page.evaluate(()=>window.scrollTo(0,0));await page.waitForTimeout(250)
    const layout=await page.evaluate(()=>({width:document.documentElement.scrollWidth,chartWidth:document.querySelector('.traffic-chart').getBoundingClientRect().width,svgWidth:document.querySelector('.traffic-chart svg').getBoundingClientRect().width,descriptionFont:getComputedStyle(document.querySelector('.c-observation p')).fontSize}))
    expect(layout.width).toBe(v.width);expect(layout.chartWidth).toBe(layout.svgWidth)
    await page.screenshot({path:path.join(out,`formal-overview-${v.width}x${v.height}.png`),fullPage:v.width===390});report.layouts.push({viewport:v,...layout})
  }
  await page.setViewportSize({width:1366,height:768});await page.getByLabel('城市选择').selectOption('demo-beta');await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1');await expect(page.getByTestId('metric-speed')).toBeVisible()
  await page.getByLabel('起始日期',{exact:true}).fill('2026-10-11');await page.getByLabel('起始日期',{exact:true}).dispatchEvent('change');await expect(page.getByTestId('metric-speed')).toBeVisible()
  for(const [label,test]of [['交通分析','kpi-speed'],['智能预测','prediction-panel'],['数据管理','operations-title'],['全屏大屏','traffic-dashboard']]) {
    await page.getByRole('navigation').getByRole('button',{name:label,exact:true}).click();await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1')
    if(label==='数据管理')await expect(page.locator('#operations-title')).toBeVisible();else await expect(page.getByTestId(test)).toBeVisible()
    if(label==='全屏大屏') await expect(page.getByTestId('prediction-panel')).toBeVisible()
    if(label==='交通分析')await expect(page.getByLabel('开始日期 UTC')).toHaveValue('2026-10-11')
    report.checks.push(label+' preserves BETA context')
  }
  await page.goto(base+'/');await expect(page.getByTestId('metric-speed')).toBeVisible();expect(new URL(page.url()).hash).toBe('#overview');report.checks.push('bare / opens the formal C overview without preview hash')
  report.expectedErrors=report.errors.filter(e=>(e.url?.endsWith('/favicon.ico')&&e.message.includes('404'))||(e.url?.endsWith('/api/v1/auth/me')&&e.message.includes('401')))
  report.newErrors=report.errors.filter(e=>!report.expectedErrors.includes(e));expect(report.newErrors).toEqual([]);expect(report.writes).toEqual([]);report.passed=true
} finally {
  report.sourceHashes=Object.fromEntries(['App.vue','workbench.css','preview/OverviewC.vue','preview/useOverview.ts','components/OperationsPanel.vue','components/CityUploadWizard.vue'].map(f=>[f,createHash('sha256').update(readFileSync(new URL('../src/'+f,import.meta.url))).digest('hex')]))
  writeFileSync(path.join(out,'formal-browser.json'),JSON.stringify(report,null,2));await browser.close()
}
