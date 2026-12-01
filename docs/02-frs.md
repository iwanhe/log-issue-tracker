# FRS – Log & Issue Tracker (lingkup MVP)

Referensi: `docs/01-blueprint.md`. Dokumen ini adalah sumber `app.yaml`. Penelusuran REQ-ID ada di [`traceability.md`](traceability.md) (GENERATED).

## 1. Lingkup

| Termasuk MVP | Di luar MVP (fase berikutnya) |
| --- | --- |
| Master Proyek, Modul, Anggota Tim | Notifikasi email ke PIC |
| Issue (gabungan Log Issue Testing + Log Tracker KCSI) | Lampiran file (BLOB) |
| Catatan tindak lanjut per issue | SLA otomatis per prioritas |
| Progres development (timesheet per form) | Integrasi Jira |
| Dashboard, rekap per modul, aging issue | |
| Import data dari `TimeSheet__Log_Issue.xlsx` | |

## 2. Aplikasi

| Atribut | Nilai |
| --- | --- |
| Kode aplikasi (prefix `APX_<KODE>_`) | LIT |
| Alias APEX | LIT |
| Nama | Log & Issue Tracker |

## 3. Role & akses

| Role | Deskripsi | Area yang boleh diubah |
| --- | --- | --- |
| ADMIN | Administrator | Semua + Users & Roles |
| PM | Project Lead / PIC proyek | Master data, Issue, Catatan, Progres |
| DEVELOPER | Developer Tim PANDAWA / vendor | Issue, Catatan, Progres |
| TESTER | Tester / key user | Issue, Catatan |

| Skema | Role |
| --- | --- |
| master-data | PM |
| issue-entry | TESTER, DEVELOPER, PM |
| dev-progress | DEVELOPER, PM |

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-3.1 | Sistem harus hanya mengizinkan user dengan minimal satu role membuka halaman aplikasi. | MUST |
| REQ-3.2 | Sistem harus hanya mengizinkan role PM dan ADMIN membuat dan mengubah Proyek, Modul, dan Anggota Tim. | MUST |
| REQ-3.3 | Sistem harus hanya mengizinkan role TESTER, DEVELOPER, PM, dan ADMIN membuat dan mengubah Issue dan Catatan Issue. | MUST |
| REQ-3.4 | Sistem harus hanya mengizinkan role DEVELOPER, PM, dan ADMIN membuat dan mengubah Progres Development. | MUST |
| REQ-3.5 | Sistem harus hanya mengizinkan ADMIN mengelola user dan role. | MUST |

## 4. Entitas

### 4.1 PROJECTS – Proyek

Halaman 200/201, `ir` / drawer, akses form `master-data`.

| Kolom | Tipe | Wajib | Unik | Keterangan |
| --- | --- | --- | --- | --- |
| PROJECT_CODE | code(20) | ya | ya | mis. CPX |
| PROJECT_NAME | text(150) | ya | | |
| COMPANY | code(20) | | | Entitas/anak usaha (KDK, NTI, …) |
| START_DATE | date | | | |
| DESCRIPTION | textarea | | | |
| ACTIVE_YN | yn | | | default Y |

### 4.2 MODULES – Modul

Halaman 210/211, `ir` / drawer, akses `master-data`.

| Kolom | Tipe | Wajib | Keterangan |
| --- | --- | --- | --- |
| PROJECT_ID | ref PROJECTS | ya | |
| MODULE_NAME | text(100) | ya | PPIC, Logistik, Produksi, Quality, Master |
| ACTIVE_YN | yn | | |

### 4.3 MEMBERS – Anggota Tim

Halaman 220/221, `ir` / drawer, akses `master-data`.

| Kolom | Tipe | Wajib | Unik | Keterangan |
| --- | --- | --- | --- | --- |
| MEMBER_NAME | text(100) | ya | ya | Nama tampilan (Raised By / PIC) |
| MEMBER_ROLE | enum | ya | | TESTER, DEVELOPER, PM, USER |
| COMPANY | code(20) | | | |
| EMAIL | text, semantic email | | | |
| APEX_USERNAME | code(100) | | | Akun APEX bila ada |
| ACTIVE_YN | yn | | | |

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-4.1 | Sistem harus menyimpan Proyek dengan kode unik dan Anggota Tim dengan nama unik. | MUST |
| REQ-4.2 | Sistem harus hanya menampilkan Proyek, Modul, dan Anggota Tim yang aktif di pilihan (LOV). | MUST |

### 4.4 DEV_TASKS – Progres Development (Timesheet Progress)

Halaman 300/301, `ir` / modal, akses `dev-progress`.

| Kolom | Tipe | Wajib | Keterangan |
| --- | --- | --- | --- |
| PROJECT_ID | ref PROJECTS | ya | |
| MODULE_ID | ref MODULES (cascade proyek) | ya | |
| FORM_FUNCTION | text(200) | ya | "Form Module" |
| DESCRIPTION | textarea(2000) | | |
| DEVELOPER_ID | ref MEMBERS | | |
| START_DEV, END_DEV | date | | |
| DEV_STATUS | enum | ya | NOT_STARTED, IN_DEVELOPMENT, BUGS_FIXING, TESTING, SIT, UAT, READY_GOLIVE |
| TESTING_DATE | date | | |
| TESTING_STATUS | enum | ya | NOT_STARTED, TESTING_MODE, NEED_FIXING, DONE |

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-4.3 | Sistem harus menyimpan progres development per form dengan status development dan status testing dari daftar baku. | MUST |
| REQ-4.4 | Jika tanggal selesai development lebih awal dari tanggal mulai, maka sistem harus menolak penyimpanan. | MUST |

### 4.5 ISSUES – Issue

Halaman 310/311, list `faceted-report`, form modal, master-detail 312, akses `issue-entry`.

| Kolom | Tipe | Wajib | Keterangan |
| --- | --- | --- | --- |
| ISSUE_NO | code(20) | (otomatis) | `ISS-YYYY-NNNN`, tampil saja |
| SOURCE | enum | ya | TESTING (Testing/UAT), KCSI (Log Tracker KCSI) |
| PROJECT_ID | ref PROJECTS | ya | |
| MODULE_ID | ref MODULES (cascade proyek) | | |
| FORM_FUNCTION | text(300) | ya | Module/Form/Functionality |
| TITLE | text(200) | ya | Ringkasan satu baris |
| DETAIL_LOG | textarea(4000) | ya | "Log Issue" / "Detail Log" |
| ACTUAL_RESULT | textarea(4000) | | "Result Testing" |
| EXPECTED_RESULT | textarea(4000) | | "Result Should Be" |
| PRIORITY | enum | ya | P0 Critical, P1 High, P2 Normal |
| ENVIRONMENT | enum | ya | DEV, STAGING, PROD |
| STATUS | enum | ya | OPEN, NEED_FIXING, RETEST, CLOSED |
| RAISED_BY_ID, ASSIGNED_TO_ID | ref MEMBERS | | Pelapor / PIC |
| LOG_DATE | date | ya | default hari ini ("Testing Date"/"Log date") |
| START_DATE, DUE_DATE, CLOSE_DATE | date | | |
| EVIDENCE_URL | text, semantic url | | Screenshot/Video link |
| REMARKS | textarea(2000) | | |
| SOLUTION | textarea(4000) | | Root cause & solusi |

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-4.5 | Ketika issue disimpan pertama kali tanpa nomor, sistem harus membuat nomor `ISS-<tahun tanggal log>-<urut 4 digit>`. | MUST |
| REQ-4.6 | Ketika status issue diubah menjadi CLOSED dan tanggal tutup kosong, sistem harus mengisi tanggal tutup dengan hari ini. | MUST |
| REQ-4.7 | Ketika status issue diubah dari CLOSED ke status lain, sistem harus mengosongkan tanggal tutup. | MUST |
| REQ-4.8 | Jika due on atau tanggal tutup lebih awal dari tanggal log, maka sistem harus menolak penyimpanan. | MUST |
| REQ-4.9 | Jika modul yang dipilih bukan milik proyek issue, maka sistem harus menolak penyimpanan. | MUST |
| REQ-4.10 | Sistem harus menyediakan daftar issue yang dapat difilter menurut status, prioritas, environment, proyek, modul, dan PIC. | MUST |

### 4.6 ISSUE_NOTES – Catatan Issue

Detail dari ISSUES (halaman 320/321, tidak di menu; tampil di halaman Detail Issue 312). Catatan boleh ditambah di semua status.

| Kolom | Tipe | Wajib | Keterangan |
| --- | --- | --- | --- |
| ISSUE_ID | ref ISSUES | ya | on delete cascade |
| NOTE_DATE | date | ya | default hari ini |
| NOTE_BY | text(100) | (otomatis) | user APEX yang mencatat |
| NOTE_TEXT | textarea(4000) | ya | |
| NOTE_TYPE | enum | ya | COMMENT (Komentar), SYSTEM (pesan otomatis perubahan status) |

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-4.11 | Sistem harus menampilkan header issue dan seluruh catatannya pada satu halaman Detail Issue. | MUST |
| REQ-4.12 | Ketika catatan disimpan tanpa pencatat, sistem harus mengisi pencatat dengan user APEX yang login. | SHOULD |
| REQ-4.13 | Sistem harus menampilkan catatan issue sebagai diskusi bergaya chat (pengirim, waktu, isi) di halaman Detail Issue, dengan kotak ketik untuk mengirim pesan tanpa membuka dialog. | MUST |
| REQ-4.14 | Selama halaman Detail Issue terbuka, sistem harus memperbarui diskusi secara berkala sehingga pesan dari user lain tampil tanpa reload halaman. | SHOULD |
| REQ-4.15 | Ketika status issue dibuat atau berubah, sistem harus menambahkan pesan sistem ke diskusi issue tersebut. | MUST |
| REQ-4.16 | Jika user mengubah atau menghapus pesan milik orang lain, pesan sistem, atau pesan yang berumur lebih dari 15 menit, maka sistem harus menolak (kecuali ADMIN untuk pesan non-sistem). | MUST |
| REQ-4.17 | Sistem harus menampilkan jumlah pesan diskusi per issue di daftar Issue. | SHOULD |

## 5. Laporan & dashboard

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-5.1 | Sistem harus menampilkan rekap jumlah issue per proyek dan modul menurut status, termasuk jumlah P0 terbuka dan rata-rata hari penyelesaian. | MUST |
| REQ-5.2 | Sistem harus menampilkan daftar issue yang belum CLOSED beserta umur (hari sejak tanggal log) dan penanda lewat target. | MUST |
| REQ-5.3 | Sistem harus menampilkan di Home jumlah issue terbuka, P0 terbuka, perlu fixing, dan issue ditutup 30 hari terakhir, serta grafik komposisi status dan issue terbuka per modul. | MUST |

## 6. Migrasi data

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-6.1 | Sistem harus menyediakan script impor data dari `TimeSheet__Log_Issue.xlsx` (lembar Log Issue Testing dan Log Issue - KCSI) dengan pemetaan status BR-05. | SHOULD |

## 7. Kompatibilitas

| ID | Requirement (EARS) | Prioritas |
| --- | --- | --- |
| REQ-7.1 | Sistem harus tersedia sebagai aplikasi APEXlang untuk APEX 26.2. | MUST |
| REQ-7.2 | Sistem harus tersedia sebagai export SQL yang dapat di-import ke APEX 23.2 dan APEX 24.2 dengan objek database yang sama. | MUST |
| REQ-7.3 | Sistem harus menampilkan semua halaman dengan alias dan authorization scheme. | MUST |
| REQ-7.4 | Selama aplikasi dibuka di layar HP, sistem harus menjaga side menu tetap terbuka setelah dibuka user (edisi 26.2). | SHOULD |
| REQ-7.5 | Sistem harus membuka semua halaman tanpa error ORA-, error JavaScript, atau terlempar ke login. | MUST |
