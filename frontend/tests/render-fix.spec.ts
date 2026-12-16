import { expect, test } from '@playwright/test';

const route = process.env.RENDER_FIX_ROUTE || '/teambuilder';
const widths = [320, 390, 575, 576, 760, 761, 1024, 1440];

for (const theme of ['facetLight', 'facetDark']) {
  for (const width of widths) {
    test(`${theme} / ${width}px`, async ({ page }, testInfo) => {
      await page.setViewportSize({ width, height: 900 });
      await page.addInitScript((id) => localStorage.setItem('themeType', id), theme);
      const response = await page.goto(route, { waitUntil: 'domcontentloaded' });
      expect(response?.ok()).toBeTruthy();
      const header = page.locator('.facet-workspace-topbar');
      const toggle = header.getByTestId('navigation-toggle');
      await expect(header).toHaveCount(1);
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      await expect(toggle).toBeVisible();
      if (width < 576) await expect(toggle).toHaveAttribute('aria-expanded', 'false');
      const selectors = header.locator('.k-universe-select, .k-world-select');
      await expect(selectors).toHaveCount(2);
      for (const select of await selectors.all()) {
        await expect(select).toBeVisible();
        const box = await select.boundingBox();
        expect(box).not.toBeNull();
        expect(box!.x).toBeGreaterThanOrEqual(-1);
        expect(box!.x + box!.width).toBeLessThanOrEqual(width + 1);
      }
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(2);
      await page.screenshot({ path: testInfo.outputPath('before-toggle.png'), animations: 'disabled' });
      const universe = header.locator('.k-universe-select').getByRole('combobox');
      await universe.focus();
      await universe.press('ArrowDown');
      await expect(universe).toHaveAttribute('aria-expanded', 'true');
      await universe.press('Escape');
      await expect(universe).toHaveAttribute('aria-expanded', 'false');
      await toggle.focus();
      await expect(toggle).toBeFocused();
      const initial = await toggle.getAttribute('aria-expanded');
      expect(['true', 'false']).toContain(initial);
      await toggle.press('Enter');
      await expect(toggle).toHaveAttribute('aria-expanded', initial === 'true' ? 'false' : 'true');
      if (width < 576) {
        await expect(page.getByRole('dialog')).toBeVisible();
        await page.keyboard.press('Escape');
      } else {
        await toggle.press('Space');
      }
      await expect(toggle).toHaveAttribute('aria-expanded', initial!);
      await page.screenshot({ path: testInfo.outputPath('restored.png'), animations: 'disabled' });
    });
  }
}
