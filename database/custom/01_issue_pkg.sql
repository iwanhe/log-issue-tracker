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
end apx_lit_issue_pkg;
/

create or replace package body apx_lit_issue_pkg as

   g_import_mode boolean := false;

   function package_version return varchar2
   is
   begin
      -- Version History:
      -- 01.00.00 2026-12-01 Tim PANDAWA  Initial Version
      return '01.00.00';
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
before insert on apx_lit_issue_notes
for each row
follows apx_lit_issue_notes_trg
begin
   -- REQ-4.12: pencatat default = user APEX yang login
   :new.note_by := nvl(:new.note_by, apx_lit_sec_pkg.app_user);
end;
/
