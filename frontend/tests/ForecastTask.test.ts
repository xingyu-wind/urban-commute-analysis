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
