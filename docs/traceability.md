# Traceability requirement (GENERATED)

Dibuat oleh generator dari `docs/02-frs.md`, `app.yaml` (field `req:`), `database/custom/`, `apex-custom/`, dan `tests/`. Jangan edit manual; jalankan `scripts/generate.sh`.

Ringkasan: 31 requirement. OK: 26, Belum diuji: 2, Belum direalisasi: 3.

Status: **OK** = ada realisasi dan test; **Belum diuji** = ada realisasi tanpa test; **Belum direalisasi** = belum dirujuk di spec/custom; **Tidak di FRS** = ID dirujuk tapi tidak didefinisikan di FRS.

| REQ | Requirement | app.yaml | Halaman | Realisasi lain | Test | Status |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-3.1 | Sistem harus hanya mengizinkan user dengan minimal satu role membuka halaman aplikasi. | `app` | - | - | `tests/db/test_security.sql`<br>`tests/e2e/tests/roles.spec.ts`<br>`tests/e2e/tests/smoke.spec.ts` | OK |
| REQ-3.2 | Sistem harus hanya mengizinkan role PM dan ADMIN membuat dan mengubah Proyek, Modul, dan Anggota Tim. | `entities.PROJECTS`<br>`entities.MODULES`<br>`entities.MEMBERS` | 200, 201, 210, 211, 220, 221 | - | `tests/db/test_security.sql`<br>`tests/e2e/tests/roles.spec.ts` | OK |
| REQ-3.3 | Sistem harus hanya mengizinkan role TESTER, DEVELOPER, PM, dan ADMIN membuat dan mengubah Issue dan Catatan Issue. | `entities.ISSUES`<br>`entities.ISSUE_NOTES` | 310, 311, 312, 320, 321 | - | `tests/db/test_security.sql`<br>`tests/e2e/tests/roles.spec.ts` | OK |
| REQ-3.4 | Sistem harus hanya mengizinkan role DEVELOPER, PM, dan ADMIN membuat dan mengubah Progres Development. | `entities.DEV_TASKS` | 300, 301 | - | `tests/db/test_security.sql`<br>`tests/e2e/tests/roles.spec.ts` | OK |
| REQ-3.5 | Sistem harus hanya mengizinkan ADMIN mengelola user dan role. | `app` | - | - | `tests/db/test_security.sql` | OK |
| REQ-4.1 | Sistem harus menyimpan Proyek dengan kode unik dan Anggota Tim dengan nama unik. | `entities.PROJECTS`<br>`entities.MEMBERS` | 200, 201, 220, 221 | - | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.2 | Sistem harus hanya menampilkan Proyek, Modul, dan Anggota Tim yang aktif di pilihan (LOV). | `entities.PROJECTS`<br>`entities.MODULES`<br>`entities.MEMBERS` | 200, 201, 210, 211, 220, 221 | - | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.3 | Sistem harus menyimpan progres development per form dengan status development dan status testing dari daftar baku. | `entities.DEV_TASKS` | 300, 301 | - | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.4 | Jika tanggal selesai development lebih awal dari tanggal mulai, maka sistem harus menolak penyimpanan. | `entities.DEV_TASKS.validations.END_DEV_AFTER_START` | 301 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.5 | Ketika issue disimpan pertama kali tanpa nomor, sistem harus membuat nomor `ISS-<tahun tanggal log>-<urut 4 digit>`. | `entities.ISSUES.columns.ISSUE_NO` | 310, 311 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.6 | Ketika status issue diubah menjadi CLOSED dan tanggal tutup kosong, sistem harus mengisi tanggal tutup dengan hari ini. | `entities.ISSUES.columns.STATUS` | 310, 311 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.7 | Ketika status issue diubah dari CLOSED ke status lain, sistem harus mengosongkan tanggal tutup. | `entities.ISSUES.columns.STATUS` | 310, 311 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.8 | Jika due on atau tanggal tutup lebih awal dari tanggal log, maka sistem harus menolak penyimpanan. | `entities.ISSUES.validations.DUE_DATE_AFTER_LOG`<br>`entities.ISSUES.validations.CLOSE_DATE_AFTER_LOG` | 311 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql`<br>`tests/e2e/tests/features.spec.ts` | OK |
| REQ-4.9 | Jika modul yang dipilih bukan milik proyek issue, maka sistem harus menolak penyimpanan. | `entities.ISSUES.validations.MODULE_IN_PROJECT` | 311 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.10 | Sistem harus menyediakan daftar issue yang dapat difilter menurut status, prioritas, environment, proyek, modul, dan PIC. | `entities.ISSUES` | 310, 311, 312 | - | `tests/e2e/tests/features.spec.ts` | OK |
| REQ-4.11 | Sistem harus menampilkan header issue dan seluruh catatannya pada satu halaman Detail Issue. | `entities.ISSUES`<br>`entities.ISSUE_NOTES` | 310, 311, 312, 320, 321 | - | `tests/db/test_issue_rules.sql`<br>`tests/e2e/tests/features.spec.ts` | OK |
| REQ-4.12 | Ketika catatan disimpan tanpa pencatat, sistem harus mengisi pencatat dengan user APEX yang login. | `entities.ISSUE_NOTES.columns.NOTE_BY` | 320, 321 | `database/custom/01_issue_pkg.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-4.13 | Sistem harus menampilkan catatan issue sebagai diskusi bergaya chat (pengirim, waktu, isi) di halaman Detail Issue, dengan kotak ketik untuk mengirim pesan tanpa membuka dialog. | `entities.ISSUE_NOTES` | 320, 321 | `database/custom/01_issue_pkg.sql`<br>`database/custom/02_views.sql` | `tests/db/test_chat.sql` | OK |
| REQ-4.14 | Selama halaman Detail Issue terbuka, sistem harus memperbarui diskusi secara berkala sehingga pesan dari user lain tampil tanpa reload halaman. | - | - | - | - | Belum direalisasi |
| REQ-4.15 | Ketika status issue dibuat atau berubah, sistem harus menambahkan pesan sistem ke diskusi issue tersebut. | `entities.ISSUE_NOTES.columns.NOTE_TYPE` | 320, 321 | `database/custom/01_issue_pkg.sql` | `tests/db/test_chat.sql` | OK |
| REQ-4.16 | Jika user mengubah atau menghapus pesan milik orang lain, pesan sistem, atau pesan yang berumur lebih dari 15 menit, maka sistem harus menolak (kecuali ADMIN untuk pesan non-sistem). | - | - | `database/custom/01_issue_pkg.sql`<br>`database/custom/02_views.sql` | `tests/db/test_chat.sql` | OK |
| REQ-4.17 | Sistem harus menampilkan jumlah pesan diskusi per issue di daftar Issue. | - | - | - | `tests/db/test_chat.sql` | Belum direalisasi |
| REQ-5.1 | Sistem harus menampilkan rekap jumlah issue per proyek dan modul menurut status, termasuk jumlah P0 terbuka dan rata-rata hari penyelesaian. | `reports.rekap-issue-per-modul` | 400 | `database/custom/02_views.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-5.2 | Sistem harus menampilkan daftar issue yang belum CLOSED beserta umur (hari sejak tanggal log) dan penanda lewat target. | `reports.aging-issue-terbuka` | 410 | `database/custom/02_views.sql` | `tests/db/test_issue_rules.sql` | OK |
| REQ-5.3 | Sistem harus menampilkan di Home jumlah issue terbuka, P0 terbuka, perlu fixing, dan issue ditutup 30 hari terakhir, serta grafik komposisi status dan issue terbuka per modul. | `dashboard.kpis.Issue Terbuka`<br>`dashboard.kpis.P0 Terbuka`<br>`dashboard.kpis.Perlu Fixing`<br>`dashboard.kpis.Ditutup 30 Hari`<br>`dashboard.charts.Issue per Status`<br>`dashboard.charts.Issue Terbuka per Modul` | 100 | - | `tests/db/test_issue_rules.sql` | OK |
| REQ-6.1 | Sistem harus menyediakan script impor data dari `TimeSheet__Log_Issue.xlsx` (lembar Log Issue Testing dan Log Issue - KCSI) dengan pemetaan status BR-05. | - | - | `database/custom/01_issue_pkg.sql` | `tests/db/test_chat.sql`<br>`tests/db/test_issue_rules.sql` | OK |
| REQ-7.1 | Sistem harus tersedia sebagai aplikasi APEXlang untuk APEX 26.2. | `app` | - | - | - | Belum diuji |
| REQ-7.2 | Sistem harus tersedia sebagai export SQL yang dapat di-import ke APEX 23.2 dan APEX 24.2 dengan objek database yang sama. | - | - | - | - | Belum direalisasi |
| REQ-7.3 | Sistem harus menampilkan semua halaman dengan alias dan authorization scheme. | `app` | - | - | - | Belum diuji |
| REQ-7.4 | Selama aplikasi dibuka di layar HP, sistem harus menjaga side menu tetap terbuka setelah dibuka user (edisi 26.2). | `app` | - | - | `tests/e2e/tests/nav-menu.spec.ts` | OK |
| REQ-7.5 | Sistem harus membuka semua halaman tanpa error ORA-, error JavaScript, atau terlempar ke login. | `app` | - | - | `tests/e2e/tests/smoke.spec.ts` | OK |
