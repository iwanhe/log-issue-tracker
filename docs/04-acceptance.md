# Acceptance – Log & Issue Tracker versi 1.1.0 (diskusi issue)

## Status

| Status | Arti |
| --- | --- |
| **Terbukti** | Ada bukti yang dijalankan terhadap versi ini dan hasilnya lulus |
| **Belum** | Sudah dibuat, tetapi belum dijalankan/diamati untuk versi ini |
| **Terblokir** | Tidak bisa dibuktikan karena hambatan yang disebut |

## Identitas rilis

| Atribut | Nilai |
| --- | --- |
| Tanggal | 2026-12-01 |
| Edisi 26.2 | `dist/lit-apexlang.zip` (generator pandawa-apexlang) |
| Edisi 23.2/24.2 | `legacy/dist/f2610_lit_apex23_2.sql` (export resmi APEX 23.2.6) |
| Lingkungan uji | XTDPORTAL: Oracle DB 19.23, APEX 23.2.6, workspace/schema XTD, app ID 2610 |

## Kriteria

| # | Kriteria | Prioritas | Bukti | Status |
| --- | --- | --- | --- | --- |
| A1 | Output generate sinkron dengan `app.yaml` | MUST | `scripts/generate.sh`: 20 halaman, `check_apx` OK | **Terbukti** |
| A2 | `apex validate` edisi 26.2 lolos | MUST | Butuh instance APEX 26.x / CI GitHub; tidak tersedia di sesi ini | **Belum** |
| A3 | Install + test database | MUST | `database/install.sql` di Oracle 19c: semua objek `APX_LIT_*` VALID; `tests/db/test_issue_rules.sql` 21/21 dan `tests/db/test_security.sql` 9/9 lulus (rollback) | **Terbukti** (19c) |
| A4a | Import edisi 23.2 ke APEX 23.2 tanpa error | MUST | Import file generator ke APEX 23.2.6: 0 error; export ulang oleh APEX 23.2.6 = file distribusi | **Terbukti** |
| A4b | Import edisi 23.2 ke APEX 24.2 | MUST | Dilewati atas keputusan user (tidak ada schema 24.2 yang disetujui untuk uji) | **Belum** |
| A4c | Import edisi 26.2 | MUST | Belum ada instance 26.x | **Belum** |
| A5 | Smoke: semua halaman non-modal ter-render | MUST | Render server-side (`apex_session` + `wwv_flow.show`) halaman 100–500 di 23.2.6: 11/11 tanpa ORA-/error debug; 312 dengan issue terpilih: header, catatan, tombol Edit/Tambah tampil | **Terbukti** (23.2) |
| A5b | SQL region, chart, LOV, validasi, kondisi tombol valid | MUST | `dbms_sql.parse` 24/24 OK dari dictionary app 2610 | **Terbukti** (23.2) |
| A6 | Akses per role | MUST | Halaman: semua punya authorization scheme (dictionary); logika skema: `test_security.sql`; E2E per user belum | **Terbukti** (logika) / **Belum** (E2E) |
| A7 | Simpan/ubah/hapus lewat form modal | MUST | Form native APEX (Form Init/DML); belum dicoba lewat browser | **Belum** |
| A8 | Impor data Excel | SHOULD | `01_import_excel.sql` (salinan tanpa commit) di 23.2.6/19c: 349 issue (Testing 106, KCSI 243), status sesuai BR-05, 0 tanggal tidak valid, lalu rollback | **Terbukti** |
| A9 | Tampilan HP (26.2 nav-fix) | SHOULD | E2E `nav-menu.spec.ts` | **Belum** |
| A11 | Diskusi: DB (REQ-4.13, 4.15, 4.16) | MUST | `database/upgrade/2026-12-01_diskusi.sql` di XTD@XTDPORTAL: 0 objek invalid; `tests/db/test_chat.sql` 14/14 (rollback); test lama tetap lulus | **Terbukti** (19c) |
| A12 | Diskusi: halaman 312 (REQ-4.13, 4.16) | MUST | Import 23.2.6: 0 error. Render 312: region `#lit-chat` template Comments chat, pesan sendiri `is-mine` + ikon hapus, kotak ketik + tombol Kirim; input `<b>` ter-escape (aman XSS) | **Terbukti** (23.2) |
| A13 | Diskusi: hapus via AJAX | MUST | `wwv_flow.ajax` `APPLICATION_PROCESS=DELETE_NOTE` → `{"ok":true}`, pesan terhapus | **Terbukti** (23.2) |
| A14 | Diskusi: auto-refresh, Ctrl+Enter, dialog konfirmasi hapus (JavaScript) (REQ-4.14) | SHOULD | Kode terpasang (DA + JS halaman); perilaku di browser belum diamati | **Belum** |
| A15 | Kolom jumlah diskusi di daftar Issue (REQ-4.17) | SHOULD | Render 310: kolom "Diskusi" tampil | **Terbukti** (23.2) |
| A16 | Diskusi edisi 26.2 | SHOULD | Belum dibuat (catatan tetap daftar + modal) | **Belum** |
| A10 | Traceability tanpa REQ MUST "Belum direalisasi" | MUST | `docs/traceability.md`: REQ-7.2 direalisasi di `legacy/` (tidak dipindai generator); lainnya OK/Belum diuji | **Terbukti** dengan catatan |

## Uji manual / otomatis (sesi ini)

| Tanggal | Penguji | Skenario | Hasil | Catatan |
| --- | --- | --- | --- | --- |
| 2026-12-01 | Claude (SQLcl MCP) | install.sql di XTD@XTDPORTAL | Lulus | 0 error kompilasi |
| 2026-12-01 | Claude | test_issue_rules.sql | 21/21 | REQ-4.1–4.12, 5.1–5.3, 6.1 |
| 2026-12-01 | Claude | test_security.sql | 9/9 | REQ-3.1–3.5 |
| 2026-12-01 | Claude | Import app 2610 (23.2) | 0 error | Setelah perbaikan L1–L5 (`legacy/README.md`) |
| 2026-12-01 | Claude | Render 11 halaman + 312 terpilih | Lulus | KPI: Issue Terbuka 2, P0 Terbuka 1 (data demo) |
| 2026-12-01 | Claude | Impor Excel (rollback) | Lulus | Data tidak ditinggalkan di database |
| 2026-12-01 | Claude | Impor lembar KCSI (permanen, atas permintaan) | 243 issue | Proyek CPX; penanda `[Impor Excel: Log Issue - KCSI ...]` |
| 2026-12-01 | Claude | Upgrade 1.1 diskusi + test_chat | 14/14 | REQ-4.13, 4.15, 4.16 |
| 2026-12-01 | Claude | Import app 1.1 + render 312/310 + AJAX DELETE_NOTE | Lulus | Pesan uji dihapus kembali |

## Batasan diketahui

- Edisi 23.2/24.2: daftar Issue memakai Interactive Report, bukan faceted search.
- Diskusi bukan real-time push: pesan orang lain muncul lewat refresh berkala (default 20 detik).
- REQ-4.14 dan REQ-4.17 direalisasi di `legacy/gen_legacy.py`; generator traceability tidak memindai folder `legacy/`.
- Form modal tidak bisa dirender di luar dialog (perilaku standar APEX). Uji simpan lewat browser masih perlu dilakukan.
- Di XTD@XTDPORTAL belum ada ADMIN terdaftar → mode bootstrap (semua user workspace = ADMIN) sampai ADMIN pertama didaftarkan.

## Keputusan

| No | Keputusan | Oleh |
| --- | --- | --- |
| K-01 | Uji 24.2 dilewati; file 23.2 dipakai untuk 24.2 (APEX mengupgrade saat import) | Iwan, 2026-12-01 |
