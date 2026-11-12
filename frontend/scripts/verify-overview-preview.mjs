// Read-only acceptance against the running current-source Vite/backend pair.
// Success and empty-state requests use actual APIs. Offline is a browser network failure, not mocked JSON.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import path from 'node:path'
const origin = process.env.PREVIEW_ORIGIN ?? 'http://127.0.0.1:5173'
const output = path.resolve(process.argv[2] ?? '../docs/stage-reports/evidence/Overview-AB-20261112')
mkdirSync(output, { recursive: true })
const browser = await chromium.launch({ channel: 'chrome', headless: true })
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 } })
const page = await context.newPage()
const evidence = { origin, browser: browser.version(), viewportConditions: [], assertions: [], errors: [], writes: [], responses: [], startedAt: new Date().toISOString() }
page.on('pageerror', e => evidence.errors.push({ type: 'pageerror', message: e.message }))
page.on('console', m => { if (m.type() === 'error') evidence.errors.push({ type: 'console', message: m.text(), url: m.location().url }) })
page.on('request', r => { if (!['GET', 'HEAD'].includes(r.method())) evidence.writes.push({ method: r.method(), url: r.url() }) })
page.on('response', r => { if (new URL(r.url()).pathname.startsWith('/api/')) evidence.responses.push({ url: r.url(), status: r.status() }) })
const pass = name => { evidence.assertions.push(name); console.log(`PASS ${name}`) }
const params = new URLSearchParams({ city: 'demo-alpha', dataset: 'demo-alpha-v1', from: '2026-10-12', to: '2026-10-19' })
const url = direction => `${origin}/?${params}#preview-${direction}`
const loaded = async () => { await expect(page.getByTestId('metric-speed')).toBeVisible(); await expect(page.locator('.traffic-chart svg')).toBeVisible() }
try {
  for (const [name, endpoint] of [['cities', '/api/v1/cities'], ['availability', '/api/v1/traffic/availability?cityId=demo-alpha']]) {
    const data = await (await context.request.get(origin + endpoint)).json()
    writeFileSync(path.join(output, `api-${name}.json`), JSON.stringify(data, null, 2))
  }
  const summary = await (await context.request.get(`${origin}/api/v1/traffic/summary?${new URLSearchParams({ cityId: 'demo-alpha', datasetId: 'demo-alpha-v1', from: '2026-10-12T00:00:00Z', to: '2026-10-19T00:00:00Z' })}`)).json()
  const series = await (await context.request.get(`${origin}/api/v1/traffic/series?${new URLSearchParams({ cityId: 'demo-alpha', datasetId: 'demo-alpha-v1', from: '2026-10-12T00:00:00Z', to: '2026-10-19T00:00:00Z', granularity: 'day' })}`)).json()
  writeFileSync(path.join(output, 'api-summary.json'), JSON.stringify(summary, null, 2))
  writeFileSync(path.join(output, 'api-series.json'), JSON.stringify(series, null, 2))
  for (const direction of ['a', 'b']) {
    await page.goto(url(direction)); await loaded()
    await expect(page.getByTestId('metric-speed')).toHaveText(summary.data.metrics.avgSpeedKmh.toFixed(2))
    await expect(page.getByTestId('metric-congestion')).toHaveText(summary.data.metrics.congestionIndex.toFixed(2))
    await expect(page.getByTestId('metric-count')).toHaveText(String(summary.data.metrics.sampleCount))
    await expect(page.getByTestId('data-as-of')).toContainText(summary.data.metrics.dataAsOf.slice(0, 10))
    pass(`${direction}: statistics equal actual summary API, data cutoff visible`)
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }, { width: 390, height: 844 }]) {
      await page.setViewportSize(viewport)
      await page.waitForTimeout(350)
      await page.evaluate(() => window.scrollTo(0, 0))
      const dimensions = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth, chart: document.querySelector('.traffic-chart').getBoundingClientRect().width, svg: Number(document.querySelector('.traffic-chart svg').getAttribute('width')) }))
      expect(dimensions.scroll).toBeLessThanOrEqual(viewport.width)
      expect(Math.abs(dimensions.chart - dimensions.svg)).toBeLessThan(2)
      const file = `${direction}-${viewport.width}x${viewport.height}.png`
      await page.screenshot({ path: path.join(output, file), fullPage: viewport.width === 390 })
      if (viewport.width !== 390) await page.screenshot({ path: path.join(output, `${direction}-${viewport.width}x${viewport.height}-full.png`), fullPage: true })
      evidence.viewportConditions.push({ direction, viewport, city: 'demo-alpha', dataset: 'demo-alpha-v1', from: '2026-10-12', toExclusive: '2026-10-19', source: summary.meta.sourceType, file, dimensions })
      pass(`${direction}: ${viewport.width} layout and ECharts resize`)
    }
    // Real empty query, not a simulated successful payload.
    await page.getByLabel('结束日期', { exact: true }).fill('2030-01-02')
    await page.getByLabel('起始日期', { exact: true }).fill('2030-01-01'); await page.getByLabel('起始日期', { exact: true }).dispatchEvent('change')
    await expect(page.getByText('该窗口暂无城市级观测', { exact: true })).toBeVisible()
    await expect(page.getByTestId('metric-speed')).toHaveText('—')
    await expect(page.locator('.traffic-chart')).toHaveCount(0)
    pass(`${direction}: actual empty window uses unknown values and no stale chart`)
    await page.screenshot({ path: path.join(output, `${direction}-empty.png`), fullPage: true })
    await page.goto(url(direction)); await loaded()
    const priorErrors = [...evidence.errors]; evidence.errors.length = 0
    await page.route('**/api/v1/traffic/series?*', route => route.abort('connectionfailed'))
    await page.getByRole('button', { name: '刷新数据', exact: true }).click()
    await expect(page.getByRole('alert')).toContainText('无法连接服务')
    await expect(page.getByTestId('metric-speed')).toHaveCount(0)
    await page.screenshot({ path: path.join(output, `${direction}-series-error.png`), fullPage: true })
    evidence.expectedTransportErrors ??= []
    evidence.expectedTransportErrors.push(...evidence.errors); evidence.errors = priorErrors
    await page.unroute('**/api/v1/traffic/series?*')
    await page.getByRole('button', { name: '重新读取' }).click(); await loaded()
    pass(`${direction}: interrupted series transport removes all stale statistics; retry recovers`)
  }
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto(url('a')); await loaded()
  const before = await page.getByTestId('metric-speed').innerText()
  await page.locator('.direction-switch a').filter({ hasText: '方向 B' }).click()
  await expect(page.locator('.direction-b')).toBeVisible()
  await expect(page.getByTestId('metric-speed')).toHaveText(before)
  await expect(page.getByLabel('起始日期', { exact: true })).toHaveValue('2026-10-12')
  pass('A/B switches in place and preserves query results and dates')
  await page.getByLabel('城市选择').selectOption('demo-beta'); await loaded()
  await expect(page.getByLabel('数据集选择')).toHaveValue('demo-beta-v1')
  await page.getByRole('button', { name: '刷新数据', exact: true }).click(); await loaded()
  pass('city changes dataset association; dataset selector and refresh remain usable')
  await page.getByLabel('起始日期', { exact: true }).fill('2031-01-01'); await page.getByLabel('起始日期', { exact: true }).dispatchEvent('change')
  await expect(page.getByRole('alert')).toContainText('结束日期必须晚于开始日期')
  await expect(page.getByTestId('metric-speed')).toHaveCount(0)
  pass('invalid dates clear previous statistics and show adjacent explanation')
  await page.goto(url('a')); await loaded()
  // Record console separately for intentional offline failures.
  const healthyErrors = [...evidence.errors]; evidence.errors.length = 0
  await context.setOffline(true)
  await page.getByRole('button', { name: '刷新数据', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('无法连接服务')
  await expect(page.getByTestId('metric-speed')).toHaveCount(0)
  await page.screenshot({ path: path.join(output, 'a-network-error.png'), fullPage: true })
  evidence.expectedOfflineErrors = [...evidence.errors]; evidence.errors = healthyErrors
  await context.setOffline(false)
  await page.getByRole('button', { name: '重新读取' }).click(); await loaded()
  pass('real browser offline failure clears stale success; retry recovers')
  // Stall real requests, inspect loading, then resume to actual server.
  let release
  const gate = new Promise(resolve => { release = resolve })
  await page.route('**/api/v1/cities', async route => { await gate; await route.continue() })
  await page.getByRole('button', { name: '刷新数据', exact: true }).click()
  await expect(page.getByRole('status')).toContainText('正在读取城市目录')
  await expect(page.getByTestId('metric-speed')).toHaveCount(0)
  await page.screenshot({ path: path.join(output, 'a-loading.png') })
  release(); await loaded(); await page.unroute('**/api/v1/cities')
  pass('loading clears old results; stalled real request resumes without payload replacement')
  await page.keyboard.press('Tab')
  const focus = await page.evaluate(() => ({ tag: document.activeElement.tagName, outline: getComputedStyle(document.activeElement).outlineStyle }))
  expect(focus.outline).toBe('solid'); pass('keyboard focus has a visible outline')
  const seen = new Set()
  for (let i = 0; i < 45; i++) {
    await page.keyboard.press('Tab')
    const active = await page.evaluate(() => ({ label: document.activeElement.getAttribute('aria-label'), text: document.activeElement.textContent?.trim(), outline: getComputedStyle(document.activeElement).outlineStyle }))
    const label = active.label ?? active.text
    if (['城市选择', '数据集选择', '起始日期', '结束日期', '刷新数据'].includes(label)) { seen.add(label); expect(active.outline, `keyboard focus on ${label}`).toBe('solid') }
  }
  expect(seen.size).toBe(5); pass('Tab reaches all five main filter controls with visible focus')
  // Original pages render through the original hash router. No mutating actions.
  for (const [hash, title] of [['overview', '总览首页'], ['traffic', '交通分析'], ['prediction', '智能预测'], ['management', '数据管理'], ['screen', '城市通勤态势总览']]) {
    await page.goto(`${origin}/#${hash}`)
    await expect(page.locator('h1')).toHaveText(title)
    if (hash === 'management') {
      await expect(page.getByRole('button', { name: '登录', exact: true }).first()).toBeVisible()
      await expect(page.getByRole('button', { name: '注册', exact: true })).toBeVisible()
    }
    expect(await page.locator('.overview-preview').count()).toBe(0)
    pass(`original ${hash} route remains reachable, preview styles absent`)
  }
  evidence.existingResourceErrors = evidence.errors.filter(e => e.type === 'console' && ((e.url === `${origin}/favicon.ico` && e.message.includes('404')) || (e.url === `${origin}/api/v1/auth/me` && e.message.includes('401'))))
  evidence.newErrors = evidence.errors.filter(e => !evidence.existingResourceErrors.includes(e))
  expect(evidence.newErrors).toEqual([])
  expect(evidence.writes).toEqual([])
  pass('no new healthy-console/page errors; no write requests')
  evidence.passed = true
} finally {
  evidence.sourceHashes = Object.fromEntries(['../src/PreviewRoot.vue', '../src/preview/OverviewPreview.vue', '../src/preview/useOverview.ts', '../src/api/traffic.ts', '../src/api/availability.ts'].map(file => [file, createHash('sha256').update(readFileSync(new URL(file, import.meta.url))).digest('hex')]))
  evidence.finishedAt = new Date().toISOString()
  writeFileSync(path.join(output, 'browser-verification.json'), JSON.stringify(evidence, null, 2))
  await browser.close()
}
