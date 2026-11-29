// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// App C "Tiếp nhận văn bản đến" trên trình duyệt thật (docs/tac-tu-ai.md): hồ sơ nháp do trợ lý AI tạo từ bản scan
// hư cấu demo/van-ban-den/cong-van-den-scan.pdf → văn thư thấy nhãn AI, nút trình bị khóa, kết quả OCR và dò PII,
// dòng đời ghi "trợ lý AI"; ghi đơn vị nhận, hạn giải quyết, kiểm liên kết đối soát của nơi gửi (Nghị định 30/2020,
// Điều 21 khoản 2), lưu xác nhận, trình, rà PII → lãnh đạo thấy phân phối, đồng ý → niêm phong → sổ đăng ký văn bản
// đến → đối soát công khai bằng chính bản scan.
//
// Hồ sơ phải được trợ lý tạo trước (mô hình chạy vài phút, không hợp với bộ kiểm trình duyệt):
//   dxos-tro-ly … tiep-nhan demo/van-ban-den/cong-van-den-scan.pdf     # in "Hồ sơ nháp: <id>"
//   DXOS_APP_C_RECORD=<id> DXOS_WEB_LIVE=1 … npm run test:live -- app-c.spec.ts
// Tùy chọn, để thử bước xác thực văn bản đến: DXOS_APP_C_LINK = liên kết đối soát của một niêm phong trên cùng máy chủ
// có chứa đúng tệp đã tải lên (phải hiện "Khớp"); DXOS_APP_C_BAD_LINK = liên kết của niêm phong khác (phải "Không khớp");
// DXOS_APP_C_EXTERNAL_LINK = liên kết đối soát trên một máy chủ DX-OS KHÁC có niêm phong chứa đúng tệp này: ứng dụng không
// gọi sang máy kia (CSP connect-src 'self') mà đưa liên kết; người dùng mở trang đối soát của máy kia, chọn tệp, thấy "Khớp".
// Chạy thật lần đầu trên bản demo 27/11/2026; bản 1.1.0 ngày 28/11/2026; đối soát chéo hai máy chủ ngày 29/11/2026.
import { expect, test } from '@playwright/test'
import { resolve } from 'node:path'
import { LIVE, SKIP_REASON, expectNoCspViolations, login, open, reloadUntil, shot } from './helpers'

const RECORD = process.env.DXOS_APP_C_RECORD ?? ''
const SCAN_PDF = process.env.DXOS_APP_C_PDF ?? resolve(__dirname, '../../../demo/van-ban-den/cong-van-den-scan.pdf')
const APP_C = '/apps/van-ban-den/'
const HASH = `#/ho-so/${RECORD}`
const PII_FOUND = 'Phát hiện 2 dữ liệu cá nhân (CCCD 1, SĐT 1)'
const LINK = process.env.DXOS_APP_C_LINK ?? ''
const BAD_LINK = process.env.DXOS_APP_C_BAD_LINK ?? ''
const EXTERNAL_LINK = process.env.DXOS_APP_C_EXTERNAL_LINK ?? ''
const NHAN = 'Phòng Hành chính - Tổng hợp'

test.skip(!LIVE, SKIP_REASON)
test.skip(!RECORD, 'đặt DXOS_APP_C_RECORD=<mã hồ sơ do dxos-tro-ly tiep-nhan tạo>')

let trichYeu = ''
let soDen = ''
let verifyUrl = ''

test.describe.serial('App C: văn bản đến do trợ lý AI soạn, người quyết', () => {
  test.afterAll(() => { expectNoCspViolations() })

  test('van_thu1 thấy đề xuất của AI, kết quả OCR và dò PII, dòng đời ghi trợ lý AI', async ({ browser }) => {
    const page = await login(browser, 'van_thu1', APP_C)
    const row = page.locator(`tbody tr:has(a[href$="${HASH}"])`)
    await expect(row).toHaveCount(1)
    await expect(row.locator('.dx-ai')).toHaveText('Đề xuất của trợ lý AI')
    await shot(page, 'app-c-1-danh-sach')

    await row.locator(`a[href$="${HASH}"]`).click()
    await expect(page.locator('.dx-ai-note')).toContainText('Đề xuất của trợ lý AI, chưa được người xác nhận.')
    await expect(page.getByRole('button', { name: 'Trình lãnh đạo' })).toBeDisabled()
    trichYeu = await page.getByLabel('Trích yếu nội dung').inputValue()
    expect(trichYeu.length).toBeGreaterThan(10)
    // Số đến là khóa duy nhất của sổ: hai hồ sơ từ cùng bản scan có thể trùng trích yếu.
    soDen = ((await page.getByRole('heading', { level: 1 }).textContent()) ?? '').replace('Văn bản đến', '').trim()
    expect(soDen).toMatch(/^\d+\/VBĐ$/)
    await expect(page.getByLabel('Số, ký hiệu văn bản')).toHaveValue('125/UBND-VP')
    await expect(page.locator('.dx-files')).toContainText(PII_FOUND)
    await expect(page.locator('.dx-files')).toContainText('Bản scan: chữ được nhận dạng tự động (OCR)')

    await page.locator('details.dx-lineage > summary').click()
    const steps = page.locator('ol.dx-lineage-list > li')
    await expect(steps.filter({ hasText: 'Tạo bản ghi' }).first()).toContainText('trợ lý AI "dxos-agent-tiep-nhan"')
    await expect(page.locator('ol.dx-lineage-list > li[data-agent]').first()).toBeVisible()
    await shot(page, 'app-c-2-de-xuat-ai')
  })

  test('van_thu1 ghi phân phối, kiểm liên kết đối soát, lưu xác nhận, trình, rồi xác nhận đã rà dữ liệu cá nhân', async ({ browser }) => {
    const page = await login(browser, 'van_thu1', APP_C, HASH)
    await expect(page.getByLabel('Trích yếu nội dung')).toHaveValue(trichYeu)
    await page.getByLabel('Đơn vị hoặc người nhận').fill(NHAN)
    await page.getByLabel('Hạn giải quyết').fill('2026-12-05')
    if (BAD_LINK) await page.getByLabel('Liên kết đối soát của nơi gửi').fill(BAD_LINK)
    await page.getByRole('button', { name: 'Lưu', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: 'Đề xuất của trợ lý AI đã được người xác nhận' })).toBeVisible()
    await expect(page.locator('.dx-ai-note')).toHaveCount(0)
    if (BAD_LINK) {
      await expect(page.locator('.dx-incoming')).toContainText('Không khớp')
      await shot(page, 'app-c-3a-khong-khop')
    }
    if (EXTERNAL_LINK) {
      const host = new URL(EXTERNAL_LINK).host
      await page.getByLabel('Liên kết đối soát của nơi gửi').fill(EXTERNAL_LINK)
      await page.getByRole('button', { name: 'Lưu', exact: true }).click()
      const box = page.locator('.dx-incoming')
      await expect(box).toContainText(host)
      await expect(box.locator('a')).toHaveAttribute('href', EXTERNAL_LINK)
      await shot(page, 'app-c-3c-may-chu-khac')
      const [other] = await Promise.all([page.context().waitForEvent('page'), box.locator('a').click()])
      await other.waitForLoadState()
      expect(new URL(other.url()).host).toBe(host)
      await reloadUntil(other, async () => {
        await expect(other.getByTestId('verdict')).toHaveText('Chưa tự kiểm trên trình duyệt', { timeout: 5_000 })
      })
      await other.setInputFiles('#file-input', SCAN_PDF)
      await expect(other.getByText('Khớp: tệp này đúng là tệp đã được niêm phong.')).toBeVisible()
      await shot(other, 'app-c-3d-doi-soat-may-chu-khac')
      await other.close()
    }
    if (LINK) {
      await page.getByLabel('Liên kết đối soát của nơi gửi').fill(LINK)
      await page.getByRole('button', { name: 'Lưu', exact: true }).click()
      await expect(page.locator('.dx-incoming[data-tone="ok"]')).toContainText('Khớp: tệp nhận được đúng là tệp nơi gửi đã niêm phong')
      await shot(page, 'app-c-3b-khop')
    }

    await page.getByRole('button', { name: 'Trình lãnh đạo' }).click()
    await expect(page.getByRole('status').filter({ hasText: 'Đã trình lãnh đạo.' })).toBeVisible()
    // Nút "đã rà" chỉ có khi quy trình đang chạy (PiiPanel), và điều kiện pii_reviewed nằm ở bước chỉ đạo.
    await expect(page.locator('.dx-pii-files')).toContainText(`Tệp 1: ${PII_FOUND}`)
    await page.getByRole('button', { name: 'Xác nhận đã rà dữ liệu cá nhân' }).click()
    await expect(page.getByText('Đã ghi nhận xác nhận rà dữ liệu cá nhân.')).toBeVisible()
    await shot(page, 'app-c-3-da-trinh')
  })

  test('giam_doc1 đồng ý vào sổ; văn bản được niêm phong', async ({ browser }) => {
    const page = await login(browser, 'giam_doc1', APP_C, '#/chi-dao')
    const item = page.locator('ul.dx-tasks > li').filter({ hasText: trichYeu })
    await expect(item).toHaveCount(1)
    await expect(item).toContainText(`Giao: ${NHAN}`)
    await expect(item).toContainText('Hạn: 05/12/2026')
    await shot(page, 'app-c-4-chi-dao')
    await item.getByRole('button', { name: 'Đồng ý vào sổ' }).click()
    await expect(item).toHaveCount(0)

    await page.goto(APP_C + HASH)
    await reloadUntil(page, async () => {
      await expect(page.locator('.dx-verify-link')).toBeVisible({ timeout: 3_000 })
    })
    verifyUrl = (await page.locator('.dx-verify-link').getAttribute('href')) ?? ''
    expect(verifyUrl).toMatch(/\/apps\/verify\/#[A-Z2-7]{26}$/)
    await page.locator('details.dx-lineage > summary').click()
    await expect(page.locator('ol.dx-lineage-list > li').filter({ hasText: 'Niêm phong' }).last()).toContainText('mục sổ cái số')
    await shot(page, 'app-c-5-niem-phong')

    await page.goto(APP_C + '#/so-den')
    const line = page.locator('table.dx-register tbody tr').filter({ has: page.locator('td', { hasText: new RegExp(`^${soDen}$`) }) })
    await expect(line).toHaveCount(1)
    await expect(line).toContainText(trichYeu)
    await expect(line).toContainText(NHAN)
    await shot(page, 'app-c-5b-so-den')
  })

  test('người ngoài mở trang đối soát, chọn bản scan và thấy "Hợp lệ"', async ({ browser }) => {
    const page = await open(browser, verifyUrl)
    await reloadUntil(page, async () => {
      await expect(page.getByTestId('verdict')).toHaveText('Chưa tự kiểm trên trình duyệt', { timeout: 3_000 })
    })
    await page.setInputFiles('#file-input', SCAN_PDF)
    await expect(page.getByText('Khớp: tệp này đúng là tệp đã được niêm phong.')).toBeVisible()
    await expect(page.getByTestId('verdict')).toHaveText(
      /^Hợp lệ — (đã đối chiếu repo neo|chưa neo công khai|chưa đối chiếu repo neo)$/)
    await shot(page, 'app-c-6-doi-soat')
  })
})
