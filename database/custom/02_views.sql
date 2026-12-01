--------------------------------------------------------------------------------
-- Script : 02_views.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: View laporan Log & Issue Tracker (halaman 400, 410)
--------------------------------------------------------------------------------

-- REQ-5.1: rekap issue per proyek & modul
create or replace force view apx_lit_issue_summary_v as
select p.project_code
      ,nvl(m.module_name, '(Tanpa Modul)')                                         module_name
      ,count(*)                                                                     total_issues
      ,sum(case when i.status = 'OPEN'        then 1 else 0 end)                    open_cnt
      ,sum(case when i.status = 'NEED_FIXING' then 1 else 0 end)                    need_fixing_cnt
      ,sum(case when i.status = 'RETEST'      then 1 else 0 end)                    retest_cnt
      ,sum(case when i.status = 'CLOSED'      then 1 else 0 end)                    closed_cnt
      ,sum(case when i.status <> 'CLOSED' and i.priority = 'P0' then 1 else 0 end)  p0_open_cnt
      ,round(avg(case when i.status = 'CLOSED' then i.close_date - i.log_date end), 1) avg_days_to_close
  from apx_lit_issues i
  join apx_lit_projects p on p.project_id = i.project_id
  left join apx_lit_modules m on m.module_id = i.module_id
 group by p.project_code
         ,nvl(m.module_name, '(Tanpa Modul)');

-- REQ-5.2: aging issue yang belum CLOSED
create or replace force view apx_lit_issue_aging_v as
select i.issue_id
      ,i.issue_no
      ,i.title
      ,p.project_code
      ,m.module_name
      ,i.priority
      ,i.status
      ,a.member_name                                                     pic_name
      ,i.log_date
      ,i.due_date
      ,trunc(sysdate) - i.log_date                                       age_days
      ,case when i.due_date < trunc(sysdate) then 'Y' else 'N' end       overdue_yn
  from apx_lit_issues i
  join apx_lit_projects p on p.project_id = i.project_id
  left join apx_lit_modules m on m.module_id = i.module_id
  left join apx_lit_members a on a.member_id = i.assigned_to_id
 where i.status <> 'CLOSED';

-- REQ-4.13 / REQ-4.16: diskusi issue untuk template UT "Comments" (halaman 312, edisi 23.2/24.2)
-- COMMENT_TEXT di-escape oleh APEX (baris baru via CSS white-space: pre-wrap);
-- USER_ICON dan ACTIONS berisi HTML buatan view (tanpa input user) -> kolom tanpa escape.
create or replace force view apx_lit_issue_chat_v as
select n.note_id
      ,n.issue_id
      ,n.note_type
      ,n.created_on
      ,'lit-chat-item'
       || case
             when n.note_type = 'SYSTEM' then ' is-system'
             when upper(n.created_by) = apx_lit_sec_pkg.app_user then ' is-mine'
          end                                                                    comment_modifiers
      ,case
          when n.note_type = 'SYSTEM' then 'u-color-30'
          else 'u-color-' || to_char(mod(ora_hash(upper(n.note_by)), 45) + 1)
       end                                                                       icon_modifier
      ,case
          when n.note_type = 'SYSTEM' then '<span class="fa fa-cog" aria-hidden="true"></span>'
          else upper(substr(nvl(m.member_name, n.note_by), 1, 1)
                     || substr(regexp_substr(nvl(m.member_name, n.note_by), '[ ._-](\S)', 1, 1, null, 1), 1, 1))
       end                                                                       user_icon
      ,case when n.note_type = 'SYSTEM' then 'Sistem' else nvl(m.member_name, n.note_by) end user_name
      ,apex_util.get_since(n.created_on)                                         comment_date
      ,case
          when apx_lit_issue_pkg.can_modify_yn(n.note_type, n.created_by, n.created_on) = 'Y'
          then '<button type="button" class="t-Button t-Button--noUI t-Button--small t-Button--icon js-lit-delete-note"'
               || ' data-note-id="' || n.note_id || '" title="Hapus pesan" aria-label="Hapus pesan">'
               || '<span class="t-Icon fa fa-trash-o" aria-hidden="true"></span></button>'
       end                                                                       actions
      ,n.note_text                                                               comment_text
      ,cast(null as varchar2(1))                                                 attribute_1
      ,cast(null as varchar2(1))                                                 attribute_2
      ,cast(null as varchar2(1))                                                 attribute_3
      ,cast(null as varchar2(1))                                                 attribute_4
  from apx_lit_issue_notes n
  left join apx_lit_members m on upper(m.apex_username) = upper(n.note_by);
