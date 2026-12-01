--------------------------------------------------------------------------------
-- Script : 01_demo_data.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Data dummy sandbox Log & Issue Tracker (idempotent: hanya bila kosong)
-- Note   : Data nyata dari Excel ada di database/migration/ (opsional)
--------------------------------------------------------------------------------

declare
   l_cnt     pls_integer;
   l_proj    number;
   l_mod_ppic number;
   l_mod_qc  number;
   l_tester  number;
   l_dev     number;
   l_issue   number;
begin
   select count(*) into l_cnt from apx_lit_projects where project_code = 'DEMO';
   if l_cnt > 0 then
      return;
   end if;

   insert into apx_lit_projects (project_code, project_name, company, start_date, description)
   values ('DEMO', 'Demo Manufacturing Execution', 'KCSI', date '2026-05-01', 'Proyek dummy untuk sandbox')
   returning project_id into l_proj;

   insert into apx_lit_modules (project_id, module_name) values (l_proj, 'PPIC') returning module_id into l_mod_ppic;
   insert into apx_lit_modules (project_id, module_name) values (l_proj, 'Quality') returning module_id into l_mod_qc;
   insert into apx_lit_modules (project_id, module_name) values (l_proj, 'Master');

   insert into apx_lit_members (member_name, member_role, company) values ('Demo Tester', 'TESTER', 'KCSI') returning member_id into l_tester;
   insert into apx_lit_members (member_name, member_role, company) values ('Demo Developer', 'DEVELOPER', 'KCSI') returning member_id into l_dev;

   insert into apx_lit_dev_tasks (project_id, module_id, form_function, description, developer_id, start_dev, end_dev, dev_status, testing_status)
   values (l_proj, l_mod_ppic, 'Upload Jadwal Produksi', 'Form upload jadwal produksi dengan format Excel', l_dev, date '2026-05-01', date '2026-05-10', 'UAT', 'TESTING_MODE');

   insert into apx_lit_issues (source, project_id, module_id, form_function, title, detail_log, actual_result, expected_result
                              ,priority, environment, status, raised_by_id, assigned_to_id, log_date, due_date)
   values ('TESTING', l_proj, l_mod_ppic, 'Upload Jadwal Produksi', 'Tidak ada validasi saat SAVE'
          ,'Tidak ada validasi saat SAVE', 'Data tersimpan tanpa validasi apa pun', 'Validasi bila field wajib kosong'
          ,'P1', 'DEV', 'NEED_FIXING', l_tester, l_dev, date '2026-11-20', date '2026-12-05')
   returning issue_id into l_issue;

   insert into apx_lit_issue_notes (issue_id, note_date, note_by, note_text)
   values (l_issue, date '2026-11-21', 'DEMO', 'Dikonfirmasi developer, validasi required akan ditambahkan.');

   insert into apx_lit_issues (source, project_id, module_id, form_function, title, detail_log
                              ,priority, environment, status, raised_by_id, log_date)
   values ('KCSI', l_proj, l_mod_qc, '[Page 410] Quality - Sample List', 'Filter sample list tidak reset'
          ,'Setelah ganti production line, filter sample list masih memakai nilai lama.'
          ,'P0', 'STAGING', 'OPEN', l_tester, date '2026-11-25');

   insert into apx_lit_issues (source, project_id, module_id, form_function, title, detail_log
                              ,priority, environment, status, raised_by_id, assigned_to_id, log_date, close_date, solution)
   values ('TESTING', l_proj, l_mod_ppic, 'Form Create Batch', 'Lot number belum tergenerate'
          ,'Lot number belum auto tergenerate saat create batch', 'P0', 'DEV', 'CLOSED', l_tester, l_dev
          ,date '2026-11-10', date '2026-11-15', 'Lot number dibuat saat create batch dengan format YYYYMMDDXX.');

   commit;
end;
/
