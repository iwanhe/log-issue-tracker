# Edisi APEX 23.2 / 24.2 (export SQL klasik)

APEXlang (`apex/lit/*.apx`) hanya bisa di-import ke APEX 26.x, dan APEX tidak bisa meng-export ke versi yang lebih lama. Karena itu, edisi untuk instance KCSI yang masih 23.2/24.2 dibuat oleh generator terpisah dari `app.yaml` yang sama. Generator menulis langsung API `wwv_flow_imp` dengan format export APEX 23.2 (`2023.10.31`), yang juga diterima APEX 24.1/24.2 (APEX meng-upgrade metadata saat import).

| File | Isi |
| --- | --- |
| `gen_legacy.py` | Generator: `app.yaml` → `dist/f2610_lit_apex23_2.sql` |
| `base/ut42_23_2.sql` | Universal Theme 42 (template, template option, template component, ikon) dari export asli APEX 23.2.6 |
| `dist/f2610_lit_apex23_2.sql` | **File distribusi**: export resmi dari APEX 23.2.6 setelah import hasil generator (diverifikasi) |
| `dist/f2610_lit_apex23_2_generated.sql` | Hasil generator mentah (sebelum round-trip) |
| `install_app.sql` | Wrapper `apex_application_install` (workspace, ID, schema, offset) |

## Regenerate

```bash
PANDAWA_SKILL_DIR=~/.claude/skills/pandawa-apexlang python3 legacy/gen_legacy.py \
    [app.yaml] [--app-id 2610] [--workspace-id <id>] [--owner <schema>]
```

Setelah regenerate, import ke instance 23.2, lalu export ulang (`apex export -applicationid 2610 -skipExportDate`) agar file distribusi berasal dari APEX sendiri.

## Pemetaan fitur 26.2 → 23.2/24.2

| 26.2 (APEXlang) | 23.2/24.2 |
| --- | --- |
| List faceted-report (Issue) | Interactive Report (filter/kolom/export bawaan IR) |
| KPI Metric Card | Classic report template Badge List (4 kolom) |
| Chart pie/bar | JET chart pie/bar |
| Form drawer/modal | Modal dialog (lebar 600/900) |
| Workspace master-detail | Classic report kiri (4 kolom) + kontainer kanan: Value Attribute Pairs + catatan |
| (khusus 23.2/24.2) `chat:` pada entitas detail | Region *Comments* `t-Comments--chat` (#lit-chat), kotak ketik + Kirim (DA Execute Server-side Code), hapus via AJAX callback `DELETE_NOTE`, auto-refresh & Ctrl+Enter (JS halaman), kolom jumlah pesan di list induk |
| Authorization, LOV, validasi, cascading LOV | Sama (PL/SQL function body, LOV bersama/inline, expression validation) |

## Lessons learned (sudah ditangani generator)

| # | Gejala | Aturan |
| --- | --- | --- |
| L1 | `ORA-00001 WWV_FLOW_TEMPLATES_PK` saat import di instance yang sama dengan app sumber tema | ID tema digeser (`THEME_ID_SHIFT`); untuk instalasi berulang pakai `install_app.sql` (`generate_offset`) |
| L2 | Classic report tampil sebagai teks SQL | `create_report_region` wajib `p_source_type => 'NATIVE_SQL_REPORT'` |
| L3 | Tombol kondisi `EXISTS` gagal parse | Isi kondisi adalah query (`select 1 from ...`), bukan `exists (...)` |
| L4 | "Component cannot be rendered … Column 13" | Region bertumpuk di kolom kanan dibungkus region kontainer (`p_parent_plug_id`) |
| L5 | Value Attribute Pairs - Row hanya menampilkan 2 kolom | Template butuh 1 baris per pasangan (label, nilai): query di-unpivot (`cross apply ... union all`), sort kolom dimatikan |
| L7 | `p_required_role` di `create_page_plug` ditolak | Otorisasi region: `p_plug_required_role` (cek signature: `all_arguments` paket `WWV_FLOW_IMP_PAGE`) |
| L6 | Halaman modal dirender langsung → `APEX.DIALOG.PAGE.ERROR` | Normal: modal hanya dibuka dari halaman induk (tombol Create / link edit) |
