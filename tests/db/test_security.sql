--------------------------------------------------------------------------------
-- Script : test_security.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Test skema otorisasi LIT (ekspresi sama dengan authorization scheme
--          di edisi 26.2 dan 23.2/24.2). Semua perubahan di-rollback.
--------------------------------------------------------------------------------
declare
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

   function master_data return boolean is begin return apx_lit_sec_pkg.has_role('PM'); end;
   function issue_entry return boolean is
   begin
      return apx_lit_sec_pkg.has_role('TESTER') or apx_lit_sec_pkg.has_role('DEVELOPER') or apx_lit_sec_pkg.has_role('PM');
   end;
   function dev_progress return boolean is
   begin
      return apx_lit_sec_pkg.has_role('DEVELOPER') or apx_lit_sec_pkg.has_role('PM');
   end;
begin
   savepoint t0;
   insert into apx_lit_user_roles (username, role_code) values ('T_LIT_ADMIN', 'ADMIN');
   insert into apx_lit_user_roles (username, role_code) values ('T_LIT_PM', 'PM');
   insert into apx_lit_user_roles (username, role_code) values ('T_LIT_DEV', 'DEVELOPER');
   insert into apx_lit_user_roles (username, role_code) values ('T_LIT_TESTER', 'TESTER');

   apx_lit_sec_pkg.set_test_user('T_LIT_NOBODY');
   assert_true(not apx_lit_sec_pkg.has_any_role, 'REQ-3.1 user tanpa role ditolak setelah ADMIN terdaftar');

   apx_lit_sec_pkg.set_test_user('T_LIT_TESTER');
   assert_true(apx_lit_sec_pkg.has_any_role and issue_entry, 'REQ-3.3 TESTER boleh mencatat issue');
   assert_true(not master_data, 'REQ-3.2 TESTER tidak boleh mengubah master data');
   assert_true(not dev_progress, 'REQ-3.4 TESTER tidak boleh mengubah progres development');
   assert_true(not apx_lit_sec_pkg.has_role('ADMIN'), 'REQ-3.5 TESTER bukan ADMIN');

   apx_lit_sec_pkg.set_test_user('T_LIT_DEV');
   assert_true(issue_entry and dev_progress and not master_data, 'REQ-3.4 DEVELOPER: issue + progres, tanpa master');

   apx_lit_sec_pkg.set_test_user('T_LIT_PM');
   assert_true(master_data and issue_entry and dev_progress, 'REQ-3.2 PM: master, issue, progres');
   assert_true(not apx_lit_sec_pkg.has_role('ADMIN'), 'REQ-3.5 PM tidak mengelola user & role');

   apx_lit_sec_pkg.set_test_user('T_LIT_ADMIN');
   assert_true(master_data and issue_entry and dev_progress and apx_lit_sec_pkg.has_role('ADMIN')
              ,'REQ-3.5 ADMIN lolos semua skema');

   apx_lit_sec_pkg.set_test_user(null);
   rollback to t0;
   dbms_output.put_line('test_security: LULUS');
end;
/
