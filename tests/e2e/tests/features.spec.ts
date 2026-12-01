import { expect, Frame, Page, test, TestInfo } from '@playwright/test';
import { collectDiagnostics, dumpControls, dumpTriggers, login, openDialog, pageUrl, waitApex } from './helpers';
import { APP_ALIAS } from './pages';

/**
 * Test fungsional aplikasi LIT (Log & Issue Tracker), login sebagai akun E2E (role TESTER).
 * Test tidak menyimpan data: submit sengaja dibuat gagal oleh validasi yang sedang diuji.
 * Bila validasi rusak, data uji bisa tersimpan dengan judul berawalan "E2E" (hapus manual).
 */
test.describe('fitur LIT', () => {
  test.skip(APP_ALIAS !== 'LIT', 'Khusus aplikasi LIT');
  test.skip(({ isMobile }) => isMobile, 'Cukup di desktop');

  async function open(page: Page, alias: string, no: number) {
    await page.goto(pageUrl(page.url(), alias, no));
    await waitApex(page);
  }

  async function openIssueForm(page: Page): Promise<Frame> {
    await open(page, 'issues', 310);
    const frame = await openDialog(page, 'issue', { createOnly: true });
    if (!frame) await dumpTriggers(page, 'form Issue');
    expect(frame, 'dialog form Issue tidak terbuka dari tombol Create di halaman 310').not.toBeNull();
    return frame!;
  }

  async function run(page: Page, testInfo: TestInfo, body: () => Promise<void>) {
    const diag = collectDiagnostics(page);
    try {
      await body();
    } catch (err) {
      await dumpControls(page, testInfo.title);
      for (const f of page.frames().filter((fr) => fr !== page.mainFrame() && /\/ords\//.test(fr.url()))) {
        await dumpControls(f, `${testInfo.title} [dialog]`);
      }
      throw err;
    } finally {
      await diag.attach(testInfo, testInfo.status !== testInfo.expectedStatus);
    }
  }

  test.beforeEach(async ({ page }) => {
    await login(page);
  });

  test('REQ-4.8 target (due on) sebelum tanggal log ditolak', async ({ page }, testInfo) => {
    await run(page, testInfo, async () => {
      const form = await openIssueForm(page);
      await expect(form.locator('#P311_PROJECT_ID')).toBeAttached();
      await form.evaluate(() => {
        const apex = (window as any).apex;
        const sel = document.querySelector('#P311_PROJECT_ID') as HTMLSelectElement;
        const first = Array.from(sel.options).find((o) => o.value);
        apex.item('P311_PROJECT_ID').setValue(first?.value);
        apex.item('P311_FORM_FUNCTION').setValue('E2E');
        apex.item('P311_TITLE').setValue('E2E validasi tanggal (tidak boleh tersimpan)');
        apex.item('P311_DETAIL_LOG').setValue('E2E');
        apex.item('P311_LOG_DATE').setValue('10-JAN-2026');
        apex.item('P311_DUE_DATE').setValue('01-JAN-2026');
      });
      await form.getByRole('button', { name: 'Create', exact: true }).click();
      await form.waitForLoadState('load');
      await expect(form.getByText('Target (Due On) tidak boleh sebelum tanggal log').first()).toBeVisible();
    });
  });

  test('REQ-4.10 daftar issue bisa disaring per status, prioritas, dan environment', async ({ page }, testInfo) => {
    await run(page, testInfo, async () => {
      await open(page, 'issues', 310);
      await expect(page.getByText('Status', { exact: true }).first()).toBeVisible();
      await expect(page.getByText('Prioritas', { exact: true }).first()).toBeVisible();
      await expect(page.getByText('Environment', { exact: true }).first()).toBeVisible();
      await expect(page.getByRole('option', { name: /^(Open|Need Fixing|Closed)/ }).first()).toBeVisible();
    });
  });

  test('REQ-4.11 header issue dan catatan tampil di satu halaman Detail Issue', async ({ page }, testInfo) => {
    await run(page, testInfo, async () => {
      await open(page, 'issue-detail', 312);
      const rows = page.locator('.t-Region', { hasText: 'Daftar Issue' }).first().locator('table.t-Report-report tbody tr');
      await expect(rows.first()).toBeVisible();
      await rows.first().locator('a').first().click();
      await waitApex(page);
      await expect(page.getByRole('heading', { name: 'Catatan Issue' })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Tambah', exact: true })).toBeVisible();
    });
  });
});
