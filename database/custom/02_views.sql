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
