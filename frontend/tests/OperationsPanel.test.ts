import { mount, flushPromises } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import OperationsPanel from '../src/components/OperationsPanel.vue'
afterEach(() => vi.unstubAllGlobals())
function mock(enabled = true) {
  const fetcher = vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => url.endsWith('/registration') ? { enabled } : url.endsWith('/csrf') ? { headerName: 'X-CSRF-TOKEN', token: 'test' } : url.endsWith('/me') ? Promise.reject(new Error('anonymous')) : {} }))
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}
it('registers then offers login with username retained and passwords cleared', async () => {
  const fetcher = mock(); const view = mount(OperationsPanel); await flushPromises()
  await view.findAll('button').find(b => b.text() === '注册')!.trigger('click')
  const inputs = view.findAll('input')
  await inputs[0].setValue('demo-test'); await inputs[1].setValue('random-test-only-123'); await inputs[2].setValue('random-test-only-123')
  expect(inputs[1].attributes('autocomplete')).toBe('new-password')
  await view.get('form').trigger('submit'); await flushPromises()
  expect(fetcher.mock.calls.some(c => c[0].endsWith('/register'))).toBe(true)
  expect(view.get('[role="status"]').text()).toContain('注册成功')
  expect((view.findAll('input')[0].element as HTMLInputElement).value).toBe('demo-test')
  expect((view.findAll('input')[1].element as HTMLInputElement).value).toBe('')
  expect(view.findAll('input')).toHaveLength(2); view.unmount()
})
it('explains unavailable registration when disabled', async () => {
  mock(false); const view = mount(OperationsPanel); await flushPromises()
  expect(view.text()).toContain('注册当前不可用')
  expect(view.findAll('button').some(b => b.text() === '注册')).toBe(false); view.unmount()
})
it('rejects mismatched passwords before sending credentials and clears both fields', async () => {
  const fetcher = mock(); const view = mount(OperationsPanel); await flushPromises()
  await view.findAll('button').find(b => b.text() === '注册')!.trigger('click')
  const inputs = view.findAll('input')
  await inputs[0].setValue('demo-test'); await inputs[1].setValue('random-test-only-123'); await inputs[2].setValue('different-test-only-123')
  await view.get('form').trigger('submit'); await flushPromises()
  expect(view.get('[role="status"]').text()).toContain('两次密码不一致')
  expect(fetcher.mock.calls.some(c => c[0].endsWith('/register'))).toBe(false)
  expect((inputs[1].element as HTMLInputElement).value).toBe(''); view.unmount()
})
