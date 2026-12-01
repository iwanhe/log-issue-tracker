--------------------------------------------------------------------------------
-- Script : test_chat.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Test diskusi issue (REQ-4.13, REQ-4.15, REQ-4.16).
--          Semua perubahan di-rollback.
--------------------------------------------------------------------------------
declare
   l_proj  number;
   l_issue number;
   l_note  number;
   l_sys   number;
   l_cnt   number;
   l_chat  apx_lit_issue_chat_v%rowtype;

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
   -- keluar dari mode bootstrap: ADMIN terdaftar, user uji bukan ADMIN
   insert into apx_lit_user_roles (username, role_code) values ('T_CHAT_ADMIN', 'ADMIN');
   insert into apx_lit_user_roles (username, role_code) values ('T_CHAT_A', 'TESTER');
   insert into apx_lit_user_roles (username, role_code) values ('T_CHAT_B', 'DEVELOPER');
   insert into apx_lit_projects (project_code, project_name) values ('TCHAT', 'Test Chat') returning project_id into l_proj;

   apx_lit_sec_pkg.set_test_user('T_CHAT_A');
   insert into apx_lit_issues (project_id, form_function, title, detail_log)
   values (l_proj, 'Form Chat', 'Uji diskusi', 'Detail') returning issue_id into l_issue;

   -- REQ-4.15 pesan sistem saat dibuat & saat status berubah
   select count(*) into l_cnt from apx_lit_issue_notes where issue_id = l_issue and note_type = 'SYSTEM';
   assert_true(l_cnt = 1, 'REQ-4.15 pesan sistem saat issue dibuat');
   update apx_lit_issues set status = 'NEED_FIXING' where issue_id = l_issue;
   update apx_lit_issues set title = 'Uji diskusi (judul diubah)' where issue_id = l_issue;
   select count(*) into l_cnt from apx_lit_issue_notes
    where issue_id = l_issue and note_type = 'SYSTEM' and note_text like 'Status diubah: Open -> Need Fixing%';
   assert_true(l_cnt = 1, 'REQ-4.15 pesan sistem saat status berubah (bukan saat field lain berubah)');
   select max(note_id) into l_sys from apx_lit_issue_notes where issue_id = l_issue and note_type = 'SYSTEM';
   select count(*) into l_cnt from apx_lit_issue_notes where note_id = l_sys and created_on is not null and created_by = 'T_CHAT_A';
   assert_true(l_cnt = 1, 'REQ-4.15 pesan sistem punya waktu dan pengirim (audit terisi walau dari trigger issue)');

   -- REQ-4.13 kirim pesan
   l_note := apx_lit_issue_pkg.post_note(l_issue, '  Halo, sudah dicek?' || chr(10) || 'Baris kedua  ');
   select * into l_chat from apx_lit_issue_chat_v where note_id = l_note;
   assert_true(l_chat.comment_text = 'Halo, sudah dicek?' || chr(10) || 'Baris kedua'
               and l_chat.user_name = 'T_CHAT_A' and l_chat.user_icon = 'TC'
               and l_chat.comment_modifiers like '%is-mine%' and l_chat.actions like '%js-lit-delete-note%'
              ,'REQ-4.13 pesan tersimpan, tampil sebagai milik sendiri dengan tombol hapus');
   assert_true(expect_error('declare n number; begin n := apx_lit_issue_pkg.post_note(' || l_issue || ', ''   ''); end;', -20310)
              ,'REQ-4.13 pesan kosong ditolak');

   -- REQ-4.16 aturan ubah/hapus
   apx_lit_sec_pkg.set_test_user('T_CHAT_B');
   select * into l_chat from apx_lit_issue_chat_v where note_id = l_note;
   assert_true(l_chat.actions is null and nvl(l_chat.comment_modifiers, 'x') not like '%is-mine%'
              ,'REQ-4.16 pesan orang lain tanpa tombol hapus');
   assert_true(expect_error('begin apx_lit_issue_pkg.delete_note(' || l_note || '); end;', -20312)
              ,'REQ-4.16 hapus pesan orang lain ditolak');
   assert_true(expect_error('update apx_lit_issue_notes set note_text = ''x'' where note_id = ' || l_note, -20312)
              ,'REQ-4.16 ubah pesan orang lain ditolak');
   assert_true(expect_error('delete from apx_lit_issue_notes where note_id = ' || l_sys, -20311)
              ,'REQ-4.16 pesan sistem tidak bisa dihapus');

   apx_lit_sec_pkg.set_test_user('T_CHAT_A');
   apx_lit_issue_pkg.delete_note(l_note);
   select count(*) into l_cnt from apx_lit_issue_notes where note_id = l_note;
   assert_true(l_cnt = 0, 'REQ-4.16 pengirim boleh menghapus pesannya dalam 15 menit');

   -- waktu kirim tidak bisa dimundurkan lewat DML (trigger audit), jadi aturan umur diuji di fungsinya
   assert_true(apx_lit_issue_pkg.can_modify_yn('COMMENT', 'T_CHAT_A', sysdate - 16/1440) = 'N'
               and apx_lit_issue_pkg.can_modify_yn('COMMENT', 'T_CHAT_A', sysdate - 14/1440) = 'Y'
              ,'REQ-4.16 pesan berumur > 15 menit tidak bisa diubah/dihapus pengirim');
   l_note := apx_lit_issue_pkg.post_note(l_issue, 'Pesan untuk dihapus admin');
   apx_lit_sec_pkg.set_test_user('T_CHAT_ADMIN');
   apx_lit_issue_pkg.delete_note(l_note);
   select count(*) into l_cnt from apx_lit_issue_notes where note_id = l_note;
   assert_true(l_cnt = 0, 'REQ-4.16 ADMIN boleh menghapus pesan non-sistem');

   -- hapus issue tetap bisa walau ada pesan sistem (delete cascade)
   delete from apx_lit_issues where issue_id = l_issue;
   select count(*) into l_cnt from apx_lit_issue_notes where issue_id = l_issue;
   assert_true(l_cnt = 0, 'REQ-4.16 hapus issue ikut menghapus diskusinya (cascade)');

   -- REQ-6.1 mode impor tidak membuat pesan sistem
   apx_lit_issue_pkg.set_import_mode(true);
   insert into apx_lit_issues (project_id, form_function, title, detail_log)
   values (l_proj, 'Form Impor', 'Impor', 'Detail') returning issue_id into l_issue;
   apx_lit_issue_pkg.set_import_mode(false);
   select count(*) into l_cnt from apx_lit_issue_notes where issue_id = l_issue;
   assert_true(l_cnt = 0, 'REQ-6.1 impor data tidak membuat pesan sistem');

   apx_lit_sec_pkg.set_test_user(null);
   rollback to t0;
   dbms_output.put_line('test_chat: LULUS');
exception
   when others then
      apx_lit_sec_pkg.set_test_user(null);
      apx_lit_issue_pkg.set_import_mode(false);
      rollback to t0;
      raise;
end;
/
