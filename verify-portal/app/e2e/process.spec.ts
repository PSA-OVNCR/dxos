// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Mục "Quy trình đã qua" (chứng nhận quy trình, docs/pha-he.md) trên Chromium thật, dưới CSP thật của cổng, với gói và
// repo neo của vector dùng chung `sdk/js/test/vectors/process/`. Thêm dòng tên miền tổ chức (docs/cong-bo-khoa.md).
import { expect, mockVerifyApi, SEAL_ID, sha256hex, test } from './mock'

const PAGE = `/apps/verify/#${SEAL_ID}`
/** Tệp của các vector quy trình (witness/tests/test_process.py FILE). */
const FILE = Buffer.from('bản scan công văn đến')

async function openWith(page: import('@playwright/test').Page, vector: string, view: Record<string, unknown> = {}) {
  await mockVerifyApi(page, { requireFile: true, sha256: sha256hex(FILE), bundleVector: `process/${vector}`, anchor: 'vector', view })
  await page.goto(PAGE)
  await page.setInputFiles('input[type=file]', { name: 'cong-van.pdf', mimeType: 'application/pdf', buffer: FILE })
  await expect(page.getByTestId('verdict')).toHaveText('Hợp lệ — đã đối chiếu repo neo')
}

test('văn bản đến do AI soạn: bốn kết luận đạt, các bước có nhãn trợ lý AI', async ({ page }) => {
  await openWith(page, 'ok-app-c')
  const box = page.getByTestId('process')
  await expect(box.getByRole('heading', { name: 'Quy trình đã qua' })).toBeVisible()
  for (const key of ['quarantine', 'four_eyes', 'pii', 'ai']) {
    await expect(box.locator(`[data-claim="${key}"]`)).toHaveClass(/ok/)
  }
  await expect(box.locator('[data-claim="pii"]')).toContainText('CCCD 1, SĐT 1')
  await expect(box.locator('[data-claim="ai"]')).toContainText('dxos-agent-tiep-nhan, nhãn do máy chủ ghi')
  await box.getByText('Các bước trong sổ cái (9)').click()
  await expect(box.locator('ol.steps li').first()).toContainText('Tạo bản ghi (trợ lý AI "dxos-agent-tiep-nhan")')
})

test('AI chưa được người nhận lại: dòng trợ lý AI là cảnh báo, nhãn niêm phong không đổi', async ({ page }) => {
  await openWith(page, 'ai-not-confirmed')
  await expect(page.getByTestId('process').locator('[data-claim="ai"]')).toHaveClass(/warn/)
})

test('máy chủ sửa một bước: chứng nhận quy trình không đạt, không hiện kết luận nào', async ({ page }) => {
  await openWith(page, 'tampered-body')
  const box = page.getByTestId('process')
  await expect(box.getByText('Chứng nhận quy trình không đạt (PROCESS_BODY): không dùng phần này làm căn cứ.')).toBeVisible()
  await expect(box.locator('[data-claim]')).toHaveCount(0)
})

test('máy chủ không khai tên miền: nói rõ tên đơn vị là tự khai', async ({ page }) => {
  await openWith(page, 'ok-app-c')
  await expect(page.getByTestId('issuer-domain')).toHaveText('Máy chủ không khai tên miền của tổ chức: tên đơn vị ở trên do máy chủ tự khai.')
})

test('máy chủ khai tên miền mà bản dựng không được đọc nó: không gọi mạng, không vi phạm CSP, chỉ cách kiểm độc lập', async ({ page }) => {
  // Bản dựng của Playwright không có VITE_ISSUER_ORIGIN (CSP chỉ cho cùng origin): cổng không được thử gọi saomai.vn.
  // Guard của mock làm test hỏng nếu có vi phạm CSP.
  const outside: string[] = []
  page.on('request', (r) => { if (new URL(r.url()).host !== '127.0.0.1:4173') outside.push(r.url()) })
  await openWith(page, 'ok-app-c', { issuer_domain: 'saomai.vn' })
  await expect(page.getByTestId('issuer-domain')).toHaveText(
    'Máy chủ khai tên miền của tổ chức là saomai.vn; cổng này chưa được cấu hình để tự đọc tệp công bố khóa ở đó.')
  await expect(page.getByText(/dxos-witness verify-bundle --issuer-domain/)).toBeVisible()
  expect(outside).toEqual([])
})
