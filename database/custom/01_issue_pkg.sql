--------------------------------------------------------------------------------
-- Script : 01_issue_pkg.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Business rule Issue & Progres Development (Log & Issue Tracker)
--          - jenis nomor ISS di core numbering (apx_lit_doc_pkg)
--          - package apx_lit_issue_pkg (validasi, mode impor)
--          - trigger rule tambahan (follows trigger generated)
-- Note   : Dijalankan lewat database/install.sql (custom_sql di app.yaml)
--------------------------------------------------------------------------------

-- REQ-4.5: jenis nomor ISS -> ISS-YYYY-NNNN lewat apx_lit_doc_pkg.next_no
merge into apx_lit_doc_types t
using (select 'ISS'            doc_type
             ,'Issue'          doc_name
             ,'ISS'            prefix
             ,'APX_LIT_ISSUES' table_name
             ,'ISSUE_ID'       pk_column
             ,'ISSUE_NO'       number_column
         from dual) s
   on (t.doc_type = s.doc_type)
 when matched then update
         set t.doc_name      = s.doc_name
            ,t.prefix        = s.prefix
            ,t.table_name    = s.table_name
            ,t.pk_column     = s.pk_column
            ,t.number_column = s.number_column
 when not matched then insert (doc_type, doc_name, prefix, table_name, pk_column, number_column)
      values (s.doc_type, s.doc_name, s.prefix, s.table_name, s.pk_column, s.number_column);

commit;

create or replace package apx_lit_issue_pkg as
   /**
    * Versi package (format XX.YY.ZZ).
    * @return versi
    */
   function package_version return varchar2;

   /**
    * Cek modul milik proyek (REQ-4.9). Modul kosong dianggap valid.
    * @param p_module_id   id modul (boleh null)
    * @param p_project_id  id proyek
    * @return 'Y' atau 'N'
    */
   function module_in_project (
      p_module_id  in number
     ,p_project_id in number
   ) return varchar2;

   /**
    * Mode impor data Excel (REQ-6.1): selama TRUE, tanggal tutup tidak
    * didefaultkan ke hari ini sehingga data historis tetap apa adanya.
    * @param p_value  TRUE untuk mengaktifkan
    */
   procedure set_import_mode (
      p_value in boolean
   );

   /**
    * Status mode impor.
    * @return TRUE bila mode impor aktif
    */
   function import_mode return boolean;

   /** Batas waktu (menit) pengirim boleh mengubah/menghapus pesan diskusi (REQ-4.16). */
   k_edit_window_min constant pls_integer := 15;

   /**
    * Kirim pesan diskusi ke issue (REQ-4.13). Dipanggil dari halaman 312 (AJAX).
    * @param p_issue_id  id issue
    * @param p_text      isi pesan (spasi di awal/akhir dibuang)
    * @return note_id pesan baru
    * @throws -20310  pesan kosong
    */
   function post_note (
      p_issue_id in number
     ,p_text     in varchar2
   ) return number;

   /**
    * Hapus pesan diskusi (REQ-4.16). Aturan dicek trigger apx_lit_issue_notes_rule_trg.
    * @param p_note_id  id pesan
    */
   procedure delete_note (
      p_note_id in number
   );

   /**
    * Cek user aktif boleh mengubah/menghapus pesan (REQ-4.16).
    * @param p_note_type   COMMENT | SYSTEM
    * @param p_created_by  pengirim
    * @param p_created_on  waktu kirim
    * @return 'Y' atau 'N'
    */
   function can_modify_yn (
      p_note_type  in varchar2
     ,p_created_by in varchar2
     ,p_created_on in date
   ) return varchar2;

   /**
    * Label status issue untuk pesan sistem.
    * @param p_status  kode status
    * @return label
    */
   function status_label (
      p_status in varchar2
   ) return varchar2;
end apx_lit_issue_pkg;
/

create or replace package body apx_lit_issue_pkg as

   g_import_mode boolean := false;

   function package_version return varchar2
   is
   begin
      -- Version History:
      -- 01.00.00 2026-12-01 Tim PANDAWA  Initial Version
      -- 01.01.00 2026-12-01 Tim PANDAWA  Diskusi issue: post_note, delete_note, can_modify_yn
      return '01.01.00';
   end package_version;

   function module_in_project (
      p_module_id  in number
     ,p_project_id in number
   ) return varchar2
   is
      l_cnt pls_integer;
   begin
      if p_module_id is null then
         return 'Y';
      end if;

      select count(*)
        into l_cnt
        from apx_lit_modules m
       where m.module_id  = p_module_id
         and m.project_id = p_project_id;

      return case when l_cnt > 0 then 'Y' else 'N' end;
   end module_in_project;

   procedure set_import_mode (
      p_value in boolean
   )
   is
   begin
      g_import_mode := nvl(p_value, false);
   end set_import_mode;

   function import_mode return boolean
   is
   begin
      return g_import_mode;
   end import_mode;

   function post_note (
      p_issue_id in number
     ,p_text     in varchar2
   ) return number
   is
      l_id   apx_lit_issue_notes.note_id%type;
      l_text apx_lit_issue_notes.note_text%type := trim(p_text);
   begin
      if l_text is null then
         raise_application_error(-20310, 'Pesan tidak boleh kosong.');
      end if;

      insert into apx_lit_issue_notes (issue_id, note_text, note_type)
      values (p_issue_id, l_text, 'COMMENT')
      returning note_id into l_id;

      return l_id;
   end post_note;

   procedure delete_note (
      p_note_id in number
   )
   is
   begin
      delete from apx_lit_issue_notes
       where note_id = p_note_id;
   end delete_note;

   function can_modify_yn (
      p_note_type  in varchar2
     ,p_created_by in varchar2
     ,p_created_on in date
   ) return varchar2
   is
   begin
      if p_note_type = 'SYSTEM' then
         return 'N';
      elsif apx_lit_sec_pkg.has_role('ADMIN') then
         return 'Y';
      elsif upper(p_created_by) = apx_lit_sec_pkg.app_user
            and p_created_on >= sysdate - k_edit_window_min / 1440 then
         return 'Y';
      end if;
      return 'N';
   end can_modify_yn;

   function status_label (
      p_status in varchar2
   ) return varchar2
   is
   begin
      return case p_status
                when 'OPEN'        then 'Open'
                when 'NEED_FIXING' then 'Need Fixing by Tech'
                when 'RETEST'      then 'Retest (Testing Mode)'
                when 'CLOSED'      then 'Closed'
                else p_status
             end;
   end status_label;

end apx_lit_issue_pkg;
/

create or replace trigger apx_lit_issues_rule_trg
before insert or update on apx_lit_issues
for each row
follows apx_lit_issues_trg
begin
   -- REQ-4.5: nomor issue otomatis, tidak berubah setelah dibuat
   if inserting and :new.issue_no is null then
      :new.issue_no := apx_lit_doc_pkg.next_no('ISS', :new.log_date);
   elsif updating and :old.issue_no is not null then
      :new.issue_no := :old.issue_no;
   end if;

   -- REQ-4.6 / REQ-4.7: tanggal tutup mengikuti status
   if :new.status = 'CLOSED' then
      if :new.close_date is null and not apx_lit_issue_pkg.import_mode then
         :new.close_date := trunc(sysdate);
      end if;
   else
      :new.close_date := null;
   end if;

   -- REQ-4.8: urutan tanggal
   if :new.due_date < :new.log_date then
      raise_application_error(-20301, 'Target (Due On) tidak boleh sebelum tanggal log.');
   end if;
   if :new.close_date < :new.log_date then
      raise_application_error(-20302, 'Tanggal tutup tidak boleh sebelum tanggal log.');
   end if;

   -- REQ-4.9: modul harus milik proyek
   if apx_lit_issue_pkg.module_in_project(:new.module_id, :new.project_id) = 'N' then
      raise_application_error(-20303, 'Modul tidak termasuk proyek yang dipilih.');
   end if;
end;
/

create or replace trigger apx_lit_dev_tasks_rule_trg
before insert or update on apx_lit_dev_tasks
for each row
follows apx_lit_dev_tasks_trg
begin
   -- REQ-4.4: selesai development tidak boleh sebelum mulai
   if :new.end_dev < :new.start_dev then
      raise_application_error(-20304, 'Tanggal selesai development tidak boleh sebelum tanggal mulai.');
   end if;
   if apx_lit_issue_pkg.module_in_project(:new.module_id, :new.project_id) = 'N' then
      raise_application_error(-20303, 'Modul tidak termasuk proyek yang dipilih.');
   end if;
end;
/

create or replace trigger apx_lit_issue_notes_rule_trg
before insert or update or delete on apx_lit_issue_notes
for each row
follows apx_lit_issue_notes_trg
declare
   l_dummy    pls_integer;
   e_mutating exception;
   pragma exception_init(e_mutating, -4091);
begin
   if inserting then
      -- REQ-4.12: pencatat default = user APEX yang login
      :new.note_by    := nvl(:new.note_by, apx_lit_sec_pkg.app_user);
      :new.note_type  := nvl(:new.note_type, 'COMMENT');
      :new.note_date  := nvl(:new.note_date, trunc(sysdate));
      -- trigger generated berhenti lebih awal bila dipanggil dari trigger issue (mutating):
      -- pastikan kolom audit tetap terisi (dipakai sebagai waktu pesan diskusi)
      :new.created_by := nvl(:new.created_by, apx_lit_sec_pkg.app_user);
      :new.created_on := nvl(:new.created_on, sysdate);
      :new.updated_by := nvl(:new.updated_by, :new.created_by);
      :new.updated_on := nvl(:new.updated_on, :new.created_on);
      return;
   end if;

   -- delete cascade dari apx_lit_issues: tabel induk sedang berubah -> izinkan
   if deleting then
      begin
         select 1 into l_dummy from apx_lit_issues where issue_id = :old.issue_id;
      exception
         when e_mutating then
            return;
         when no_data_found then
            return;
      end;
   end if;

   -- REQ-4.16: pesan sistem tidak bisa diubah; pesan lain hanya oleh pengirim dalam batas waktu (atau ADMIN)
   if :old.note_type = 'SYSTEM' then
      raise_application_error(-20311, 'Pesan sistem tidak dapat diubah atau dihapus.');
   end if;
   if apx_lit_issue_pkg.can_modify_yn(:old.note_type, :old.created_by, :old.created_on) = 'N' then
      raise_application_error(-20312, 'Pesan hanya dapat diubah/dihapus oleh pengirimnya dalam '
                                      || apx_lit_issue_pkg.k_edit_window_min || ' menit setelah dikirim.');
   end if;
   if updating then
      :new.note_type := :old.note_type;
      :new.created_by := :old.created_by;
      :new.created_on := :old.created_on;
   end if;
end;
/

create or replace trigger apx_lit_issues_note_trg
after insert or update of status on apx_lit_issues
for each row
begin
   -- REQ-4.15: pesan sistem saat issue dibuat atau status berubah (tidak saat impor data)
   if apx_lit_issue_pkg.import_mode then
      return;
   end if;
   if inserting then
      insert into apx_lit_issue_notes (issue_id, note_text, note_type)
      values (:new.issue_id
             ,'Issue dibuat dengan status ' || apx_lit_issue_pkg.status_label(:new.status) || '.'
             ,'SYSTEM');
   elsif nvl(:old.status, '-') <> nvl(:new.status, '-') then
      insert into apx_lit_issue_notes (issue_id, note_text, note_type)
      values (:new.issue_id
             ,'Status diubah: ' || apx_lit_issue_pkg.status_label(:old.status)
              || ' -> ' || apx_lit_issue_pkg.status_label(:new.status) || '.'
             ,'SYSTEM');
   end if;
end;
/
