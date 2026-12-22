import { test, expect } from "@playwright/test";

async function login(page) {
  await page.route("https://accounts.google.com/**", async (route) => {
    const url = new URL(route.request().url());
    const redirectUri = url.searchParams.get("redirect_uri");
    const state = url.searchParams.get("state");
    await route.fulfill({
      status: 302,
      headers: {
        location: `${redirectUri}?code=e2e-test-code&state=${encodeURIComponent(state)}`,
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: /Masuk dengan Akun Google/ }).click();
  await expect(
    page.getByRole("heading", { name: "Dashboard", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".metric").first()).toContainText("5");
}

test("dashboard, filtering, review persistence, audit, export and placeholders", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await login(page);
  await page.screenshot({
    path: "/tmp/priora-dashboard-desktop.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Kelola usulan" }).click();
  await expect(page.getByRole("button", { name: /Impor/ })).toHaveCount(0);
  await page.getByRole("button", { name: "Non Fisik", exact: true }).click();
  await expect(page.locator(".count-pill").first()).toHaveText("1");
  await page.getByLabel("Cari usulan", { exact: true }).fill("3075775");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("link", { name: "Buka usulan 3075775" }).click();
  await expect(
    page.getByRole("heading", { name: "Informasi usulan" }),
  ).toBeVisible();
  await page
    .getByLabel("Kelengkapan informasi")
    .selectOption("Perlu dilengkapi");
  await page
    .getByLabel("Catatan verifikasi")
    .fill("Jumlah peserta perlu dikonfirmasi kepada kelurahan.");
  await page
    .getByLabel("Alasan perubahan")
    .fill("Pemeriksaan awal daftar calon peserta.");
  await page.getByRole("button", { name: "Simpan verifikasi" }).click();
  await expect(page.getByLabel("Kelengkapan informasi")).toHaveValue(
    "Perlu dilengkapi",
  );
  await expect(page.getByText("Semua perubahan tersimpan")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Catatan verifikasi")).toHaveValue(
    "Jumlah peserta perlu dikonfirmasi kepada kelurahan.",
  );
  await page.getByRole("button", { name: /Riwayat/ }).click();
  await expect(
    page.getByText("Pemeriksaan awal daftar calon peserta.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Kembali ke daftar usulan" }).click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Ekspor CSV" }).click();
  expect((await downloadPromise).suggestedFilename()).toBe(
    "priora-musrenbang-2027.csv",
  );
  await page.getByRole("link", { name: "Pendapatan", exact: true }).click();
  await expect(page.getByText("TAHAP PENGEMBANGAN BERIKUTNYA")).toBeVisible();
  expect(errors).toEqual([]);
});

test("mobile layout, navigation, and filtered empty state", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await login(page);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "/tmp/priora-dashboard-mobile.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Buka navigasi" }).click();
  await page.getByRole("link", { name: "Musrenbang", exact: true }).click();
  await page
    .getByLabel("Cari usulan", { exact: true })
    .fill("no-such-proposal-12345");
  await expect(
    page.getByRole("heading", { name: "Tidak ada usulan ditemukan" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.getByRole("button", { name: "Reset filter", exact: true }).click();
  await expect(page.locator("tbody tr")).toHaveCount(5);
});

test("detail form on phone and landscape with reduced motion", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page);
  await page.getByRole("link", { name: "Kelola usulan" }).click();
  await expect(page.getByRole("button", { name: /Impor/ })).toHaveCount(0);
  await page.getByLabel("Cari usulan", { exact: true }).fill("2981451");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("link", { name: "Buka usulan 2981451" }).click();
  await expect(
    page.getByRole("heading", { name: "Verifikasi usulan", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "/tmp/priora-detail-mobile.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 812, height: 375 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.getByLabel("Alasan perubahan").fill("Perubahan belum disimpan");
  page.once("dialog", (dialog) => dialog.dismiss());
  await page.getByRole("link", { name: "Kembali ke daftar usulan" }).click();
  await expect(page.getByLabel("Alasan perubahan")).toHaveValue(
    "Perubahan belum disimpan",
  );
});

test("admin manages criteria and Musrenbang uses saved weights", async ({
  page,
}) => {
  await login(page);
  await page.getByRole("link", { name: "Kriteria", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Kriteria prioritas" }),
  ).toBeVisible();
  const first = page.locator(".criterion-card").first();
  await first.getByLabel("Nama kriteria").fill("Urgensi kondisi");
  await first.getByLabel("Bobot (%)").fill("20");
  await expect(page.locator(".weight-status")).toContainText("Tambahkan 10%");
  await expect(
    page.getByRole("button", { name: "Simpan kriteria", exact: true }),
  ).toBeDisabled();
  await page.getByRole("button", { name: "Tambah kriteria" }).click();
  const last = page.locator(".criterion-card").last();
  await last.getByLabel("Nama kriteria").fill("Kesiapan pelaksanaan");
  await last.getByLabel("Bobot (%)").fill("10");
  await last
    .getByLabel("Panduan penilaian")
    .fill("Bukti kesiapan lokasi dan pelaksana.");
  await page
    .getByLabel("Alasan perubahan")
    .fill("Penambahan kriteria kesiapan pelaksanaan.");
  await expect(page.locator(".weight-status")).toHaveText(
    "Total bobot sudah 100%.",
  );
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: "/tmp/priora-criteria-desktop.png",
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Simpan kriteria", exact: true })
    .click();
  await expect(
    page.getByText("Penambahan kriteria kesiapan pelaksanaan.", {
      exact: true,
    }),
  ).toBeVisible();
  await page.reload();
  await expect(page.locator(".criterion-card")).toHaveCount(6);
  await expect(
    page.locator(".criterion-card").first().getByLabel("Bobot (%)"),
  ).toHaveValue("20");
  await expect(
    page.locator(".criterion-card").last().getByLabel("Nama kriteria"),
  ).toHaveValue("Kesiapan pelaksanaan");
  await page.setViewportSize({ width: 375, height: 812 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await expect
    .poll(async () => {
      const box = await page.locator(".sidebar").boundingBox();
      return box.x + box.width;
    })
    .toBeLessThanOrEqual(1);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: "/tmp/priora-criteria-mobile.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Buka navigasi" }).click();
  await page.getByRole("link", { name: "Musrenbang", exact: true }).click();
  await page.getByLabel("Cari usulan", { exact: true }).fill("2981451");
  await page.getByRole("link", { name: "Buka usulan 2981451" }).click();
  await expect(page.locator(".score-field")).toHaveCount(6);
  await expect(page.locator(".score-field").first()).toContainText(
    "Urgensi kondisi",
  );
  await expect(page.locator(".score-field").first()).toContainText("Bobot 20%");
  await expect(page.locator(".score-field").last()).toContainText(
    "Bukti kesiapan lokasi dan pelaksana.",
  );
});
