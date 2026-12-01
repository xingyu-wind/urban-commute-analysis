import { mount, flushPromises } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import ForecastTask from '../src/components/ForecastTask.vue'
import { operation } from '../src/api/operations'
vi.mock('../src/api/operations', () => ({ operation: vi.fn() }))
afterEach(() => { vi.resetAllMocks() })
it('updates an already mounted prediction panel on login and logout', async () => {
  let role = ''
  vi.mocked(operation).mockImplementation(async path => {
    if (path === 'auth/me') {
      if (!role) throw new Error('unauthorized')
      return { role }
    }
    return []
  })
  const view = mount(ForecastTask, { props: { cityId: 'demo', datasetId: 'demo-v1' } })
  await flushPromises(); expect(view.find('button').exists()).toBe(false)
  role = 'ADMIN'; window.dispatchEvent(new Event('commute-auth-changed')); await flushPromises()
  expect(view.get('button').text()).toBe('生成七日预测')
  role = ''; window.dispatchEvent(new Event('commute-auth-changed')); await flushPromises()
  expect(view.find('button').exists()).toBe(false)
  role = 'READER'; window.dispatchEvent(new Event('commute-auth-changed')); await flushPromises()
  expect(view.text()).toContain('只读账号'); expect(view.find('button').exists()).toBe(false)
  view.unmount()
})
it('discards an older identity response arriving after logout', async () => {
  let resolveOld: (value: unknown) => void = () => {}
  vi.mocked(operation).mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve }))
    .mockRejectedValue(new Error('unauthorized'))
  const view = mount(ForecastTask, { props: { cityId: 'demo', datasetId: 'demo-v1' } })
  window.dispatchEvent(new Event('commute-auth-changed')); await flushPromises()
  resolveOld({ role: 'ADMIN' }); await flushPromises()
  expect(view.find('button').exists()).toBe(false)
  view.unmount()
})

it('labels the retained release during running task states and keeps failure retry available', async () => {
  let status = 'RUNNING'
  vi.mocked(operation).mockImplementation(async path => path === 'auth/me' ? { role: 'ADMIN' } : [
    { id: 'task-1', status, error_code: status === 'FAILED' ? 'TRAINING_FAILED' : null, import_ids: [] }
  ])
  const view = mount(ForecastTask, { props: { cityId: 'demo', datasetId: 'demo-v1', hasRelease: true } })
  await flushPromises()
  expect(view.get('.retained-release').text()).toContain('下方显示上次结果')
  expect(view.get('[data-testid="forecast-task-status"]').text()).toContain('正在训练')
  expect(view.get('button').attributes('disabled')).toBeDefined()
  expect(view.text()).not.toContain('%')
  expect(view.get('details').attributes('open')).toBeUndefined()
  status = 'FAILED'; window.dispatchEvent(new Event('commute-auth-changed')); await flushPromises()
  expect(view.text()).toContain('后台任务执行失败')
  expect(view.findAll('button').some(button => button.text() === '重试预测任务')).toBe(true)
  expect(view.get('.retained-release').text()).toContain('下方显示上次结果')
  view.unmount()
})
