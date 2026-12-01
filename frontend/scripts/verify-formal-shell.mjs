// Read-only check of an existing source service. No imports, auth submissions or training.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { createHash } from 'node:crypto'
const base=process.env.PRODUCT_BASE??'http://127.0.0.1:5173',out=path.resolve(process.argv[2]??'outputs/formal-shell')
mkdirSync(out,{recursive:true})
const browser=await chromium.launch({channel:'chrome',headless:true}),page=await browser.newPage()
const report={base,browser:browser.version(),capturedAt:new Date().toISOString(),passed:false,errors:[],writes:[],layouts:[],checks:[]}
page.on('pageerror',e=>report.errors.push(e.message));page.on('request',r=>{if(!['GET','HEAD'].includes(r.method()))report.writes.push(r.method())})
const query='?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19'
const nav=label=>page.getByRole('navigation').getByRole('button',{name:label,exact:true}).click()
const speed=()=>page.getByTestId('kpi-speed')
try {
  await page.goto(base+'/'+query+'#overview');await expect(speed()).toContainText('46.92')
  expect(new URL(page.url()).hash).toBe('#traffic');expect(new URL(page.url()).search).toBe(query)
  await expect(page.getByRole('navigation').getByRole('button')).toHaveCount(4)
  await expect(page.locator('input[type=date]')).toHaveCount(2)
  await expect(page.locator('.analysis-metrics .kpi-card')).toHaveCount(3)
  await expect(page.locator('.trend-panel')).toHaveCount(1)
  await expect(page.locator('.region-panel .chart-empty')).toBeVisible()
  await expect(page.getByTestId('roads-empty')).toBeVisible()
  await expect(page.getByText('暂无地图点位')).toBeVisible()
  await expect(page.locator('.analysis-observation')).toContainText('本窗口最高')
  await expect(page.locator('.product-source')).toHaveCount(0)
  await expect(page.locator('header .screen-entry')).toHaveCount(0)
  await expect(page.getByRole('navigation').getByRole('button',{name:'运行大屏',exact:true})).toBeVisible()
  report.checks.push('legacy alias preserves query; one filter/metric/trend set; CITY-only regional/map/road empty states')
  for(const v of [{width:1920,height:1080},{width:1366,height:768},{width:390,height:844}]) {
    await page.setViewportSize(v);await page.mouse.move(v.width-2,2);await page.evaluate(()=>window.scrollTo(0,0));await page.waitForTimeout(250)
    const layout=await page.evaluate(()=>({width:document.documentElement.scrollWidth,chartWidth:document.querySelector('.traffic-chart').getBoundingClientRect().width,svgWidth:document.querySelector('.traffic-chart svg').getBoundingClientRect().width,descriptionFont:getComputedStyle(document.querySelector('.analysis-observation p')).fontSize}))
    expect(layout.width).toBe(v.width);expect(layout.chartWidth).toBe(layout.svgWidth)
    if(v.width===390){expect(layout.chartWidth).toBeGreaterThanOrEqual(650);await page.locator('.profile-scroll').evaluate(el=>{el.scrollLeft=el.scrollWidth});expect(await page.locator('.profile-scroll').evaluate(el=>el.scrollLeft)).toBeGreaterThan(0);await page.locator('.profile-scroll').evaluate(el=>{el.scrollLeft=0})}
    await page.screenshot({path:path.join(out,`traffic-${v.width}x${v.height}.png`),fullPage:true});report.layouts.push({viewport:v,...layout})
  }
  await page.setViewportSize({width:1366,height:768})
  await page.getByLabel('趋势粒度').selectOption('hour');await expect(speed()).toBeVisible();await expect(page.locator('.analysis-observation')).toContainText('时段平均速度')
  await page.locator('.chart-data summary').click();await expect(page.locator('.chart-data tbody tr')).toHaveCount(168)
  await page.getByLabel('趋势粒度').selectOption('day');await expect(page.locator('.chart-data tbody tr')).toHaveCount(7)
  await page.locator('.warehouse-entry summary').click();await expect(page.getByTestId('warehouse-panel')).toHaveAttribute('aria-busy','false');report.warehouseState=await page.getByTestId('warehouse-panel').innerText()
  report.checks.push('day/hour queries, observed text, trend table and warehouse entry')
  await page.getByRole('button',{name:'前往智能预测',exact:true}).click();await expect(page.getByTestId('prediction-panel')).toBeVisible();await expect(page.locator('.prediction-window-note')).toHaveCount(0)
  await page.locator('.product-brand').click();await expect(speed()).toBeVisible()
  await page.getByLabel('起始日期',{exact:true}).fill('2026-10-11');await page.getByLabel('起始日期',{exact:true}).dispatchEvent('change');await expect(speed()).toBeVisible()
  const selected=new URL(page.url()).search
  await page.getByRole('button',{name:'运行大屏',exact:true}).click();await expect(page.getByTestId('prediction-panel')).toBeVisible();expect(new URL(page.url()).search).toBe(selected)
  await page.getByRole('button',{name:'全屏 / 退出',exact:true}).click();await expect.poll(()=>page.evaluate(()=>!!document.fullscreenElement)).toBe(true)
  await page.getByRole('button',{name:'全屏 / 退出',exact:true}).click();await expect.poll(()=>page.evaluate(()=>!!document.fullscreenElement)).toBe(false)
  await page.screenshot({path:path.join(out,'screen.png'),fullPage:true})
  await page.getByRole('button',{name:'返回分析',exact:true}).click();await expect(speed()).toBeVisible();expect(new URL(page.url()).search).toBe(selected)
  await page.goBack();await expect(page.locator('.screen-mode')).toBeVisible();await page.goForward();await expect(speed()).toBeVisible()
  await page.getByLabel('城市选择').selectOption('demo-beta');await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1');await expect(speed()).toBeVisible()
  await page.goBack();await expect(page.getByLabel('城市选择')).toHaveValue('demo-alpha');await expect(page.getByLabel('起始日期',{exact:true})).toHaveValue('2026-10-11')
  await page.goForward();await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');await page.reload();await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1');await expect(speed()).toBeVisible()
  for(const label of ['智能预测','数据管理','交通分析']){await nav(label);await expect(page.getByLabel('城市选择')).toHaveValue('demo-beta');await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1')}
  report.checks.push('prediction CTA, logo, actual fullscreen enter/exit, screen return/history, city/dataset back/forward/reload and cross-page conditions')
  for(const hash of ['traffic','prediction','management','screen']){await page.goto(base+'/'+query+'#'+hash);await expect(page.locator('h1')).toHaveText({traffic:'交通分析',prediction:'智能预测',management:'数据管理',screen:'交通大屏'}[hash]);await expect(page.locator('.shared-state.failure')).toHaveCount(0);expect(new URL(page.url()).search).toBe(query);if(hash==='traffic')await expect(speed()).toBeVisible();else if(hash==='screen')await expect(page.locator('.screen-context')).toContainText('demo-alpha-v1');else if(hash==='prediction')await expect(page.getByTestId('prediction-panel')).toBeVisible();else await expect(page.locator('#operations-title')).toBeVisible()}
  await page.goto(base+'/');await expect(speed()).toBeVisible();expect(new URL(page.url()).hash).toBe('#traffic')
  report.checks.push('public direct hashes and bare default entry')
  await page.goto(base+'/'+query+'#preview-c');await expect(page.locator('.commute-c')).toBeVisible();await expect(page.getByTestId('metric-speed')).toHaveText('46.92');await page.getByRole('link',{name:'查看交通分析'}).click();await expect(speed()).toContainText('46.92');report.checks.push('historical C preview remains usable and returns to unified analysis')
  expect(report.errors).toEqual([]);expect(report.writes).toEqual([]);report.passed=true
} finally {report.sourceHashes=Object.fromEntries(['App.vue','PreviewRoot.vue','workbench.css','preview/commuteProfile.ts','preview/useOverview.ts','components/TrafficDashboard.vue','components/TrafficChart.vue'].map(f=>[f,createHash('sha256').update(readFileSync(new URL('../src/'+f,import.meta.url))).digest('hex')]));writeFileSync(path.join(out,'formal-browser.json'),JSON.stringify(report,null,2));await browser.close()}
