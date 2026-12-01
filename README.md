# Log & Issue Tracker (LIT)

Aplikasi Oracle APEX pengganti workbook `TimeSheet__Log_Issue.xlsx`: log issue testing/UAT, log tracker KCSI, dan progres development per form dalam satu aplikasi. Dibangun dengan template [pandawa-apexlang](https://github.com/iwanhe/pandawa-apexlang).

Tersedia dalam dua edisi dari spesifikasi yang sama (`app.yaml`) dan objek database yang sama (`database/install.sql`):

| Edisi | Untuk APEX | File | Status |
| --- | --- | --- | --- |
| APEXlang | 26.2 | `apex/lit/` (zip: `dist/lit-apexlang.zip`) | Dibuat oleh generator; `apex validate` belum dijalankan (butuh CI / instance 26.x) |
| Export SQL klasik | **23.2** dan **24.2** | `legacy/dist/f2610_lit_apex23_2.sql` | Import bersih dan semua halaman ter-render di APEX 23.2.6 (XTDPORTAL); 24.2 belum diuji |

Rancangan: [`docs/01-blueprint.md`](docs/01-blueprint.md) · [`docs/02-frs.md`](docs/02-frs.md) · bukti uji: [`docs/04-acceptance.md`](docs/04-acceptance.md)

## Isi repository

| Path | Isi |
| --- | --- |
| `app.yaml` | Spesifikasi aplikasi (sumber kedua edisi) |
| `database/install.sql` | Install gabungan: tabel, core security/numbering, trigger, view, custom, seed dummy |
| `database/custom/` | `01_issue_pkg.sql` (nomor ISS, aturan tanggal tutup, validasi), `02_views.sql` (rekap & aging) |
| `database/seed/01_demo_data.sql` | Data dummy proyek DEMO |
| `database/migration/` | Script impor data nyata dari Excel: **tidak di-commit** (repo publik); buat lokal dengan `scripts/excel_to_sql.py` |
| `database/admin/create_users.sql` | User demo + role |
| `apex/lit/` | Source APEXlang 26.2 (generated) |
| `legacy/` | Generator export APEX 23.2/24.2, hasil export, `install_app.sql` |
| `scripts/excel_to_sql.py` | Buat ulang script impor bila Excel diperbarui |
| `database/upgrade/` | Upgrade instalasi yang sudah berjalan (mis. 1.0 → 1.1 diskusi) |
| `tests/db/test_*.sql` | Test PL/SQL: aturan issue (21), security (9), diskusi (14) |
| `tests/e2e/` | Playwright (smoke, role, fitur LIT) |

## Instalasi APEX 23.2 / 24.2

Login SQLcl/SQL*Plus sebagai schema parsing workspace tujuan:

```sql
@database/install.sql                         -- objek APX_LIT_* (sekali per schema)
@legacy/install_app.sql <WORKSPACE> <APP_ID> <SCHEMA>
                                              -- contoh: @legacy/install_app.sql XTD 2610 XTD
@database/admin/create_users.sql              -- opsional: role user (isi c_password di salinan)
@database/migration/01_import_excel.sql       -- opsional: data dari Excel (buat dulu, lihat Regenerate)
```

Atau lewat App Builder → Import → `legacy/dist/f2610_lit_apex23_2.sql` (pilih workspace, schema, dan **Auto Assign** application ID). Export dari APEX 23.2 dapat di-import ke 24.2: APEX meng-upgrade metadata saat import.

## Instalasi APEX 26.2 (APEXlang)

1. SQL Workshop → SQL Scripts → `database/install.sql`.
2. App Builder → Import → `dist/lit-apexlang.zip` (zip berisi `application.apx` di root).

## Role & akses

| Role | Master Data | Issue & Catatan | Progres Development | Users & Roles |
| --- | --- | --- | --- | --- |
| ADMIN | ✓ | ✓ | ✓ | ✓ |
| PM | ✓ | ✓ | ✓ | |
| DEVELOPER | lihat | ✓ | ✓ | |
| TESTER | lihat | ✓ | lihat | |

**Bootstrap:** selama tabel `APX_LIT_USER_ROLES` belum berisi ADMIN, semua user workspace dianggap ADMIN. Daftarkan ADMIN pertama segera setelah instalasi:

```sql
insert into apx_lit_user_roles (username, role_code) values ('<USERNAME_APEX>', 'ADMIN');
commit;
```

## Halaman

| No | Halaman | Pola |
| --- | --- | --- |
| 100 | Home: 4 KPI + chart status + chart issue terbuka per modul | Dashboard |
| 200–221 | Proyek, Modul, Anggota Tim | List + form |
| 300/301 | Progres Development (timesheet) | IR + modal |
| 310/311 | Issue | 26.2: faceted search · 23.2/24.2: Interactive Report |
| 312 | Detail Issue: header + **diskusi bergaya chat** (23.2/24.2) | Master-detail |
| 320/321 | Catatan Issue | List + modal (dibuka dari 312) |
| 400 / 410 | Rekap Issue per Modul / Aging Issue Terbuka | IR read-only |
| 500/501 | Users & Roles | Admin |

## Diskusi issue (edisi 23.2/24.2, versi 1.1)

Halaman **Detail Issue (312)** menampilkan catatan issue sebagai percakapan (template UT *Comments*, gaya chat):

- ketik pesan di kotak bawah, klik **Kirim** atau tekan **Ctrl+Enter**: tersimpan dan tampil tanpa reload;
- diskusi diperbarui otomatis tiap 20 detik (atur di `app.yaml` → `ISSUE_NOTES.chat.refresh_seconds`);
- pesan sendiri berwarna berbeda; ikon hapus muncul hanya untuk pesan sendiri ≤ 15 menit (ADMIN: semua pesan non-sistem);
- perubahan status issue otomatis menjadi pesan **Sistem** (tidak bisa dihapus);
- daftar Issue (310) punya kolom **Diskusi** (jumlah pesan).

Upgrade instalasi 1.0 yang sudah berjalan: `@database/upgrade/2026-12-01_diskusi.sql`, lalu import ulang `legacy/dist/f2610_lit_apex23_2.sql` (Replace). Edisi 26.2 belum memuat tampilan chat (catatan tetap sebagai daftar).

## Aturan bisnis utama

- Nomor issue otomatis `ISS-YYYY-NNNN` (core `apx_lit_doc_pkg`), tidak bisa diubah.
- Status: `OPEN` → `NEED_FIXING` → `RETEST` → `CLOSED`. Tanggal tutup diisi otomatis saat CLOSED dan dikosongkan bila issue dibuka kembali.
- Due on / tanggal tutup tidak boleh sebelum tanggal log; modul harus milik proyek issue.
- Pemetaan status Excel: Testing *Done* → CLOSED, *Testing Mode* → RETEST, *Need Fixing by Tech* → NEED_FIXING, kosong → OPEN; KCSI *Open/Closed* → OPEN/CLOSED.

## Regenerate

```bash
scripts/generate.sh                     # DDL + APEXlang 26.2 + traceability
python3 legacy/gen_legacy.py            # export 23.2/24.2 (lihat legacy/README.md)
python3 scripts/excel_to_sql.py <file.xlsx> database/migration/01_import_excel.sql
```

## Known issues

- Impor Excel: sebagian tanggal di lembar KCSI tertukar hari/bulan. Script memilih tafsiran yang paling dekat dengan tanggal tak-ambigu terdekat. Baris tanpa tanggal log diisi tanggal baris sebelumnya dan ditandai di Remarks.
- Lembar KCSI tidak punya kolom Modul, jadi issue hasil impor dari lembar itu masuk "(Tanpa Modul)" di rekap sampai modulnya diisi.
- Edisi 23.2/24.2 memakai Interactive Report untuk daftar Issue (bukan faceted search), dan header Detail Issue memakai Value Attribute Pairs.
