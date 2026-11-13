import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import path from 'node:path'
const origin = process.env.PREVIEW_ORIGIN ?? 'http://127.0.0.1:5173'
const out = path.resolve(process.argv[2] ?? '../docs/stage-reports/evidence/Overview-C-20261113')
mkdirSync(out, { recursive: true })
const browser = await chromium.launch({ channel: 'chrome', headless: true })
const context = await browser.newContext()
const page = await context.newPage()
const report = { browser: browser.version(), assertions: [], screenshots: [], errors: [], writes: [], expectedFailures: [], source: 'synthetic_test', city: 'demo-alpha', dataset: 'demo-alpha-v1', from: '2026-10-12', toExclusive: '2026-10-19' }
const pass = s => { report.assertions.push(s); console.log('PASS ' + s) }
page.on('pageerror', e => report.errors.push({ type: 'pageerror', message: e.message }))
page.on('console', m => { if (m.type() === 'error') report.errors.push({ type: 'console', message: m.text(), url: m.location().url }) })
page.on('request', r => { if (!['GET', 'HEAD'].includes(r.method())) report.writes.push({ method: r.method(), url: r.url() }) })
const query = new URLSearchParams({ city: report.city, dataset: report.dataset, from: report.from, to: report.toExclusive })
const url = `${origin}/?${query}#preview-c`
const loaded = async () => { await expect(page.getByTestId('metric-speed')).toBeVisible(); await expect(page.locator('.traffic-chart svg')).toBeVisible() }
try {
  const filter = new URLSearchParams({ cityId: report.city, datasetId: report.dataset, from: report.from + 'T00:00:00Z', to: report.toExclusive + 'T00:00:00Z' })
  const summary = await (await context.request.get(`${origin}/api/v1/traffic/summary?${filter}`)).json()
  const series = await (await context.request.get(`${origin}/api/v1/traffic/series?${filter}&granularity=day`)).json()
  writeFileSync(path.join(out, 'api-summary.json'), JSON.stringify(summary, null, 2)); writeFileSync(path.join(out, 'api-series.json'), JSON.stringify(series, null, 2))
  await page.goto(url); await loaded()
  await expect(page.getByTestId('metric-speed')).toHaveText(summary.data.metrics.avgSpeedKmh.toFixed(2))
  await expect(page.getByTestId('metric-congestion')).toHaveText(summary.data.metrics.congestionIndex.toFixed(2))
  await expect(page.getByTestId('metric-count')).toHaveText(String(summary.data.metrics.sampleCount))
  const peak = [...series.data.items].sort((a, b) => b.metrics.avgSpeedKmh - a.metrics.avgSpeedKmh)[0]
  await expect(page.getByTestId('observation')).toContainText(`${peak.bucket.slice(5, 10).replace('-', '/')} 日均速度 ${peak.metrics.avgSpeedKmh.toFixed(2)} km/h`)
  await expect(page.getByTestId('observation')).toContainText(peak.metrics.congestionIndex.toFixed(2))
  const chartText = await page.locator('.traffic-chart').innerText()
  expect(chartText).toContain('周六'); expect(chartText).toContain('周日'); expect(chartText).toContain('52.41')
  await expect(page.locator('.traffic-chart svg [fill="#e6f1ec"]')).toHaveCount(4)
  pass('actual API metrics, computed observation and UTC weekend/day-value labels agree')
  for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }, { width: 390, height: 844 }]) {
    await page.setViewportSize(viewport); await page.waitForTimeout(250); await page.evaluate(() => window.scrollTo(0, 0))
    const layout = await page.evaluate(() => {
      const rect = s => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, bottom: r.bottom } }
      return { pageWidth: document.documentElement.scrollWidth, chart: rect('.traffic-chart'), svg: rect('.traffic-chart svg'), metrics: rect('.c-metrics'), plot: rect('.c-chart-scroll'), heading: getComputedStyle(document.querySelector('h1')).fontSize, description: getComputedStyle(document.querySelector('.c-observation p')).fontSize, input: getComputedStyle(document.querySelector('input')).fontSize }
    })
    expect(layout.pageWidth).toBe(viewport.width)
    expect(Math.abs(layout.chart.width - layout.svg.width)).toBeLessThan(2)
    if (viewport.width > 900) { expect(layout.plot.bottom).toBeLessThan(viewport.height); expect(parseInt(layout.description)).toBeGreaterThanOrEqual(14) }
    const filename = `c-${viewport.width}x${viewport.height}.png`
    await page.screenshot({ path: path.join(out, filename), fullPage: viewport.width === 390 })
    if (viewport.width !== 390) await page.screenshot({ path: path.join(out, filename.replace('.png', '-full.png')), fullPage: true })
    else {
      await expect(page.locator('.c-scroll-hint')).toBeVisible()
      await page.locator('.c-chart-scroll').evaluate(el => { el.scrollLeft = el.scrollWidth })
      report.mobileScrollLeft = await page.locator('.c-chart-scroll').evaluate(el => el.scrollLeft)
      expect(report.mobileScrollLeft).toBeGreaterThan(0)
      await page.screenshot({ path: path.join(out, 'c-390x844-scrolled.png'), fullPage: true })
    }
    report.screenshots.push({ viewport, filename, layout }); pass(`${viewport.width}: page fits, chart resizes, main plot visible on desktop`)
  }
  await page.setViewportSize({ width: 1366, height: 768 }); await page.goto(url); await loaded()
  await page.locator('.c-picker summary').click()
  await expect(page.getByLabel('城市选择')).toBeVisible(); await expect(page.getByLabel('数据集选择')).toHaveValue('demo-alpha-v1')
  await page.getByLabel('城市选择').selectOption('demo-beta'); await loaded(); await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1')
  await page.getByLabel('城市选择').selectOption('demo-alpha'); await loaded()
  await page.locator('.c-picker summary').click()
  pass('compact city/dataset picker opens and changes the real association')
  await page.getByLabel('结束日期', { exact: true }).fill('2030-01-02')
  await page.getByLabel('起始日期', { exact: true }).fill('2030-01-01'); await page.getByLabel('起始日期', { exact: true }).dispatchEvent('change')
  await expect(page.getByTestId('metric-speed')).toHaveText('—'); await expect(page.locator('.traffic-chart')).toHaveCount(0)
  await expect(page.getByRole('status')).toContainText('该窗口暂无城市级观测'); pass('real empty window removes plot and uses unknown metrics')
  await page.goto(url); await loaded()
  const before = [...report.errors]; report.errors.length = 0
  await page.route('**/api/v1/traffic/series?*', route => route.abort('connectionfailed'))
  await page.getByRole('button', { name: '刷新数据', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('无法连接服务'); await expect(page.getByTestId('metric-speed')).toHaveCount(0)
  report.expectedFailures.push(...report.errors); report.errors = before
  await page.screenshot({ path: path.join(out, 'c-request-error.png') })
  await page.unroute('**/api/v1/traffic/series?*'); await page.getByRole('button', { name: '重新读取' }).click(); await loaded()
  pass('series transport failure clears old metrics/observation and retry recovers')
  await page.locator('.c-provenance summary').click(); await expect(page.locator('.c-table-scroll')).toBeVisible()
  await expect(page.locator('.c-data-content')).toContainText('demo-alpha-v1')
  await page.locator('.c-provenance summary').click()
  await page.getByLabel('起始日期', { exact: true }).focus(); await page.keyboard.press('Tab')
  expect(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle)).toBe('solid'); pass('details reveal real source/table; keyboard input focus is visible')
  for (const hash of ['preview-a', 'preview-b', 'overview', 'traffic', 'prediction', 'management', 'screen']) {
    await page.goto(`${origin}/#${hash}`)
    await expect(page.locator('h1')).toBeVisible()
    await expect(page.locator('.commute-c')).toHaveCount(0)
    if (hash.startsWith('preview-')) await loaded()
    if (['overview', 'traffic', 'screen'].includes(hash)) await expect(page.locator('.workbench .traffic-chart svg').first()).toBeVisible()
    if (hash === 'prediction') await expect(page.getByTestId('prediction-points')).toBeVisible()
    if (hash === 'management') { await expect(page.getByRole('button', { name: '登录', exact: true }).first()).toBeVisible(); await expect(page.getByRole('button', { name: '注册', exact: true })).toBeVisible() }
    pass(`${hash} preserved without C styles`)
  }
  report.existingErrors = report.errors.filter(e => e.type === 'console' && ((e.url === `${origin}/favicon.ico` && e.message.includes('404')) || (e.url === `${origin}/api/v1/auth/me` && e.message.includes('401'))))
  report.newErrors = report.errors.filter(e => !report.existingErrors.includes(e)); expect(report.newErrors).toEqual([]); expect(report.writes).toEqual([])
  report.passed = true; pass('no new console/page errors or write requests')
} finally {
  report.finishedAt = new Date().toISOString()
  report.sourceHashes = Object.fromEntries(['../src/preview/OverviewC.vue', '../src/preview/commuteProfile.ts', '../src/preview/useOverview.ts'].map(f => [f, createHash('sha256').update(readFileSync(new URL(f, import.meta.url))).digest('hex')]))
  writeFileSync(path.join(out, 'browser-verification.json'), JSON.stringify(report, null, 2)); await browser.close()
}
