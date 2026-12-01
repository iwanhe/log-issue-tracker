#!/usr/bin/env python3
"""
Buat script impor data dari TimeSheet__Log_Issue.xlsx ke tabel APX_LIT_* (REQ-6.1).

    python3 scripts/excel_to_sql.py <file.xlsx> [output.sql] [--project CPX] [--project-name "..."]
                                    [--only testing|kcsi|timesheet]

Pemetaan (Blueprint BR-05):
  Log Issue Testing : B Module, C Form, D Log Issue, E Testing Date, F Status,
                      G Result Testing, H Result Should Be, I Close Date        -> SOURCE = TESTING
  Log Issue - KCSI  : B Module/Form/Functionality, C Raised By, D Priority, E Status,
                      F Env, G Remarks, H Detail Log, I Screenshot link, J Solution,
                      K Log date, L Start date, M Due on                         -> SOURCE = KCSI
  Timesheet Progress: B Module, C Form Module, D Description, E/F Start/End Dev,
                      G Status, H Testing Date, I Testing Status                -> APX_LIT_DEV_TASKS
Baris "Sample" diabaikan.

Tanggal: sebagian sel tanggal di Excel tertukar hari/bulan (diketik dd/mm, dibaca mm/dd).
Untuk tanggal dengan hari <= 12, dipilih tafsiran yang paling dekat dengan tanggal
tak-ambigu terdekat pada lembar yang sama. Tanggal log kosong diisi tanggal baris sebelumnya
dan dicatat di Remarks.
"""
import datetime as dt
import re
import sys

import openpyxl

STATUS_TESTING = {"done": "CLOSED", "testing mode": "RETEST", "need fixing by tech": "NEED_FIXING",
                  "not started": "OPEN", "": "OPEN"}
STATUS_KCSI = {"closed": "CLOSED", "open": "OPEN", "": "OPEN"}
DEV_STATUS = {"not started": "NOT_STARTED", "in development": "IN_DEVELOPMENT", "bugs fixing": "BUGS_FIXING",
              "testing": "TESTING", "sit": "SIT", "uat": "UAT", "ready to golive": "READY_GOLIVE", "": "NOT_STARTED"}
TEST_STATUS = {"not started": "NOT_STARTED", "testing mode": "TESTING_MODE",
               "need fixing by tech": "NEED_FIXING", "done": "DONE", "": "NOT_STARTED"}
ID_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6, "jul": 7, "agu": 8, "agt": 8,
             "aug": 8, "sep": 9, "okt": 10, "oct": 10, "nov": 11, "des": 12, "dec": 12}
TODAY = dt.date.today()


def txt(v):
    if v is None:
        return ""
    return str(v).replace("\r\n", "\n").replace("\r", "\n").strip()


def parse_date(v):
    """-> (candidates list[date], ambiguous bool)"""
    if v is None or txt(v) == "":
        return [], False
    if isinstance(v, (dt.datetime, dt.date)):
        d = v.date() if isinstance(v, dt.datetime) else v
        if d.day <= 12 and d.day != d.month:
            try:
                return [d, dt.date(d.year, d.day, d.month)], True
            except ValueError:
                pass
        return [d], False
    s = txt(v)
    m = re.match(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})$", s)
    if m:
        return [dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))], False
    m = re.match(r"^(\d{1,2})[\- ]([A-Za-z]{3})[A-Za-z]*[\- ](\d{4})$", s)
    if m and m.group(2).lower() in ID_MONTHS:
        return [dt.date(int(m.group(3)), ID_MONTHS[m.group(2).lower()], int(m.group(1)))], False
    return [], False


def resolve_column(raw):
    """raw: list of cell values -> list of date|None (hari/bulan tertukar diperbaiki)."""
    parsed = [parse_date(v) for v in raw]
    anchors = [(i, c[0]) for i, (c, amb) in enumerate(parsed) if c and not amb]
    out = []
    for i, (cands, amb) in enumerate(parsed):
        if not cands:
            out.append(None)
            continue
        if not amb or not anchors:
            out.append(cands[0])
            continue
        _, ref = min(anchors, key=lambda a: abs(a[0] - i))
        ok = [c for c in cands if c <= TODAY] or cands
        out.append(min(ok, key=lambda c: abs((c - ref).days)))
    return out


def q(s, limit=None):
    """Literal SQL aman: newline -> chr(10), kutip digandakan, potong ke limit byte."""
    s = txt(s)
    if limit:
        b = s.encode("utf-8")
        if len(b) > limit:
            s = b[:limit - 3].decode("utf-8", "ignore") + "..."
    if s == "":
        return "null"
    parts = [("'" + p.replace("'", "''") + "'") if p else "''" for p in s.split("\n")]
    expr = " || chr(10) || ".join(parts)
    return expr


def qd(d):
    return "date '%s'" % d.isoformat() if d else "null"


def title_of(detail, form):
    for line in txt(detail).split("\n"):
        line = re.sub(r"\s+", " ", line).strip(" :-")
        if len(line) >= 5:
            return line if len(line) <= 200 else line[:196] + " ..."
    return (txt(form) or "Issue")[:200]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    src = argv[1]
    out_path = argv[2] if len(argv) > 2 and not argv[2].startswith("--") else "database/migration/01_import_excel.sql"
    proj = "CPX"
    proj_name = "CPX - KDK (impor Excel)"
    if "--project" in argv:
        proj = argv[argv.index("--project") + 1].upper()
    if "--project-name" in argv:
        proj_name = argv[argv.index("--project-name") + 1]
    only = argv[argv.index("--only") + 1].lower() if "--only" in argv else None
    use = lambda sheet: only is None or only == sheet

    wb = openpyxl.load_workbook(src, data_only=True)
    leg = wb["Legend"]
    modules = [txt(leg["B%d" % r].value) for r in range(1, leg.max_row + 1) if txt(leg["B%d" % r].value)]
    members = [txt(leg["H%d" % r].value) for r in range(1, leg.max_row + 1) if txt(leg["H%d" % r].value)]

    issues = []   # dict rows
    # ---- Log Issue Testing
    ws = wb["Log Issue Testing"]
    rows = [r for r in range(2, ws.max_row + 1) if use("testing")
            and txt(ws["D%d" % r].value) and txt(ws["A%d" % r].value).lower() != "sample"]
    logd = resolve_column([ws["E%d" % r].value for r in rows])
    closed = resolve_column([ws["I%d" % r].value for r in rows])
    for k, r in enumerate(rows):
        mod = txt(ws["B%d" % r].value)
        if mod and mod not in modules:
            modules.append(mod)
        st = STATUS_TESTING.get(txt(ws["F%d" % r].value).lower(), "OPEN")
        issues.append(dict(src="TESTING", sheet="Log Issue Testing", row=r, no=txt(ws["A%d" % r].value),
                           module=mod or None, form=txt(ws["C%d" % r].value) or "(tidak disebutkan)",
                           detail=ws["D%d" % r].value, actual=ws["G%d" % r].value, expected=ws["H%d" % r].value,
                           status=st, priority="P1", env="DEV", raised=None, remarks="", evidence="", solution="",
                           log=logd[k], start=None, due=None, close=closed[k] if st == "CLOSED" else None))
    # ---- Log Issue - KCSI
    ws = wb["Log Issue - KCSI"]
    rows = [r for r in range(4, ws.max_row + 1) if use("kcsi") and txt(ws["H%d" % r].value)]
    logd = resolve_column([ws["K%d" % r].value for r in rows])
    startd = resolve_column([ws["L%d" % r].value for r in rows])
    dued = resolve_column([ws["M%d" % r].value for r in rows])
    for k, r in enumerate(rows):
        raised = txt(ws["C%d" % r].value)
        if raised and raised not in members:
            members.append(raised)
        ev = txt(ws["I%d" % r].value)
        remarks = txt(ws["G%d" % r].value)
        if ev and not re.match(r"^https?://\S+$", ev):
            remarks = (remarks + "\nLink: " + ev).strip()
            ev = ""
        pr = txt(ws["D%d" % r].value).upper()
        env = txt(ws["F%d" % r].value).upper()
        issues.append(dict(src="KCSI", sheet="Log Issue - KCSI", row=r, no=txt(ws["A%d" % r].value),
                           module=None, form=txt(ws["B%d" % r].value) or "(tidak disebutkan)",
                           detail=ws["H%d" % r].value, actual=None, expected=None,
                           status=STATUS_KCSI.get(txt(ws["E%d" % r].value).lower(), "OPEN"),
                           priority=pr if pr in ("P0", "P1", "P2") else "P1",
                           env=env if env in ("DEV", "STAGING", "PROD") else "DEV",
                           raised=raised or None, remarks=remarks, evidence=ev, solution=ws["J%d" % r].value,
                           log=logd[k], start=startd[k], due=dued[k], close=None))

    # tanggal log kosong -> tanggal baris sebelumnya pada lembar yang sama
    last = {}
    for it in issues:
        note = "[Impor Excel: %s baris %d%s]" % (it["sheet"], it["row"], (", No " + it["no"]) if it["no"] else "")
        if it["log"] is None:
            it["log"] = last.get(it["sheet"]) or TODAY
            note += " Tanggal log tidak tercatat, diisi tanggal baris sebelumnya."
        last[it["sheet"]] = it["log"]
        if it["close"] and it["close"] < it["log"]:
            it["close"] = None
        if it["due"] and it["due"] < it["log"]:
            it["due"] = None
        it["remarks"] = (txt(it["remarks"]) + "\n" + note).strip()
    issues.sort(key=lambda it: (it["log"], it["sheet"] != "Log Issue Testing", it["row"]))

    # ---- Timesheet Progress
    tasks = []
    ws = wb["Timesheet Progress"]
    for r in range(2, ws.max_row + 1 if use("timesheet") else 2):
        if not txt(ws["C%d" % r].value) or txt(ws["A%d" % r].value).lower() == "sample":
            continue
        mod = txt(ws["B%d" % r].value) or modules[0]
        if mod not in modules:
            modules.append(mod)
        s, e = resolve_column([ws["E%d" % r].value]), resolve_column([ws["F%d" % r].value])
        tasks.append(dict(module=mod, form=txt(ws["C%d" % r].value), desc=ws["D%d" % r].value, start=s[0], end=e[0],
                          dev=DEV_STATUS.get(txt(ws["G%d" % r].value).lower(), "NOT_STARTED"),
                          tdate=resolve_column([ws["H%d" % r].value])[0],
                          tstat=TEST_STATUS.get(txt(ws["I%d" % r].value).lower(), "NOT_STARTED")))

    L = []
    w = L.append
    w("-" * 80)
    w("-- Script : 01_import_excel.sql")
    w("-- Author : Tim PANDAWA")
    w("-- Date   : %s" % TODAY.isoformat())
    w("-- Purpose: Impor data TimeSheet__Log_Issue.xlsx ke APX_LIT_* (REQ-6.1)")
    w("-- Note   : GENERATED oleh scripts/excel_to_sql.py. Jalankan SETELAH database/install.sql.")
    w("--          Idempotent: dilewati bila proyek %s sudah punya issue." % proj)
    w("--          Issue: %d (Testing %d, KCSI %d), progres development: %d" % (
        len(issues), sum(1 for i in issues if i["src"] == "TESTING"), sum(1 for i in issues if i["src"] == "KCSI"), len(tasks)))
    w("-" * 80)
    w("set define off")
    w("")
    w("declare")
    w("   l_proj number;")
    w("begin")
    w("   begin")
    w("      select project_id into l_proj from apx_lit_projects where project_code = %s;" % q(proj))
    w("   exception when no_data_found then")
    w("      insert into apx_lit_projects (project_code, project_name, company) values (%s, %s, 'KDK')" % (q(proj), q(proj_name)))
    w("      returning project_id into l_proj;")
    w("   end;")
    for m in modules:
        w("   merge into apx_lit_modules t using (select l_proj project_id, %s module_name from dual) s" % q(m))
        w("      on (t.project_id = s.project_id and t.module_name = s.module_name)")
        w("    when not matched then insert (project_id, module_name) values (s.project_id, s.module_name);")
    for m in members:
        w("   merge into apx_lit_members t using (select %s member_name from dual) s" % q(m))
        w("      on (t.member_name = s.member_name)")
        w("    when not matched then insert (member_name, member_role, company) values (s.member_name, 'TESTER', 'KCSI');")
    w("   commit;")
    w("end;")
    w("/")
    w("")

    # data issue dalam blok berisi 40 baris
    head = """declare
   l_proj number;
   l_cnt  pls_integer;
   function mod_id (p in varchar2) return number is r number;
   begin
      if p is null then return null; end if;
      select module_id into r from apx_lit_modules where project_id = l_proj and module_name = p;
      return r;
   end;
   function mem_id (p in varchar2) return number is r number;
   begin
      if p is null then return null; end if;
      select member_id into r from apx_lit_members where member_name = p;
      return r;
   end;
   procedure add (p_src varchar2, p_mod varchar2, p_form varchar2, p_title varchar2, p_detail varchar2
                 ,p_actual varchar2, p_expected varchar2, p_pri varchar2, p_env varchar2, p_status varchar2
                 ,p_raised varchar2, p_log date, p_start date, p_due date, p_close date
                 ,p_evidence varchar2, p_remarks varchar2, p_solution varchar2) is
      l_mod number := mod_id(p_mod);   -- P1: fungsi lokal tidak boleh dipakai di SQL
      l_mem number := mem_id(p_raised);
   begin
      insert into apx_lit_issues (source, project_id, module_id, form_function, title, detail_log, actual_result
                                 ,expected_result, priority, environment, status, raised_by_id, log_date
                                 ,start_date, due_date, close_date, evidence_url, remarks, solution)
      values (p_src, l_proj, l_mod, p_form, p_title, p_detail, p_actual, p_expected, p_pri, p_env
             ,p_status, l_mem, p_log, p_start, p_due, p_close, p_evidence, p_remarks, p_solution);
   end;
begin
   select project_id into l_proj from apx_lit_projects where project_code = %s;
""" % q(proj)
    w("-- Lewati bila sudah pernah diimpor")
    w("declare l_cnt pls_integer; begin")
    w("   select count(*) into l_cnt from apx_lit_issues i join apx_lit_projects p on p.project_id = i.project_id")
    w("    where p.project_code = %s and i.remarks like '%%[Impor Excel:%s%%';" % (q(proj), {"kcsi": " Log Issue - KCSI", "testing": " Log Issue Testing"}.get(only, "")))
    w("   if l_cnt > 0 then raise_application_error(-20399, 'Data Excel sudah pernah diimpor ke proyek %s (' || l_cnt || ' issue).'); end if;" % proj)
    w("end;")
    w("/")
    w("")
    for b in range(0, len(issues), 40):
        w(head)
        w("   apx_lit_issue_pkg.set_import_mode(true);")
        for it in issues[b:b + 40]:
            w("   add(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);" % (
                q(it["src"]), q(it["module"]), q(it["form"], 300), q(title_of(it["detail"], it["form"]), 200),
                q(it["detail"], 4000), q(it["actual"], 4000), q(it["expected"], 4000), q(it["priority"]),
                q(it["env"]), q(it["status"]), q(it["raised"]), qd(it["log"]), qd(it["start"]), qd(it["due"]),
                qd(it["close"]), q(it["evidence"], 500), q(it["remarks"], 2000), q(it["solution"], 4000)))
        w("   apx_lit_issue_pkg.set_import_mode(false);")
        w("   commit;")
        w("exception when others then")
        w("   apx_lit_issue_pkg.set_import_mode(false);")
        w("   rollback;")
        w("   raise;")
        w("end;")
        w("/")
        w("")
    if tasks:
        w("begin")
        for t in tasks:
            w("   insert into apx_lit_dev_tasks (project_id, module_id, form_function, description, start_dev, end_dev, dev_status, testing_date, testing_status)")
            w("   select p.project_id, m.module_id, %s, %s, %s, %s, %s, %s, %s from apx_lit_projects p join apx_lit_modules m on m.project_id = p.project_id"
              % (q(t["form"], 200), q(t["desc"], 2000), qd(t["start"]), qd(t["end"]), q(t["dev"]), qd(t["tdate"]), q(t["tstat"])))
            w("    where p.project_code = %s and m.module_name = %s;" % (q(proj), q(t["module"])))
        w("   commit;")
        w("end;")
        w("/")
    w("")
    w("prompt Impor selesai: %d issue, %d progres development." % (len(issues), len(tasks)))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("OK %s: %d issue (Testing %d, KCSI %d), %d progres, %d modul, %d anggota" % (
        out_path, len(issues), sum(1 for i in issues if i["src"] == "TESTING"),
        sum(1 for i in issues if i["src"] == "KCSI"), len(tasks), len(modules), len(members)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
