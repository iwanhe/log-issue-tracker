--------------------------------------------------------------------------------
-- Script : 2026-12-01_diskusi.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Upgrade instalasi LIT 1.0 -> 1.1 (diskusi issue, REQ-4.13..4.17).
--          Untuk schema yang sudah menjalankan database/install.sql versi 1.0.
--          Instalasi baru cukup database/install.sql.
-- Pakai  : dari root repo: @database/upgrade/2026-12-01_diskusi.sql
--------------------------------------------------------------------------------
declare
   l_cnt pls_integer;
begin
   select count(*) into l_cnt from user_tab_columns
    where table_name = 'APX_LIT_ISSUE_NOTES' and column_name = 'NOTE_TYPE';
   if l_cnt = 0 then
      execute immediate q'[alter table apx_lit_issue_notes add (
                              note_type varchar2(20) default 'COMMENT' not null
                             ,constraint apx_lit_issue_notes_ck1 check (note_type in ('COMMENT', 'SYSTEM')))]';
   end if;
end;
/

@@../generated/05_views.sql
@@../custom/01_issue_pkg.sql
@@../custom/02_views.sql
