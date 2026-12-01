--------------------------------------------------------------------------------
-- Script : test_issue_rules.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Test business rule Issue, Catatan, Progres Development, master, dan
--          view laporan LIT. Setiap assert menyebut REQ-ID FRS (traceability).
-- Jalankan setelah install.sql (lihat tests/db/run.sh). Raise error bila gagal.
-- Semua perubahan di-rollback di akhir.
--------------------------------------------------------------------------------
declare
   l_proj   number;
   l_proj2  number;
   l_mod    number;
   l_mod2   number;
   l_issue  apx_lit_issues%rowtype;
   l_id     number;
   l_note   apx_lit_issue_notes%rowtype;
   l_cnt    number;

   procedure assert_true (
      p_ok  in boolean
     ,p_msg in varchar2
   )
   is
   begin
      if not nvl(p_ok, false) then
         raise_application_error(-20900, 'TEST GAGAL: ' || p_msg);
      end if;
      dbms_output.put_line('  ok  ' || p_msg);
   end assert_true;

   function expect_error (
      p_block in varchar2
     ,p_code  in number
   ) return boolean
   is
   begin
      execute immediate p_block;
      return false;
   exception
      when others then
         if sqlcode <> p_code then
            dbms_output.put_line('  (error lain: ' || sqlerrm || ')');
         end if;
         return sqlcode = p_code;
   end expect_error;
begin
   savepoint t0;

   insert into apx_lit_projects (project_code, project_name) values ('TST1', 'Test 1') returning project_id into l_proj;
   insert into apx_lit_projects (project_code, project_name) values ('TST2', 'Test 2') returning project_id into l_proj2;
   insert into apx_lit_modules (project_id, module_name) values (l_proj, 'PPIC') returning module_id into l_mod;
   insert into apx_lit_modules (project_id, module_name) values (l_proj2, 'QC') returning module_id into l_mod2;

   -- master
   assert_true(expect_error('insert into apx_lit_projects (project_code, project_name) values (''TST1'', ''dup'')', -1)
              ,'REQ-4.1 kode proyek unik');
   insert into apx_lit_members (member_name, member_role) values ('Test Member', 'TESTER');
   assert_true(expect_error('insert into apx_lit_members (member_name, member_role) values (''Test Member'', ''PM'')', -1)
              ,'REQ-4.1 nama anggota tim unik');
   update apx_lit_modules set active_yn = 'N' where module_id = l_mod2;
   select count(*) into l_cnt from apx_lit_modules where module_id = l_mod2 and active_yn = 'Y';
   assert_true(l_cnt = 0, 'REQ-4.2 modul nonaktif tersaring (active_yn = N)');
   update apx_lit_modules set active_yn = 'Y' where module_id = l_mod2;

   -- REQ-4.5 nomor otomatis
   insert into apx_lit_issues (project_id, module_id, form_function, title, detail_log, log_date)
   values (l_proj, l_mod, 'Form Uji', 'Judul uji', 'Detail uji', date '2026-03-10')
   returning issue_id into l_id;
   select * into l_issue from apx_lit_issues where issue_id = l_id;
   assert_true(regexp_like(l_issue.issue_no, '^ISS-2026-[0-9]{4}$'), 'REQ-4.5 nomor issue ISS-YYYY-NNNN (' || l_issue.issue_no || ')');
   assert_true(l_issue.status = 'OPEN' and l_issue.close_date is null, 'REQ-4.5 issue baru berstatus OPEN tanpa tanggal tutup');
   update apx_lit_issues set issue_no = 'ISS-X' where issue_id = l_id;
   select * into l_issue from apx_lit_issues where issue_id = l_id;
   assert_true(l_issue.issue_no like 'ISS-2026-%', 'REQ-4.5 nomor issue tidak bisa diubah');

   -- REQ-4.6 / 4.7 tanggal tutup
   update apx_lit_issues set status = 'CLOSED' where issue_id = l_id;
   select * into l_issue from apx_lit_issues where issue_id = l_id;
   assert_true(l_issue.close_date = trunc(sysdate), 'REQ-4.6 CLOSED tanpa tanggal tutup -> hari ini');
   update apx_lit_issues set status = 'RETEST' where issue_id = l_id;
   select * into l_issue from apx_lit_issues where issue_id = l_id;
   assert_true(l_issue.close_date is null, 'REQ-4.7 dibuka kembali -> tanggal tutup dikosongkan');

   -- REQ-4.8 urutan tanggal
   assert_true(expect_error('update apx_lit_issues set due_date = date ''2026-03-01'' where issue_id = ' || l_id, -20301)
              ,'REQ-4.8 due on sebelum tanggal log ditolak');
   assert_true(expect_error('update apx_lit_issues set status = ''CLOSED'', close_date = date ''2026-03-01'' where issue_id = ' || l_id, -20302)
              ,'REQ-4.8 tanggal tutup sebelum tanggal log ditolak');

   -- REQ-4.9 modul milik proyek
   assert_true(expect_error('update apx_lit_issues set module_id = ' || l_mod2 || ' where issue_id = ' || l_id, -20303)
              ,'REQ-4.9 modul proyek lain ditolak');
   assert_true(apx_lit_issue_pkg.module_in_project(l_mod2, l_proj) = 'N'
               and apx_lit_issue_pkg.module_in_project(l_mod, l_proj) = 'Y'
               and apx_lit_issue_pkg.module_in_project(null, l_proj) = 'Y', 'REQ-4.9 fungsi module_in_project');

   -- REQ-6.1 mode impor: tanggal tutup historis tidak didefaultkan
   apx_lit_issue_pkg.set_import_mode(true);
   insert into apx_lit_issues (project_id, form_function, title, detail_log, status, log_date)
   values (l_proj, 'Form Impor', 'Impor', 'Detail impor', 'CLOSED', date '2026-03-10')
   returning issue_id into l_id;
   apx_lit_issue_pkg.set_import_mode(false);
   select * into l_issue from apx_lit_issues where issue_id = l_id;
   assert_true(l_issue.close_date is null, 'REQ-6.1 mode impor mempertahankan tanggal tutup kosong');

   -- REQ-4.12 pencatat catatan default user
   insert into apx_lit_issue_notes (issue_id, note_text) values (l_id, 'catatan uji') returning note_id into l_cnt;
   select * into l_note from apx_lit_issue_notes where note_id = l_cnt;
   assert_true(l_note.note_by = apx_lit_sec_pkg.app_user and l_note.note_date = trunc(sysdate)
              ,'REQ-4.12 pencatat dan tanggal catatan terisi otomatis');
   -- trigger induk (generated) membaca status issue: issue tidak ada -> no_data_found (sqlcode +100)
   assert_true(expect_error('insert into apx_lit_issue_notes (issue_id, note_text) values (-1, ''x'')', 100)
              ,'REQ-4.11 catatan wajib terhubung ke issue');

   -- REQ-4.3 / 4.4 progres development
   assert_true(expect_error('insert into apx_lit_dev_tasks (project_id, module_id, form_function, dev_status, testing_status) '
                            || 'values (' || l_proj || ', ' || l_mod || ', ''F'', ''LAINNYA'', ''DONE'')', -2290)
              ,'REQ-4.3 status development hanya dari daftar baku');
   assert_true(expect_error('insert into apx_lit_dev_tasks (project_id, module_id, form_function, start_dev, end_dev) '
                            || 'values (' || l_proj || ', ' || l_mod || ', ''F'', date ''2026-05-10'', date ''2026-05-01'')', -20304)
              ,'REQ-4.4 selesai development sebelum mulai ditolak');

   -- REQ-5.1 / 5.2 view laporan
   insert into apx_lit_issues (project_id, module_id, form_function, title, detail_log, priority, log_date)
   values (l_proj, l_mod, 'Form P0', 'P0 terbuka', 'Detail', 'P0', trunc(sysdate) - 5);
   select count(*) into l_cnt from apx_lit_issue_summary_v
    where project_code = 'TST1' and module_name = 'PPIC' and total_issues = 2 and p0_open_cnt = 1 and retest_cnt = 1;
   assert_true(l_cnt = 1, 'REQ-5.1 rekap per modul menghitung total, retest, dan P0 terbuka');
   select count(*) into l_cnt from apx_lit_issue_aging_v where project_code = 'TST1' and title = 'P0 terbuka' and age_days = 5;
   assert_true(l_cnt = 1, 'REQ-5.2 aging menghitung umur issue terbuka');
   select count(*) into l_cnt from apx_lit_issue_aging_v where project_code = 'TST1' and status = 'CLOSED';
   assert_true(l_cnt = 0, 'REQ-5.2 aging tidak memuat issue CLOSED');

   -- REQ-5.3 KPI dashboard terbaca
   select count(*) into l_cnt from apx_lit_dash_kpi_v;
   assert_true(l_cnt = 4, 'REQ-5.3 empat KPI dashboard');

   rollback to t0;
   dbms_output.put_line('test_issue_rules: LULUS');
end;
/
