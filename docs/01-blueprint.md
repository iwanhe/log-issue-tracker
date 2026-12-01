# Blueprint Log & Issue Tracker (LIT) – KCSI / Tim PANDAWA

2026-12-01 · Tim PANDAWA (Iwan Herdian) · Versi 1.0

## 1. Ringkasan eksekutif

Log & Issue Tracker (LIT) menggantikan workbook `TimeSheet__Log_Issue.xlsx` yang dipakai Tim PANDAWA untuk memantau progres development per form dan mencatat temuan testing/UAT dari user maupun tim KCSI. Workbook saat ini terdiri dari tiga lembar kerja (Timesheet Progress, Log Issue Testing, Log Issue - KCSI) dan satu lembar Legend berisi daftar pilihan. Masalahnya: dua lembar log memakai kolom dan status yang berbeda, nomor issue berupa angka urut manual, tidak ada riwayat tindak lanjut per issue, dan rekap harus dihitung manual.

LIT menyatukan keduanya dalam satu aplikasi Oracle APEX dengan master proyek, modul, dan anggota tim. Setiap issue mendapat nomor otomatis, status yang seragam, catatan tindak lanjut, serta dashboard dan laporan aging.

Keputusan inti:

- **Satu tabel issue untuk dua sumber log.** Kolom `SOURCE` membedakan *Testing / UAT* (lembar Log Issue Testing) dan *Log Tracker KCSI* (lembar Log Issue - KCSI). Kolom gabungan: hasil aktual, hasil seharusnya, prioritas, environment, solusi, link screenshot.
- **Status seragam:** `OPEN` → `NEED_FIXING` → `RETEST` → `CLOSED`. Pemetaan status Excel ada di §4.3.
- **Form/fungsi tetap teks bebas** (bukan master), karena di Excel nama form ditulis bebas (mis. "[Page 311] Batch Order - Detail"). Modul menjadi master per proyek.
- **Platform:** Oracle APEX 26.2 (APEXlang, sumber utama) + export SQL klasik yang terverifikasi di APEX 23.2 dan 24.2 untuk instance KCSI yang belum 26.x.

## 2. Sasaran bisnis & prinsip desain

| Sasaran | Hasil yang diharapkan |
| --- | --- |
| Satu sumber data issue | Tidak ada lagi dua lembar log dengan format berbeda |
| Akuntabilitas | Setiap issue punya pelapor, PIC, prioritas, target, dan tanggal tutup |
| Visibilitas progres | Dashboard issue terbuka, P0 terbuka, perlu fixing, dan rekap per modul |
| Riwayat tindak lanjut | Catatan per issue (retest, root cause, datafix) tersimpan berurutan |

Prinsip desain: shared core (security, user & role), satu transaksi satu sumber kebenaran, role-based access, MVC (query di view, logic di trigger/package).

### Struktur modular

| Kelompok | Modul |
| --- | --- |
| Master Data | Proyek, Modul, Anggota Tim |
| Tracking | Progres Development (timesheet), Issue, Catatan Issue |
| Laporan | Rekap Issue per Modul, Aging Issue Terbuka, Dashboard |
| Shared services | User & Role (core Pandawa) |

## 3. Proses bisnis utama

### 3.1 Siklus issue

1. **Catat:** Tester/User key atau PM mencatat issue: proyek, modul, form/fungsi, detail log, hasil aktual, hasil seharusnya, prioritas (P0–P2), environment (DEV/STAGING/PROD), link screenshot/video. Nomor `ISS-YYYY-NNNN` dibuat otomatis, status `OPEN`.
2. **Tindak lanjut:** Developer mengubah status ke `NEED_FIXING`, mengisi PIC, start date, target (due on), dan solusi/root cause.
3. **Retest:** Setelah perbaikan dideploy, status `RETEST` (setara "Testing Mode").
4. **Tutup:** Bila lulus retest, status `CLOSED`; tanggal tutup terisi otomatis bila kosong. Issue bisa dibuka kembali (tanggal tutup dikosongkan).
5. **Catatan:** Setiap langkah boleh ditambah catatan di halaman Detail Issue (siapa, kapan, apa).

### 3.2 Progres development (timesheet)

Developer mencatat item pekerjaan per form: deskripsi, start/end development, status development (Not Started → In Development → Bugs Fixing → Testing → SIT → UAT → Ready to Go Live), tanggal dan status testing.

### 3.3 Functional requirements ringkas

| Modul | Fitur utama | Output |
| --- | --- | --- |
| Master | Proyek, modul per proyek, anggota tim | LOV untuk transaksi |
| Issue | Catat, filter (status/prioritas/env/proyek/modul/PIC), detail + catatan | Daftar issue, export CSV/XLSX |
| Progres | Timesheet per form | Daftar progres |
| Laporan | Rekap per modul, aging | IR read-only |

## 4. Kontrol & business rule

### 4.1 Approval

Tidak ada approval. Perubahan status dilakukan langsung oleh role yang berwenang.

### 4.2 Akses berbasis peran

| Role | Master | Issue & Catatan | Progres Development | Admin |
| --- | --- | --- | --- | --- |
| ADMIN | ✓ | ✓ | ✓ | ✓ |
| PM (Project Lead) | ✓ | ✓ | ✓ | |
| DEVELOPER | lihat | ✓ | ✓ | |
| TESTER (Tester / Key User) | lihat | ✓ | lihat | |

### 4.3 Business rules

| No | Rule | Penjelasan |
| --- | --- | --- |
| BR-01 | Nomor issue otomatis | `ISS-<tahun log>-<urut 4 digit>` (core numbering `apx_lit_doc_pkg`), unik, tidak bisa diubah |
| BR-02 | Tanggal tutup | Status `CLOSED` tanpa tanggal tutup → diisi hari ini. Status selain `CLOSED` → tanggal tutup dikosongkan |
| BR-03 | Urutan tanggal | Due on dan tanggal tutup tidak boleh sebelum tanggal log; end development tidak boleh sebelum start |
| BR-04 | Modul sesuai proyek | Modul yang dipilih harus milik proyek issue |
| BR-05 | Pemetaan status Excel | Testing: *Not Started*/kosong → OPEN, *Need Fixing by Tech* → NEED_FIXING, *Testing Mode* → RETEST, *Done* → CLOSED. KCSI: *Open* → OPEN, *Closed* → CLOSED |

### 4.4 Penomoran

| Dokumen | Prefix |
| --- | --- |
| Issue | ISS |

## 5. Keputusan platform

| Komponen | Pilihan | Catatan |
| --- | --- | --- |
| Database | Oracle 19c / 23ai | Objek `APX_LIT_*` tanpa fitur khusus 23ai |
| Aplikasi (utama) | Oracle APEX 26.2 (APEXlang) | Template `pandawa-apexlang` |
| Aplikasi (kompatibel) | Export SQL APEX 23.2 dan 24.2 | Diverifikasi di XTDPORTAL (23.2.6) dan instance 24.2 KCSI |
| Source control & CI | GitHub + Actions | `apex validate`, test DB, E2E Playwright |

## 6. Roadmap & risiko

| Fase | Isi |
| --- | --- |
| 0 MVP | Master, issue + catatan, progres, dashboard, laporan, import data Excel |
| 1 | Notifikasi email ke PIC, lampiran file (BLOB), SLA per prioritas |
| 2 | Integrasi ke Jira/Atlassian bila diperlukan |

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Nama form di Excel tidak seragam | Rekap per form kurang akurat | Rekap utama per modul; form tetap teks bebas |
| Lembar KCSI tidak punya kolom modul | Issue impor tanpa modul | Modul opsional; isi bertahap dari halaman Issue |
| Versi APEX berbeda antar instance | App 26.2 tidak bisa di-import ke 23.2/24.2 | Export SQL terpisah, diverifikasi per versi |

## 7. Keputusan (decision log)

| No | Keputusan | Hasil | Dampak |
| --- | --- | --- | --- |
| D-01 | Gabung dua lembar log | Satu entitas ISSUES + kolom SOURCE | Laporan tunggal |
| D-02 | Form/fungsi teks bebas | Kolom `FORM_FUNCTION` | Import Excel tanpa pembersihan data |
| D-03 | Catatan tindak lanjut sebagai detail | Entitas ISSUE_NOTES + halaman Detail Issue | Riwayat per issue |
| D-04 | Dua jalur rilis APEX | APEXlang 26.2 + export SQL 23.2/24.2 | Halaman list di edisi 23.2/24.2 memakai Interactive Report |
