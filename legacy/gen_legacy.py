#!/usr/bin/env python3
"""
Generate export SQL klasik (wwv_flow_imp) aplikasi APEX dari app.yaml yang sama
dengan edisi APEXlang 26.2. Format export APEX 23.2 (2023.10.31): bisa di-import
ke APEX 23.2 dan versi sesudahnya (24.1, 24.2, ...).

    python3 legacy/gen_legacy.py [app.yaml] [--app-id 2610] [--workspace-id N] [--owner XTD]

Output: legacy/dist/f<app-id>_<alias>_apex23_2_generated.sql (import ke 23.2 lalu export ulang -> f<app-id>_<alias>_apex23_2.sql)

Tema Universal Theme 42 (template, template option, template component) diambil dari
export asli APEX 23.2 (legacy/base/ut42_23_2.sql), sehingga ID template valid.

Perbedaan dengan edisi 26.2 (APEXlang):
  - Halaman list selalu Interactive Report (faceted search 26.2 -> IR dengan filter/facet IR).
  - KPI Home memakai classic report template Badge List (Metric Card khusus 26.x).
  - Halaman master-detail memakai classic report + Value Attribute Pairs.
Objek database (database/install.sql) sama persis.
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _skill_dir():
    for d in (os.path.join(ROOT, "plugins/pandawa-apexlang/skills/pandawa-apexlang"),
              os.path.join(ROOT, ".claude/skills/pandawa-apexlang"),
              os.path.expanduser("~/.claude/skills/pandawa-apexlang"),
              os.environ.get("PANDAWA_SKILL_DIR", "")):
        if d and os.path.isfile(os.path.join(d, "scripts/apexgen/spec.py")):
            return d
    raise SystemExit("skill pandawa-apexlang tidak ditemukan (set PANDAWA_SKILL_DIR)")


sys.path.insert(0, os.path.join(_skill_dir(), "scripts/apexgen"))
import spec as specmod  # noqa: E402

# --------------------------------------------------------------------------- util


class Ref:
    def __init__(self, n):
        self.n = n


class Raw:
    def __init__(self, s):
        self.s = s


def lit(v):
    if isinstance(v, Ref):
        return "wwv_flow_imp.id(%d)" % v.n
    if isinstance(v, Raw):
        return v.s
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if "\n" in s or len(s) > 200:
        parts = s.split("\n")
        return "wwv_flow_string.join(wwv_flow_t_varchar2(\n" + ",\n".join("'" + p.replace("'", "''") + "'" for p in parts) + "))"
    return "'" + s.replace("'", "''") + "'"


class Out:
    def __init__(self):
        self.buf = []

    def raw(self, s):
        self.buf.append(s)

    def prompt(self, name):
        self.buf.append("prompt --application/%s" % name)

    def block(self, calls):
        self.buf.append("begin")
        for proc, params in calls:
            self.call(proc, params)
        self.buf.append("end;\n/")

    def call(self, proc, params):
        items = [(k, v) for k, v in params if v is not None]
        self.buf.append("%s(" % proc)
        for i, (k, v) in enumerate(items):
            self.buf.append("%s%s=>%s" % (" " if i == 0 else ",", k, lit(v)))
        self.buf.append(");")

    def text(self):
        return "\n".join(self.buf) + "\n"


class Ids:
    def __init__(self, seed):
        self.n = seed

    def __call__(self):
        self.n += 1
        return self.n


# --------------------------------------------------------------------------- theme


THEME_ID_SHIFT = 5000000000000000   # geser ID tema agar tidak bentrok dengan app sumber di instance yang sama


def load_theme(path):
    txt = open(path, encoding="utf-8").read()
    txt = re.sub(r"wwv_flow_imp\.id\((\d+)\)", lambda m: "wwv_flow_imp.id(%d)" % (int(m.group(1)) + THEME_ID_SHIFT), txt)
    secs = {}
    cur = None
    for line in txt.split("\n"):
        if line.startswith("-- @@"):
            cur = line[5:]
            secs[cur] = []
            continue
        if cur:
            secs[cur].append(line)
    tmpl = {}
    lines = secs["THEME"]
    for i, l in enumerate(lines):
        m = re.match(r"prompt --application/shared_components/user_interface/templates/([a-z_]+)/([a-z_]+)$", l)
        if m:
            for j in range(i + 1, min(i + 12, len(lines))):
                mm = re.search(r"p_id=>wwv_flow_imp\.id\((\d+)\)", lines[j])
                if mm:
                    tmpl["%s/%s" % (m.group(1), m.group(2))] = int(mm.group(1))
                    break
    # popuplov & calendar tanpa subfolder tidak dibutuhkan
    return {k: "\n".join(v) for k, v in secs.items()}, tmpl


# --------------------------------------------------------------------------- generator


class Legacy:
    def __init__(self, app, theme_secs, tmpl, app_id, ws_id, owner):
        self.a = app
        self.T = tmpl
        self.secs = theme_secs
        self.app_id = app_id
        self.ws_id = ws_id
        self.owner = owner
        self.id = Ids(91000000000000000)
        self.o = Out()
        self.auth = {}        # scheme name -> id
        self.lov = {}         # lov key -> (id, name)
        self.group_id = {}
        self.page_alias = {}
        self.bc_id = None
        self.bc_entry = {}
        self.list_ids = {}

    # ------------------------------------------------------------- helpers
    def t(self, key):
        return Ref(self.T[key])

    def P(self, page, col):
        return "P%d_%s" % (page, col)

    def sub_items(self, expr, page):
        return re.sub(r":P_([A-Z0-9_]+)", lambda m: ":P%d_%s" % (page, m.group(1)), expr)

    def scheme(self, name):
        return Ref(self.auth[name])

    # ------------------------------------------------------------- sections
    def header(self):
        o = self.o
        o.raw("prompt --application/set_environment\nset define off verify off feedback off\n"
              "whenever sqlerror exit sql.sqlcode rollback\n" + "-" * 80 + "\n--\n"
              "-- Oracle APEX export file (format APEX 23.2 / 2023.10.31)\n"
              "-- GENERATED oleh legacy/gen_legacy.py dari app.yaml (Pandawa APEXlang).\n"
              "-- Aplikasi : %s (%s)\n"
              "-- Import   : APEX 23.2 atau lebih baru (diverifikasi 23.2.6 dan 24.2.x).\n"
              "--            Jalankan database/install.sql lebih dulu. Untuk workspace/ID lain\n"
              "--            gunakan legacy/install_app.sql (apex_application_install).\n"
              "--\n" % (self.a.name, self.a.alias) + "-" * 80)
        o.raw("begin\nwwv_flow_imp.import_begin (\n p_version_yyyy_mm_dd=>'2023.10.31'\n,p_release=>'23.2.0'\n"
              ",p_default_workspace_id=>%d\n,p_default_application_id=>%d\n,p_default_id_offset=>0\n"
              ",p_default_owner=>'%s'\n);\nend;\n/\n" % (self.ws_id, self.app_id, self.owner))
        o.prompt("delete_application")
        o.raw("begin\nwwv_flow_imp.remove_flow(wwv_flow.g_flow_id);\nend;\n/")

    def create_flow(self):
        self.auth_scheme_id = self.id()
        salt = hashlib.sha256(("%s-%d" % (self.a.code, self.app_id)).encode()).hexdigest().upper()
        o = self.o
        o.prompt("create_application")
        o.block([("wwv_imp_workspace.create_flow", [
            ("p_id", Raw("wwv_flow.g_flow_id")),
            ("p_owner", Raw("nvl(wwv_flow_application_install.get_schema,'%s')" % self.owner)),
            ("p_name", Raw("nvl(wwv_flow_application_install.get_application_name,%s)" % lit(self.a.name))),
            ("p_alias", Raw("nvl(wwv_flow_application_install.get_application_alias,'%s')" % self.a.alias.upper())),
            ("p_page_view_logging", "YES"),
            ("p_page_protection_enabled_y_n", "Y"),
            ("p_checksum_salt", salt),
            ("p_bookmark_checksum_function", "SH512"),
            ("p_compatibility_mode", "21.2"),
            ("p_flow_language", "en"),
            ("p_flow_language_derived_from", "FLOW_PRIMARY_LANGUAGE"),
            ("p_allow_feedback_yn", "N"),
            ("p_date_format", "DD-MON-YYYY"),
            ("p_timestamp_format", "DS"),
            ("p_timestamp_tz_format", "DS"),
            ("p_direction_right_to_left", "N"),
            ("p_flow_image_prefix", Raw("nvl(wwv_flow_application_install.get_image_prefix,'')")),
            ("p_authentication_id", Ref(self.auth_scheme_id)),
            ("p_application_tab_set", 0),
            ("p_logo_type", "T"),
            ("p_logo_text", self.a.logo),
            ("p_public_user", "APEX_PUBLIC_USER"),
            ("p_proxy_server", Raw("nvl(wwv_flow_application_install.get_proxy,'')")),
            ("p_no_proxy_domains", Raw("nvl(wwv_flow_application_install.get_no_proxy_domains,'')")),
            ("p_flow_version", "Release 1.0 (Pandawa legacy 23.2)"),
            ("p_flow_status", "AVAILABLE_W_EDIT_LINK"),
            ("p_flow_unavailable_text", "Aplikasi sedang tidak tersedia."),
            ("p_exact_substitutions_only", "Y"),
            ("p_browser_cache", "N"),
            ("p_browser_frame", "D"),
            ("p_rejoin_existing_sessions", "N"),
            ("p_csv_encoding", "Y"),
            ("p_auto_time_zone", "N"),
            ("p_substitution_string_01", "APP_NAME"),
            ("p_substitution_value_01", self.a.name),
            ("p_last_updated_by", "PANDAWA"),
            ("p_last_upd_yyyymmddhh24miss", "20261201000000"),
            ("p_file_prefix", Raw("nvl(wwv_flow_application_install.get_static_app_file_prefix,'')")),
            ("p_files_version", 1),
            ("p_print_server_type", "NATIVE"),
            ("p_file_storage", "DB"),
            ("p_is_pwa", "N"),
        ])])

    def user_interface(self):
        self.nav_menu_id = self.id()
        self.nav_bar_id = self.id()
        o = self.o
        o.prompt("user_interfaces")
        o.block([("wwv_flow_imp_shared.create_user_interface", [
            ("p_id", Ref(self.id())),
            ("p_theme_id", 42),
            ("p_home_url", "f?p=&APP_ID.:100:&SESSION."),
            ("p_login_url", "f?p=&APP_ID.:LOGIN:&APP_SESSION.::&DEBUG.:::"),
            ("p_theme_style_by_user_pref", False),
            ("p_global_page_id", 0),
            ("p_navigation_list_id", Ref(self.nav_menu_id)),
            ("p_navigation_list_position", "SIDE"),
            ("p_navigation_list_template_id", self.t("list/side_navigation_menu")),
            ("p_nav_list_template_options", "#DEFAULT#:js-defaultCollapsed:js-navCollapsed--hidden:t-TreeNav--styleA"),
            ("p_nav_bar_type", "LIST"),
            ("p_nav_bar_list_id", Ref(self.nav_bar_id)),
            ("p_nav_bar_list_template_id", self.t("list/navigation_bar")),
            ("p_nav_bar_template_options", "#DEFAULT#"),
        ])])

    def nav_lists(self):
        a = self.a
        o = self.o
        o.prompt("shared_components/navigation/lists/navigation_menu")
        calls = [("wwv_flow_imp_shared.create_list", [("p_id", Ref(self.nav_menu_id)), ("p_name", "Navigation Menu"),
                                                      ("p_list_status", "PUBLIC")])]
        seq = [0]

        def item(text, target, icon, pages=None, parent=None, scheme=None):
            seq[0] += 10
            iid = self.id()
            calls.append(("wwv_flow_imp_shared.create_list_item", [
                ("p_id", Ref(iid)),
                ("p_list_item_display_sequence", seq[0]),
                ("p_list_item_link_text", text),
                ("p_list_item_link_target", target),
                ("p_list_item_icon", icon),
                ("p_parent_list_item_id", Ref(parent) if parent else None),
                ("p_security_scheme", self.scheme(scheme) if scheme else None),
                ("p_list_item_current_type", "COLON_DELIMITED_PAGE_LIST" if pages else "TARGET_PAGE"),
                ("p_list_item_current_for_pages", ",".join(str(p) for p in pages) if pages else None),
            ]))
            return iid

        def url(p):
            return "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:::" % p

        item("Home", url(100), "fa-home", [100])
        for g, gd in a.groups.items():
            if g in ("home", "administration"):
                continue
            ents = [e for e in a.entities if e.group == g and e.nav]
            reps = [r for r in a.reports if r.group == g]
            wss = [e for e in a.entities if e.group == g and e.workspace]
            if not (ents or reps or wss):
                continue
            parent = item(gd["name"], "#", gd.get("icon", "fa-folder-o"))
            for e in ents:
                item(e.label_plural, url(e.list_page), e.icon, [e.list_page, e.form_page], parent, e.view_auth)
                if e.workspace:
                    item(e.workspace["label"], url(e.workspace["page"]), e.workspace.get("icon") or "fa-list-alt",
                         [e.workspace["page"]], parent, e.view_auth)
            for r in reps:
                item(r.title, url(r.page), r.icon, [r.page], parent, r.auth)
        adm = item("Administration", "#", "fa-user-wrench", None, None, "admin-rights")
        item("Users & Roles", url(500), "fa-users", [500, 501], adm, "admin-rights")
        o.block(calls)

        o.prompt("shared_components/navigation/lists/navigation_bar")
        u = self.id()
        o.block([
            ("wwv_flow_imp_shared.create_list", [("p_id", Ref(self.nav_bar_id)), ("p_name", "Navigation Bar"),
                                                 ("p_list_status", "PUBLIC")]),
            ("wwv_flow_imp_shared.create_list_item", [
                ("p_id", Ref(u)), ("p_list_item_display_sequence", 10), ("p_list_item_link_text", "&APP_USER."),
                ("p_list_item_link_target", "#"), ("p_list_item_icon", "fa-user"), ("p_list_text_02", "has-username"),
                ("p_list_item_current_type", "TARGET_PAGE")]),
            ("wwv_flow_imp_shared.create_list_item", [
                ("p_id", Ref(self.id())), ("p_list_item_display_sequence", 20), ("p_list_item_link_text", "---"),
                ("p_list_item_link_target", "separator"), ("p_list_item_disp_cond_type", "USER_IS_NOT_PUBLIC_USER"),
                ("p_parent_list_item_id", Ref(u)), ("p_list_item_current_type", "TARGET_PAGE")]),
            ("wwv_flow_imp_shared.create_list_item", [
                ("p_id", Ref(self.id())), ("p_list_item_display_sequence", 30), ("p_list_item_link_text", "Sign Out"),
                ("p_list_item_link_target", "&LOGOUT_URL."), ("p_list_item_icon", "fa-sign-out"),
                ("p_list_item_disp_cond_type", "USER_IS_NOT_PUBLIC_USER"), ("p_parent_list_item_id", Ref(u)),
                ("p_list_item_current_type", "TARGET_PAGE")]),
        ])
        o.prompt("shared_components/navigation/listentry")
        o.raw("begin\nnull;\nend;\n/")

    def files(self):
        self.o.raw(self.secs["FILES"])

    def auth_schemes(self):
        p = self.a.prefix
        calls = []
        for name, roles in self.a.authorizations.items():
            sid = self.id()
            self.auth[name] = sid
            if roles is None:
                body = "return %s_sec_pkg.has_any_role;" % p
                msg = "Akses ditolak: akun &APP_USER. belum punya role di aplikasi ini. Admin mendaftarkannya di Administration > Users & Roles."
            else:
                body = "return " + " or ".join("%s_sec_pkg.has_role('%s')" % (p, r) for r in roles) + ";"
                msg = "Akses ditolak: hanya untuk role %s." % ", ".join(roles)
            calls.append(("wwv_flow_imp_shared.create_security_scheme", [
                ("p_id", Ref(sid)), ("p_name", name.upper().replace("-", "_")),
                ("p_scheme_type", "NATIVE_FUNCTION_BODY"), ("p_attribute_01", body),
                ("p_error_message", msg), ("p_caching", "BY_USER_BY_PAGE_VIEW")]))
        self.o.prompt("shared_components/security/authorizations")
        self.o.block(calls)

    def lovs(self):
        a = self.a
        calls = []

        def static(key, name, values):
            lid = self.id()
            self.lov[key] = (lid, name)
            calls.append(("wwv_flow_imp_shared.create_list_of_values", [
                ("p_id", Ref(lid)), ("p_lov_name", name),
                ("p_lov_query", Raw("'.'||wwv_flow_imp.id(%d)||'.'" % lid)), ("p_location", "STATIC")]))
            for i, (k, v) in enumerate(values.items(), 1):
                calls.append(("wwv_flow_imp_shared.create_static_lov_data", [
                    ("p_id", Ref(self.id())), ("p_lov_disp_sequence", i), ("p_lov_disp_value", v),
                    ("p_lov_return_value", k)]))

        def dynamic(key, name, sql):
            lid = self.id()
            self.lov[key] = (lid, name)
            calls.append(("wwv_flow_imp_shared.create_list_of_values", [
                ("p_id", Ref(lid)), ("p_lov_name", name), ("p_lov_query", sql), ("p_source_type", "SQL"),
                ("p_location", "LOCAL"), ("p_return_column_name", "R"), ("p_display_column_name", "D")]))

        static("YN", "%s_YN" % a.code, {"Y": "Ya", "N": "Tidak"})
        for e in a.entities:
            where = []
            if e.has_active:
                where.append("active_yn = 'Y'")
            if e.lov_where:
                where.append("(%s)" % e.lov_where)
            sql = "select %s d, %s r\n  from %s\n%s order by 1" % (
                e.display, e.pk.lower(), e.table, (" where " + "\n   and ".join(where) + "\n") if where else "")
            dynamic(e.name, "%s_%s" % (a.code, e.name), sql)
            # LOV tanpa filter aktif untuk menampilkan nilai lama di report
            for c in e.columns:
                if c.type == "enum":
                    static("%s.%s" % (e.name, c.name), "%s_%s_%s" % (a.code, e.name, c.name), c.values)
        dynamic("ROLES", "%s_ROLES" % a.code, "select role_name d, role_code r\n  from %s_roles\n order by 1" % a.prefix)
        self.o.prompt("shared_components/user_interface/lovs")
        self.o.block(calls)

    def page_groups(self):
        calls = []
        names = [("home", "Home")] + [(g, d["name"]) for g, d in self.a.groups.items() if g not in ("home", "administration")]
        names.append(("administration", "Administration"))
        for g, n in names:
            gid = self.id()
            self.group_id[g] = gid
            calls.append(("wwv_flow_imp_page.create_page_group", [("p_id", Ref(gid)), ("p_group_name", n)]))
        self.o.prompt("pages/page_groups")
        self.o.block(calls)

    def breadcrumb(self):
        self.bc_id = self.id()
        calls = [("wwv_flow_imp_shared.create_menu", [("p_id", Ref(self.bc_id)), ("p_name", "Breadcrumb")])]
        home = self.id()
        self.bc_entry[100] = home
        calls.append(("wwv_flow_imp_shared.create_menu_option", [
            ("p_id", Ref(home)), ("p_short_name", "Home"), ("p_link", "f?p=&APP_ID.:100:&APP_SESSION.::&DEBUG.:::"),
            ("p_page_id", 100)]))
        pages = []
        for e in self.a.entities:
            pages.append((e.list_page, e.label_plural))
            if e.workspace:
                pages.append((e.workspace["page"], e.workspace["label"]))
        for r in self.a.reports:
            pages.append((r.page, r.title))
        pages.append((500, "Users & Roles"))
        for pg, name in pages:
            mid = self.id()
            self.bc_entry[pg] = mid
            calls.append(("wwv_flow_imp_shared.create_menu_option", [
                ("p_id", Ref(mid)), ("p_parent_id", Ref(home)), ("p_short_name", name),
                ("p_link", "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:::" % pg), ("p_page_id", pg)]))
        self.o.prompt("shared_components/navigation/breadcrumbs/breadcrumb")
        self.o.block(calls)

    def theme(self):
        self.o.raw(self.secs["THEME"])
        o = self.o
        o.prompt("shared_components/globalization/language")
        o.raw("begin\nnull;\nend;\n/")
        o.prompt("shared_components/security/authentications/oracle_apex_accounts")
        o.block([("wwv_flow_imp_shared.create_authentication", [
            ("p_id", Ref(self.auth_scheme_id)), ("p_name", "Oracle APEX Accounts"),
            ("p_scheme_type", "NATIVE_APEX_ACCOUNTS"), ("p_invalid_session_type", "LOGIN"),
            ("p_use_secure_cookie_yn", "N"), ("p_ras_mode", 0)])])
        o.raw(self.secs["TEMPLATE_COMPONENTS"])
        o.prompt("user_interfaces/combined_files")
        o.raw("begin\nnull;\nend;\n/")

    # ------------------------------------------------------------- page parts
    def page(self, no, name, alias, group, scheme, modal=False, help_text=None, step_title=None, width=None,
             js_onload=None, inline_css=None):
        o = self.o
        o.prompt("pages/page_%05d" % no)
        o.raw("begin")
        o.call("wwv_flow_imp_page.create_page", [
            ("p_id", no), ("p_name", name), ("p_alias", alias.upper()),
            ("p_page_mode", "MODAL" if modal else None),
            ("p_step_title", step_title or name),
            ("p_warn_on_unsaved_changes", "N" if not modal else None),
            ("p_first_item", "AUTO_FIRST_ITEM" if modal else None),
            ("p_autocomplete_on_off", "OFF"),
            ("p_group_id", Ref(self.group_id[group]) if group in self.group_id else None),
            ("p_step_template", self.t("page/modal_dialog") if modal else None),
            ("p_javascript_code_onload", js_onload),
            ("p_inline_css", inline_css),
            ("p_page_template_options", "#DEFAULT#"),
            ("p_required_role", self.scheme(scheme) if scheme else None),
            ("p_dialog_width", width if modal else None),
            ("p_dialog_chained", "N" if modal else None),
            ("p_protection_level", "C"),
            ("p_help_text", help_text),
            ("p_last_updated_by", "PANDAWA"),
            ("p_last_upd_yyyymmddhh24miss", "20261201000000"),
        ])

    def end_page(self):
        self.o.raw("end;\n/")

    def breadcrumb_region(self):
        self.o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(self.id())), ("p_plug_name", "Breadcrumb"),
            ("p_region_template_options", "#DEFAULT#:t-BreadcrumbRegion--useBreadcrumbTitle"),
            ("p_component_template_options", "#DEFAULT#"), ("p_plug_template", self.t("region/title_bar")),
            ("p_plug_display_sequence", 10), ("p_plug_display_point", "REGION_POSITION_01"),
            ("p_menu_id", Ref(self.bc_id)), ("p_plug_source_type", "NATIVE_BREADCRUMB"),
            ("p_menu_template_id", self.t("breadcrumb/breadcrumb"))])

    def refresh_on_dialog_close(self, region_ids, trigger_region=None):
        ev = self.id()
        self.o.call("wwv_flow_imp_page.create_page_da_event", [
            ("p_id", Ref(ev)), ("p_name", "Refresh setelah dialog ditutup"), ("p_event_sequence", 10),
            ("p_triggering_element_type", "REGION" if trigger_region else "JAVASCRIPT_EXPRESSION"),
            ("p_triggering_region_id", Ref(trigger_region) if trigger_region else None),
            ("p_triggering_element", "document" if not trigger_region else None),
            ("p_bind_type", "bind"), ("p_execution_type", "IMMEDIATE"),
            ("p_bind_event_type", "apexafterclosedialog")])
        for i, rid in enumerate(region_ids, 1):
            self.o.call("wwv_flow_imp_page.create_page_da_action", [
                ("p_id", Ref(self.id())), ("p_event_id", Ref(ev)), ("p_event_result", "TRUE"),
                ("p_action_sequence", i * 10), ("p_execute_on_page_init", "N"), ("p_action", "NATIVE_REFRESH"),
                ("p_affected_elements_type", "REGION"), ("p_affected_region_id", Ref(rid))])

    def ir(self, name, sql, cols, pk=None, link=None, seq=20, buttons=None, auth_link=None):
        """cols: list of dict(name,label,type,lov,hidden)"""
        rid, wid = self.id(), self.id()
        o = self.o
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(rid)), ("p_plug_name", name), ("p_region_template_options", "#DEFAULT#"),
            ("p_plug_template", self.t("region/interactive_report")), ("p_plug_display_sequence", seq),
            ("p_query_type", "SQL"), ("p_plug_source", sql), ("p_plug_source_type", "NATIVE_IR"),
            ("p_prn_page_header", name)])
        o.call("wwv_flow_imp_page.create_worksheet", [
            ("p_id", Ref(wid)), ("p_name", name),
            ("p_max_row_count_message", "Jumlah baris maksimum #MAX_ROW_COUNT#. Gunakan filter untuk mempersempit data."),
            ("p_no_data_found_message", "Tidak ada data."),
            ("p_base_pk1", pk), ("p_pagination_type", "ROWS_X_TO_Y"), ("p_pagination_display_pos", "BOTTOM_RIGHT"),
            ("p_report_list_mode", "TABS"), ("p_lazy_loading", False),
            ("p_show_detail_link", "C" if link else "N"), ("p_show_notify", "Y"),
            ("p_download_formats", "CSV:HTML:XLSX:PDF"), ("p_enable_mail_download", "Y"),
            ("p_detail_link", link),
            ("p_detail_link_text", '<span role="img" aria-label="Edit" class="fa fa-edit" title="Edit"></span>' if link else None),
            ("p_detail_link_auth_scheme", self.scheme(auth_link) if (link and auth_link) else None),
            ("p_owner", "PANDAWA"), ("p_internal_uid", wid)])
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        shown = []
        for i, c in enumerate(cols):
            ident = letters[i] if i < 26 else letters[i // 26 - 1] + letters[i % 26]
            ctype = {"date": "DATE", "number": "NUMBER"}.get(c.get("type"), "STRING")
            o.call("wwv_flow_imp_page.create_worksheet_column", [
                ("p_id", Ref(self.id())), ("p_db_column_name", c["name"]), ("p_display_order", (i + 1) * 10),
                ("p_is_primary_key", "Y" if c["name"] == pk else None),
                ("p_column_identifier", ident), ("p_column_label", c["label"]), ("p_column_type", ctype),
                ("p_display_text_as", "HIDDEN_ESCAPE_SC" if c.get("hidden") else ("LOV_ESCAPE_SC" if c.get("lov") else None)),
                ("p_heading_alignment", "RIGHT" if ctype == "NUMBER" else "LEFT"),
                ("p_column_alignment", "RIGHT" if ctype == "NUMBER" else None),
                ("p_format_mask", "DD-MON-YYYY" if ctype == "DATE" else None),
                ("p_tz_dependent", "N"),
                ("p_rpt_named_lov", Ref(c["lov"]) if c.get("lov") else None),
                ("p_rpt_show_filter_lov", "1" if c.get("lov") else None),
                ("p_use_as_row_header", "N")])
            if not c.get("hidden"):
                shown.append(c["name"])
        o.call("wwv_flow_imp_page.create_worksheet_rpt", [
            ("p_id", Ref(self.id())), ("p_application_user", "APXWS_DEFAULT"), ("p_report_seq", 10),
            ("p_report_alias", str(wid)[-6:]), ("p_status", "PUBLIC"), ("p_is_default", "Y"),
            ("p_report_columns", ":".join(shown))])
        for b in buttons or []:
            o.call("wwv_flow_imp_page.create_page_button", [
                ("p_id", Ref(self.id())), ("p_button_sequence", b.get("seq", 10)), ("p_button_plug_id", Ref(rid)),
                ("p_button_name", b["name"]), ("p_button_action", "REDIRECT_PAGE"),
                ("p_button_template_options", "#DEFAULT#"), ("p_button_template_id", self.t("button/text")),
                ("p_button_is_hot", "Y"), ("p_button_image_alt", b["label"]),
                ("p_button_position", "RIGHT_OF_IR_SEARCH_BAR"), ("p_button_redirect_url", b["url"]),
                ("p_security_scheme", self.scheme(b["auth"]) if b.get("auth") else None)])
        return rid

    def classic(self, name, sql, cols, seq, template="region/standard", row_template="report/standard",
                span=None, new_row=True, cond_item=None, cond_type=None, region_opts="#DEFAULT#",
                comp_opts="#DEFAULT#", rows=15, no_data="Tidak ada data.", pagination="NEXT_PREVIOUS_LINKS",
                parent=None):
        rid = self.id()
        o = self.o
        o.call("wwv_flow_imp_page.create_report_region", [
            ("p_id", Ref(rid)), ("p_name", name), ("p_parent_plug_id", Ref(parent) if parent else None),
            ("p_template", self.t(template)), ("p_display_sequence", seq),
            ("p_region_template_options", region_opts), ("p_component_template_options", comp_opts),
            ("p_new_grid_row", None if new_row else False),
            ("p_grid_column_span", span),
            ("p_display_point", "BODY"), ("p_source", sql), ("p_source_type", "NATIVE_SQL_REPORT"),
            ("p_query_type", "SQL"),
            ("p_display_when_condition", cond_item), ("p_display_condition_type", cond_type),
            ("p_ajax_enabled", "Y"), ("p_lazy_loading", False),
            ("p_query_row_template", self.t(row_template)), ("p_query_num_rows", rows),
            ("p_query_options", "DERIVED_REPORT_COLUMNS"), ("p_query_no_data_found", no_data),
            ("p_query_num_rows_type", pagination), ("p_pagination_display_position", "BOTTOM_RIGHT"),
            ("p_csv_output", "N"), ("p_prn_output", "N"), ("p_sort_null", "L"), ("p_plug_query_strip_html", "N")])
        for i, c in enumerate(cols, 1):
            o.call("wwv_flow_imp_page.create_report_columns", [
                ("p_id", Ref(self.id())), ("p_query_column_id", i), ("p_column_alias", c["name"]),
                ("p_column_display_sequence", i * 10), ("p_column_heading", c.get("label", c["name"])),
                ("p_use_as_row_header", "N"), ("p_column_format", c.get("format")),
                ("p_column_link", c.get("link")), ("p_column_linktext", c.get("linktext")),
                ("p_heading_alignment", "LEFT"), ("p_disable_sort_column", "Y" if c.get("nosort") else "N"),
                ("p_hidden_column", "Y" if c.get("hidden") else None),
                ("p_display_as", "TEXT_FROM_LOV_ESC" if c.get("lov") else None),
                ("p_named_lov", Ref(c["lov"]) if c.get("lov") else None),
                ("p_derived_column", "N"), ("p_include_in_export", "Y")])
        return rid

    # ------------------------------------------------------------- pages
    def chat_children(self, e):
        return [k for k in self.a.entities if k.parent and k.parent["entity"] == e.name and k.raw.get("chat")]

    def list_cols(self, e):
        cols = [{"name": e.pk, "label": "ID", "type": "number", "hidden": True}]
        for c in e.columns:
            if not c.list:
                continue
            if c.type == "ref":
                cols.append({"name": c.name + "_DSP", "label": c.label})
            elif c.type == "enum":
                cols.append({"name": c.name, "label": c.label, "lov": self.lov["%s.%s" % (e.name, c.name)][0]})
            elif c.type == "yn":
                cols.append({"name": c.name, "label": c.label, "lov": self.lov["YN"][0]})
            elif c.type == "date":
                cols.append({"name": c.name, "label": c.label, "type": "date"})
            elif c.type in ("number", "int", "money", "qty", "pct"):
                cols.append({"name": c.name, "label": c.label, "type": "number"})
            else:
                cols.append({"name": c.name, "label": c.label})
        return cols

    def list_page(self, e):
        self.page(e.list_page, e.label_plural, e.list_alias, e.group, e.view_auth, help_text=e.help)
        self.breadcrumb_region()
        cols = self.list_cols(e)
        exprs = [c["name"].lower() for c in cols]
        for k in self.chat_children(e):
            # REQ-4.17: jumlah pesan diskusi (komentar, tanpa pesan sistem)
            cols.append({"name": "DISKUSI", "label": "Diskusi", "type": "number"})
            exprs.append("(select count(*) from %s n where n.%s = t.%s and n.note_type = 'COMMENT') diskusi"
                         % (k.table, k.parent["column"].lower(), e.pk.lower()))
        sql = "select " + "\n      ,".join(exprs) + "\n  from %s_v t" % e.table
        link = "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:RP:P%d_%s:\\#%s#\\" % (e.form_page, e.form_page, e.pk, e.pk)
        btn = []
        if "add" in e.operations:
            btn.append({"name": "CREATE", "label": "Create", "auth": e.auth,
                        "url": "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:%d::" % (e.form_page, e.form_page)})
        rid = self.ir(e.label_plural, sql, cols, pk=e.pk, link=link, buttons=btn, auth_link=e.auth)
        self.refresh_on_dialog_close([rid], trigger_region=rid)
        self.end_page()

    def form_page(self, e):
        a = self.a
        pg = e.form_page
        self.page(pg, e.label, e.form_alias, e.group, e.auth, modal=True,
                  width="900" if e.form_style == "modal" else "600")
        o = self.o
        reg, btns = self.id(), self.id()
        ops = "".join({"add": "i", "update": "u", "delete": "d"}[x] for x in e.operations)
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(reg)), ("p_plug_name", e.label), ("p_region_template_options", "#DEFAULT#:t-Region--hideHeader:t-Region--noBorder"),
            ("p_plug_template", self.t("region/standard")), ("p_plug_display_sequence", 10),
            ("p_query_type", "TABLE"), ("p_query_table", e.table.upper()), ("p_include_rowid_column", False),
            ("p_is_editable", True), ("p_edit_operations", ":".join(ops)), ("p_lost_update_check_type", "VALUES"),
            ("p_plug_source_type", "NATIVE_FORM")])
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(btns)), ("p_plug_name", "Buttons"), ("p_region_template_options", "#DEFAULT#"),
            ("p_plug_template", self.t("region/buttons_container")), ("p_plug_display_sequence", 20),
            ("p_plug_display_point", "REGION_POSITION_03"), ("p_attribute_01", "N"), ("p_attribute_02", "HTML")])
        pk_item = self.P(pg, e.pk)
        cancel = self.id()
        o.call("wwv_flow_imp_page.create_page_button", [
            ("p_id", Ref(cancel)), ("p_button_sequence", 10), ("p_button_plug_id", Ref(btns)),
            ("p_button_name", "CANCEL"), ("p_button_action", "DEFINED_BY_DA"),
            ("p_button_template_options", "#DEFAULT#"), ("p_button_template_id", self.t("button/text")),
            ("p_button_image_alt", "Cancel"), ("p_button_position", "CLOSE"), ("p_button_execute_validations", "N")])
        if "d" in ops:
            o.call("wwv_flow_imp_page.create_page_button", [
                ("p_id", Ref(self.id())), ("p_button_sequence", 20), ("p_button_plug_id", Ref(btns)),
                ("p_button_name", "DELETE"), ("p_button_action", "SUBMIT"),
                ("p_button_template_options", "#DEFAULT#:t-Button--danger:t-Button--simple"),
                ("p_button_template_id", self.t("button/text")), ("p_button_image_alt", "Delete"),
                ("p_button_position", "DELETE"), ("p_button_execute_validations", "N"),
                ("p_confirm_message", "&APP_TEXT$DELETE_MSG!RAW."), ("p_confirm_style", "danger"),
                ("p_button_condition", pk_item), ("p_button_condition_type", "ITEM_IS_NOT_NULL"),
                ("p_database_action", "DELETE")])
        if "u" in ops:
            o.call("wwv_flow_imp_page.create_page_button", [
                ("p_id", Ref(self.id())), ("p_button_sequence", 30), ("p_button_plug_id", Ref(btns)),
                ("p_button_name", "SAVE"), ("p_button_action", "SUBMIT"), ("p_button_template_options", "#DEFAULT#"),
                ("p_button_template_id", self.t("button/text")), ("p_button_is_hot", "Y"),
                ("p_button_image_alt", "Apply Changes"), ("p_button_position", "NEXT"),
                ("p_button_condition", pk_item), ("p_button_condition_type", "ITEM_IS_NOT_NULL"),
                ("p_database_action", "UPDATE")])
        if "i" in ops:
            o.call("wwv_flow_imp_page.create_page_button", [
                ("p_id", Ref(self.id())), ("p_button_sequence", 40), ("p_button_plug_id", Ref(btns)),
                ("p_button_name", "CREATE"), ("p_button_action", "SUBMIT"), ("p_button_template_options", "#DEFAULT#"),
                ("p_button_template_id", self.t("button/text")), ("p_button_is_hot", "Y"),
                ("p_button_image_alt", "Create"), ("p_button_position", "NEXT"),
                ("p_button_condition", pk_item), ("p_button_condition_type", "ITEM_IS_NULL"),
                ("p_database_action", "INSERT")])
        item_ids = {}
        pid = self.id()
        item_ids[e.pk] = pid
        o.call("wwv_flow_imp_page.create_page_item", [
            ("p_id", Ref(pid)), ("p_name", pk_item), ("p_source_data_type", "NUMBER"), ("p_is_primary_key", True),
            ("p_item_sequence", 10), ("p_item_plug_id", Ref(reg)), ("p_item_source_plug_id", Ref(reg)),
            ("p_use_cache_before_default", "NO"), ("p_source", e.pk), ("p_source_type", "REGION_SOURCE_COLUMN"),
            ("p_display_as", "NATIVE_HIDDEN"), ("p_is_persistent", "N"), ("p_protection_level", "S"),
            ("p_attribute_01", "Y")])
        seq = 10
        for c in e.columns:
            if c.form == "none" or c.virtual:
                continue
            seq += 10
            iid = self.id()
            item_ids[c.name] = iid
            name = self.P(pg, c.name)
            dtype = {"date": "DATE"}.get(c.type, "NUMBER" if c.type in ("number", "int", "money", "qty", "pct", "ref") else "VARCHAR2")
            base = [("p_id", Ref(iid)), ("p_name", name), ("p_source_data_type", dtype),
                    ("p_is_required", True if (c.required and c.form == "edit") else None),
                    ("p_item_sequence", seq), ("p_item_plug_id", Ref(reg)), ("p_item_source_plug_id", Ref(reg)),
                    ("p_use_cache_before_default", "NO")]
            default = []
            if c.default_sql:
                default = [("p_item_default", c.default_sql), ("p_item_default_type", "SQL_QUERY")]
            elif c.default is not None and c.type not in ("date",):
                default = [("p_item_default", str(c.default))]
            common_tail = [("p_source", c.name), ("p_source_type", "REGION_SOURCE_COLUMN")]
            tmpl = self.t("label/required_floating" if (c.required and c.form == "edit") else "label/optional_floating")
            if c.form == "hidden":
                o.call("wwv_flow_imp_page.create_page_item", base + default + common_tail + [
                    ("p_display_as", "NATIVE_HIDDEN"), ("p_is_persistent", "N"), ("p_protection_level", "S"),
                    ("p_attribute_01", "Y")])
                continue
            if c.form == "display":
                o.call("wwv_flow_imp_page.create_page_item", base + [("p_prompt", c.label)] + common_tail + [
                    ("p_is_query_only", True),
                    ("p_display_as", "NATIVE_DISPLAY_ONLY"), ("p_field_template", self.t("label/optional_floating")),
                    ("p_item_template_options", "#DEFAULT#"), ("p_is_persistent", "N"),
                    ("p_attribute_01", "Y"), ("p_attribute_02", "VALUE"), ("p_attribute_04", "Y"),
                    ("p_attribute_05", "PLAIN")])
                continue
            extra = []
            if c.type in ("text", "code"):
                extra = [("p_display_as", "NATIVE_TEXT_FIELD"), ("p_cSize", 60), ("p_cMaxlength", c.maxlen),
                         ("p_attribute_01", "N"), ("p_attribute_02", "N"),
                         ("p_attribute_04", {"email": "EMAIL", "url": "URL", "phone": "TEL"}.get(c.semantic, "TEXT")),
                         ("p_attribute_05", "BOTH")]
            elif c.type == "textarea":
                extra = [("p_display_as", "NATIVE_TEXTAREA"), ("p_cSize", 60), ("p_cMaxlength", c.maxlen),
                         ("p_cHeight", 5 if (c.maxlen or 0) >= 2000 else 3),
                         ("p_attribute_01", "Y"), ("p_attribute_02", "N"), ("p_attribute_03", "N"),
                         ("p_attribute_04", "BOTH")]
            elif c.type in ("number", "int", "money", "qty", "pct"):
                extra = [("p_display_as", "NATIVE_NUMBER_FIELD"), ("p_cSize", 30),
                         ("p_attribute_01", str(c.min) if c.min is not None else None),
                         ("p_attribute_02", str(c.max) if c.max is not None else None),
                         ("p_attribute_03", "right"), ("p_attribute_04", "decimal")]
            elif c.type == "date":
                extra = [("p_format_mask", "DD-MON-YYYY"), ("p_display_as", "NATIVE_DATE_PICKER_APEX"),
                         ("p_cSize", 30), ("p_attribute_01", "N"), ("p_attribute_02", "POPUP"),
                         ("p_attribute_03", "NONE"), ("p_attribute_06", "NONE"), ("p_attribute_09", "N"),
                         ("p_attribute_11", "Y"), ("p_attribute_12", "MONTH-PICKER:YEAR-PICKER:TODAY-BUTTON"),
                         ("p_attribute_13", "VISIBLE"), ("p_attribute_15", "FOCUS")]
            elif c.type == "yn":
                extra = [("p_display_as", "NATIVE_YES_NO"), ("p_attribute_01", "APPLICATION")]
                default = [("p_item_default", c.default or "Y")]
            elif c.type == "enum":
                lid, lname = self.lov["%s.%s" % (e.name, c.name)]
                extra = [("p_display_as", "NATIVE_SELECT_LIST"), ("p_named_lov", lname),
                         ("p_lov_display_null", None if c.required else "YES"),
                         ("p_lov_null_text", None if c.required else "- Pilih -"),
                         ("p_cHeight", 1), ("p_attribute_01", "NONE"), ("p_attribute_02", "N")]
            elif c.type == "ref":
                if c.lov_sql:
                    q = self.sub_items(c.lov_sql, pg)
                    extra = [("p_display_as", "NATIVE_SELECT_LIST"), ("p_lov", q)]
                else:
                    extra = [("p_display_as", "NATIVE_SELECT_LIST"), ("p_named_lov", self.lov[specmod.ident(c.ref)][1])]
                extra += [("p_lov_display_null", "YES"), ("p_lov_null_text", "- Pilih -"),
                          ("p_lov_display_extra", "YES"), ("p_cHeight", 1)]
                if c.cascade:
                    extra += [("p_lov_cascade_parent_items", self.P(pg, specmod.ident(c.cascade))),
                              ("p_ajax_optimize_refresh", "Y")]
                extra += [("p_attribute_01", "NONE"), ("p_attribute_02", "N")]
            ro = []
            if c.readonly_when:
                ro = [("p_read_only_when", self.sub_items(c.readonly_when, pg)), ("p_read_only_when2", "PLSQL"),
                      ("p_read_only_when_type", "EXPRESSION")]
            o.call("wwv_flow_imp_page.create_page_item", base + [("p_prompt", c.label)] + default + common_tail
                   + [x for x in extra if x[0] == "p_display_as"] + [x for x in extra if x[0] != "p_display_as"]
                   + ro + [("p_field_template", tmpl), ("p_item_template_options", "#DEFAULT#"),
                           ("p_is_persistent", "N"), ("p_inline_help_text", c.help)])
        # validasi dari spec
        for i, v in enumerate(e.validations, 1):
            when = v.get("when", "CREATE,SAVE")
            o.call("wwv_flow_imp_page.create_page_validation", [
                ("p_id", Ref(self.id())), ("p_validation_name", v["name"]), ("p_validation_sequence", i * 10),
                ("p_validation", self.sub_items(v["expr"], pg)), ("p_validation2", "PLSQL"),
                ("p_validation_type", "EXPRESSION"), ("p_error_message", v["message"]),
                ("p_validation_condition", when), ("p_validation_condition_type", "REQUEST_IN_CONDITION"),
                ("p_associated_item", Ref(item_ids[specmod.ident(v["item"])]) if v.get("item") else None),
                ("p_error_display_location", "INLINE_WITH_FIELD_AND_NOTIFICATION")])
        ev = self.id()
        o.call("wwv_flow_imp_page.create_page_da_event", [
            ("p_id", Ref(ev)), ("p_name", "Cancel Dialog"), ("p_event_sequence", 10),
            ("p_triggering_element_type", "BUTTON"), ("p_triggering_button_id", Ref(cancel)),
            ("p_bind_type", "bind"), ("p_execution_type", "IMMEDIATE"), ("p_bind_event_type", "click")])
        o.call("wwv_flow_imp_page.create_page_da_action", [
            ("p_id", Ref(self.id())), ("p_event_id", Ref(ev)), ("p_event_result", "TRUE"), ("p_action_sequence", 10),
            ("p_execute_on_page_init", "N"), ("p_action", "NATIVE_DIALOG_CANCEL")])
        for seqp, point, ptype, pname, attrs in (
                (10, "AFTER_HEADER", "NATIVE_FORM_INIT", "Initialize form %s" % e.label, []),
                (10, "AFTER_SUBMIT", "NATIVE_FORM_DML", "Process form %s" % e.label,
                 [("p_attribute_01", "REGION_SOURCE"), ("p_attribute_05", "Y"), ("p_attribute_06", "N"),
                  ("p_attribute_08", "N")]),
                (20, "AFTER_SUBMIT", "NATIVE_CLOSE_WINDOW", "Close Dialog", [])):
            pid2 = self.id()
            o.call("wwv_flow_imp_page.create_page_process", [
                ("p_id", Ref(pid2)), ("p_process_sequence", seqp), ("p_process_point", point),
                ("p_region_id", Ref(reg) if ptype != "NATIVE_CLOSE_WINDOW" else None),
                ("p_process_type", ptype), ("p_process_name", pname)] + attrs + [
                ("p_error_display_location", "INLINE_IN_NOTIFICATION"), ("p_internal_uid", pid2)])
        self.end_page()

    def workspace_page(self, e):
        a = self.a
        w = e.workspace
        pg = w["page"]
        kids = [c for c in a.entities if c.parent and c.parent["entity"] == e.name]
        chats = [k for k in kids if k.raw.get("chat")]
        js, css = self.chat_assets(pg, chats[0]) if chats else (None, None)
        self.page(pg, w["label"], w.get("alias") or specmod.kebab(w["label"]), e.group, e.view_auth,
                  js_onload=js, inline_css=css)
        self.breadcrumb_region()
        o = self.o
        sel = "P%d_%s" % (pg, e.pk)
        sel_id = self.id()
        num = e.document.number if e.document else next((c.name for c in e.columns if c.name.endswith("_NO")), e.pk)
        has_status = e.col("STATUS") is not None
        title_col = "TITLE" if e.col("TITLE") else None
        lcols = [{"name": e.pk, "hidden": True},
                 {"name": num, "label": e.col(num).label if e.col(num) else num,
                  "link": "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.::%s:#%s#" % (pg, sel, e.pk), "linktext": "#%s#" % num}]
        if title_col:
            lcols.append({"name": title_col, "label": e.col(title_col).label})
        if has_status:
            lcols.append({"name": "STATUS", "label": "Status", "lov": self.lov["%s.STATUS" % e.name][0]})
        list_sql = "select " + "\n      ,".join(c["name"].lower() for c in lcols) + "\n  from %s_v\n order by %s desc" % (e.table, e.pk.lower())
        lst = self.classic("Daftar %s" % e.label_plural, list_sql, lcols, 10, span=4, rows=20,
                           comp_opts="#DEFAULT#:t-Report--stretch:t-Report--rowHighlight:t-Report--inline")
        o.call("wwv_flow_imp_page.create_page_item", [
            ("p_id", Ref(sel_id)), ("p_name", sel), ("p_item_sequence", 10), ("p_item_plug_id", Ref(lst)),
            ("p_display_as", "NATIVE_HIDDEN"), ("p_protection_level", "S"), ("p_attribute_01", "Y")])
        # header: Value Attribute Pairs - Row butuh 1 baris per pasangan (label, nilai)
        pairs = []
        for c in e.columns:
            if c.type == "ref":
                expr = "t.%s_dsp" % c.name.lower()
            elif c.type == "enum":
                expr = "case t.%s %s end" % (c.name.lower(), " ".join(
                    "when '%s' then '%s'" % (k, v.replace("'", "''")) for k, v in c.values.items()))
            elif c.type == "yn":
                expr = "case t.%s when 'Y' then 'Ya' else 'Tidak' end" % c.name.lower()
            elif c.type == "date":
                expr = "to_char(t.%s, 'DD-MON-YYYY')" % c.name.lower()
            elif c.type in ("number", "int", "money", "qty", "pct"):
                expr = "to_char(t.%s)" % c.name.lower()
            else:
                expr = "t.%s" % c.name.lower()
            pairs.append((c.label, expr))
        union = "\n           union all ".join(
            "select '%s' lbl, %s val, %d seq from dual" % (lbl.replace("'", "''"), expr, i)
            for i, (lbl, expr) in enumerate(pairs, 1))
        aliases = [{"name": "LBL", "label": "Atribut", "nosort": True}, {"name": "VAL", "label": "Nilai", "nosort": True},
                   {"name": "SEQ", "hidden": True, "nosort": True}]
        right = self.id()
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(right)), ("p_plug_name", "Detail"), ("p_region_template_options", "#DEFAULT#"),
            ("p_plug_template", self.t("region/blank_with_attributes")), ("p_plug_display_sequence", 20),
            ("p_plug_new_grid_row", False), ("p_plug_grid_column_span", 8),
            ("p_attribute_01", "N"), ("p_attribute_02", "HTML")])
        hsql = ("select x.lbl, x.val, x.seq\n  from %s_v t\n cross apply (%s) x\n where t.%s = :%s\n   and x.val is not null\n order by x.seq"
                % (e.table, union, e.pk.lower(), sel))
        hdr = self.classic(e.label, hsql, aliases, 10, parent=right, row_template="report/value_attribute_pairs_row",
                           cond_item=sel, cond_type="ITEM_IS_NOT_NULL", rows=100,
                           comp_opts="#DEFAULT#:t-AVPList--leftAligned")
        o.call("wwv_flow_imp_page.create_page_button", [
            ("p_id", Ref(self.id())), ("p_button_sequence", 10), ("p_button_plug_id", Ref(hdr)), ("p_button_name", "EDIT"),
            ("p_button_action", "REDIRECT_PAGE"), ("p_button_template_options", "#DEFAULT#"),
            ("p_button_template_id", self.t("button/text")), ("p_button_image_alt", "Edit"), ("p_button_position", "EDIT"),
            ("p_button_redirect_url", "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:%d:P%d_%s:&%s." % (e.form_page, e.form_page, e.form_page, e.pk, sel)),
            ("p_security_scheme", self.scheme(e.auth))])
        empty = self.id()
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(empty)), ("p_plug_name", e.label), ("p_parent_plug_id", Ref(right)),
            ("p_region_template_options", "#DEFAULT#"),
            ("p_plug_template", self.t("region/standard")), ("p_plug_display_sequence", 20),
            ("p_plug_source", "<p>Pilih %s di daftar kiri untuk melihat detail dan %s.</p>" % (
                e.label, ", ".join(k.label_plural for k in kids) or "detail")),
            ("p_plug_display_condition_type", "ITEM_IS_NULL"), ("p_plug_display_when_condition", sel),
            ("p_attribute_01", "N"), ("p_attribute_02", "HTML")])
        refresh = [hdr]
        for k in kids:
            if k.raw.get("chat"):
                refresh.append(self.chat_region(e, k, pg, sel, right))
                continue
            kc = [{"name": k.pk, "hidden": True}]
            first = True
            for c in k.columns:
                if c.name == k.parent["column"] or not c.list:
                    continue
                d = {"name": c.name, "label": c.label}
                if c.type == "ref":
                    d["name"] = c.name + "_DSP"
                if c.type == "enum":
                    d["lov"] = self.lov["%s.%s" % (k.name, c.name)][0]
                if c.type == "date":
                    d["format"] = "DD-MON-YYYY"
                if first:
                    d["link"] = "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:%d:P%d_%s:#%s#" % (k.form_page, k.form_page, k.form_page, k.pk, k.pk)
                    d["linktext"] = "#%s#" % d["name"]
                    first = False
                kc.append(d)
            ksql = "select " + "\n      ,".join(c["name"].lower() for c in kc) + "\n  from %s_v\n where %s = :%s\n order by %s desc" % (
                k.table, k.parent["column"].lower(), sel, k.pk.lower())
            kr = self.classic(k.label_plural, ksql, kc, 30, parent=right, cond_item=sel, cond_type="ITEM_IS_NOT_NULL",
                              rows=50, comp_opts="#DEFAULT#:t-Report--stretch:t-Report--rowHighlight")
            # tambah hanya bila status induk diizinkan
            cond = None
            if has_status and k.parent.get("lock_unless"):
                allowed = ", ".join("'%s'" % s for s in k.parent["lock_unless"])
                cond = "select 1\n  from %s\n where %s = :%s\n   and status in (%s)" % (e.table, e.pk.lower(), sel, allowed)
            o.call("wwv_flow_imp_page.create_page_button", [
                ("p_id", Ref(self.id())), ("p_button_sequence", 10), ("p_button_plug_id", Ref(kr)), ("p_button_name", "ADD_%s" % k.name),
                ("p_button_action", "REDIRECT_PAGE"), ("p_button_template_options", "#DEFAULT#"),
                ("p_button_template_id", self.t("button/text")), ("p_button_is_hot", "Y"), ("p_button_image_alt", "Tambah"),
                ("p_button_position", "EDIT"),
                ("p_button_redirect_url", "f?p=&APP_ID.:%d:&APP_SESSION.::&DEBUG.:%d:P%d_%s:&%s." % (
                    k.form_page, k.form_page, k.form_page, k.parent["column"], sel)),
                ("p_button_condition", cond), ("p_button_condition_type", "EXISTS" if cond else None),
                ("p_security_scheme", self.scheme(k.auth))])
            refresh.append(kr)
        refresh.append(lst)
        self.refresh_on_dialog_close(refresh)
        self.end_page()

    # ------------------------------------------------------------- diskusi (REQ-4.13, 4.14, 4.16)
    def chat_assets(self, pg, k):
        cfg = k.raw["chat"]
        sec = int(cfg.get("refresh_seconds", 20))
        js = """// Diskusi issue: auto-refresh, Ctrl+Enter untuk kirim, gulir ke pesan terakhir (REQ-4.14)
(function ($) {
   var chat = $('#lit-chat');
   if (!chat.length) { return; }
   function toBottom() {
      var body = chat.find('.t-Region-body');
      body.scrollTop(body.prop('scrollHeight'));
   }
   chat.on('apexafterrefresh', toBottom);
   toBottom();
   setInterval(function () {
      if (!document.hidden && $('#lit-chat').length) { apex.region('lit-chat').refresh(); }
   }, %d);
   $('#P%d_NEW_NOTE').on('keydown', function (e) {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $('#lit-send').trigger('click'); }
   });
})(apex.jQuery);""" % (sec * 1000, pg)
        css = """#lit-chat .t-Region-body { max-height: 460px; overflow-y: auto; }
#lit-chat .t-Comments-comment { white-space: pre-wrap; word-break: break-word; }
#lit-chat .lit-chat-item.is-system .t-Comments-comment { font-style: italic; opacity: .85; }
#lit-chat .lit-chat-item.is-mine .t-Comments-comment { background-color: var(--ut-palette-primary-alt, #e8f1fb); }
#lit-chat .t-Comments-actions .t-Button { padding: 0 4px; }
#lit-compose .t-Form-inputContainer textarea { min-height: 64px; }"""
        return js, css

    def chat_region(self, e, k, pg, sel, parent):
        a = self.a
        o = self.o
        cfg = k.raw["chat"]
        view = cfg["view"].lower()
        view = view if view.startswith(a.prefix) else "%s_%s" % (a.prefix, view)
        cols = ["COMMENT_MODIFIERS", "ICON_MODIFIER", "USER_ICON", "USER_NAME", "COMMENT_DATE", "ACTIONS",
                "COMMENT_TEXT", "ATTRIBUTE_1", "ATTRIBUTE_2", "ATTRIBUTE_3", "ATTRIBUTE_4"]
        sql = ("select " + "\n      ,".join(c.lower() for c in cols)
               + "\n  from %s\n where %s = :%s\n order by created_on, %s" % (view, k.parent["column"].lower(), sel, k.pk.lower()))
        rid = self.id()
        o.call("wwv_flow_imp_page.create_report_region", [
            ("p_id", Ref(rid)), ("p_name", "Diskusi"), ("p_parent_plug_id", Ref(parent)),
            ("p_region_name", "lit-chat"), ("p_template", self.t("region/standard")), ("p_display_sequence", 30),
            ("p_icon_css_classes", "fa-comments-o"),
            ("p_region_template_options", "#DEFAULT#:t-Region--scrollBody"),
            ("p_component_template_options", "#DEFAULT#:t-Comments--chat"),
            ("p_display_point", "BODY"), ("p_source", sql), ("p_source_type", "NATIVE_SQL_REPORT"),
            ("p_query_type", "SQL"), ("p_display_when_condition", sel), ("p_display_condition_type", "ITEM_IS_NOT_NULL"),
            ("p_ajax_enabled", "Y"), ("p_lazy_loading", False),
            ("p_query_row_template", self.t("report/comments")), ("p_query_num_rows", 500),
            ("p_query_options", "DERIVED_REPORT_COLUMNS"),
            ("p_query_no_data_found", "Belum ada diskusi. Tulis pesan pertama di bawah."),
            ("p_query_num_rows_type", "NEXT_PREVIOUS_LINKS"), ("p_pagination_display_position", "BOTTOM_RIGHT"),
            ("p_csv_output", "N"), ("p_prn_output", "N"), ("p_sort_null", "L"), ("p_plug_query_strip_html", "N")])
        for i, c in enumerate(cols, 1):
            o.call("wwv_flow_imp_page.create_report_columns", [
                ("p_id", Ref(self.id())), ("p_query_column_id", i), ("p_column_alias", c),
                ("p_column_display_sequence", i * 10), ("p_column_heading", c.replace("_", " ").title()),
                ("p_use_as_row_header", "N"), ("p_heading_alignment", "LEFT"), ("p_disable_sort_column", "Y"),
                # USER_ICON & ACTIONS: HTML buatan view (tanpa input user); lainnya di-escape APEX
                ("p_display_as", "WITHOUT_MODIFICATION" if c in ("USER_ICON", "ACTIONS") else None),
                ("p_derived_column", "N"), ("p_include_in_export", "N")])
        # kotak ketik
        comp = self.id()
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(comp)), ("p_plug_name", "Tulis Pesan"), ("p_region_name", "lit-compose"),
            ("p_parent_plug_id", Ref(parent)), ("p_region_template_options", "#DEFAULT#:t-Region--hideHeader:t-Region--noBorder"),
            ("p_plug_template", self.t("region/standard")), ("p_plug_display_sequence", 40),
            ("p_plug_display_condition_type", "ITEM_IS_NOT_NULL"), ("p_plug_display_when_condition", sel),
            ("p_plug_required_role", self.scheme(k.auth)),
            ("p_attribute_01", "N"), ("p_attribute_02", "HTML")])
        note = "P%d_NEW_NOTE" % pg
        o.call("wwv_flow_imp_page.create_page_item", [
            ("p_id", Ref(self.id())), ("p_name", note), ("p_item_sequence", 10), ("p_item_plug_id", Ref(comp)),
            ("p_prompt", "Tulis pesan (Ctrl+Enter untuk kirim)"), ("p_display_as", "NATIVE_TEXTAREA"),
            ("p_cSize", 60), ("p_cMaxlength", 4000), ("p_cHeight", 3), ("p_colspan", 10),
            ("p_field_template", self.t("label/optional_floating")), ("p_item_template_options", "#DEFAULT#"),
            ("p_is_persistent", "N"), ("p_attribute_01", "Y"), ("p_attribute_02", "N"), ("p_attribute_03", "N"),
            ("p_attribute_04", "BOTH")])
        send = self.id()
        o.call("wwv_flow_imp_page.create_page_button", [
            ("p_id", Ref(send)), ("p_button_sequence", 20), ("p_button_plug_id", Ref(comp)), ("p_button_name", "KIRIM"),
            ("p_button_static_id", "lit-send"), ("p_button_action", "DEFINED_BY_DA"),
            ("p_button_template_options", "#DEFAULT#:t-Button--iconLeft:t-Button--stretch"),
            ("p_button_template_id", self.t("button/text_with_icon")), ("p_button_is_hot", "Y"),
            ("p_button_image_alt", "Kirim"), ("p_button_position", "BODY"), ("p_icon_css_classes", "fa-send"),
            ("p_grid_new_row", "N"), ("p_grid_new_column", "Y"), ("p_grid_column_span", 2)])
        # DA kirim: simpan (AJAX) -> kosongkan -> refresh
        ev = self.id()
        o.call("wwv_flow_imp_page.create_page_da_event", [
            ("p_id", Ref(ev)), ("p_name", "Kirim pesan"), ("p_event_sequence", 20),
            ("p_triggering_element_type", "BUTTON"), ("p_triggering_button_id", Ref(send)),
            ("p_bind_type", "bind"), ("p_execution_type", "IMMEDIATE"), ("p_bind_event_type", "click")])
        o.call("wwv_flow_imp_page.create_page_da_action", [
            ("p_id", Ref(self.id())), ("p_event_id", Ref(ev)), ("p_event_result", "TRUE"), ("p_action_sequence", 10),
            ("p_execute_on_page_init", "N"), ("p_action", "NATIVE_EXECUTE_PLSQL_CODE"),
            ("p_attribute_01", "declare\n   l_id number;\nbegin\n   l_id := %s(:%s, :%s);\nend;" % (cfg["post"], sel, note)),
            ("p_attribute_02", "%s,%s" % (sel, note)), ("p_attribute_05", "PLSQL"), ("p_wait_for_result", "Y")])
        o.call("wwv_flow_imp_page.create_page_da_action", [
            ("p_id", Ref(self.id())), ("p_event_id", Ref(ev)), ("p_event_result", "TRUE"), ("p_action_sequence", 20),
            ("p_execute_on_page_init", "N"), ("p_action", "NATIVE_CLEAR"),
            ("p_affected_elements_type", "ITEM"), ("p_affected_elements", note)])
        o.call("wwv_flow_imp_page.create_page_da_action", [
            ("p_id", Ref(self.id())), ("p_event_id", Ref(ev)), ("p_event_result", "TRUE"), ("p_action_sequence", 30),
            ("p_execute_on_page_init", "N"), ("p_action", "NATIVE_REFRESH"),
            ("p_affected_elements_type", "REGION"), ("p_affected_region_id", Ref(rid))])
        # hapus pesan sendiri (AJAX callback; aturan dicek di trigger)
        proc = self.id()
        o.call("wwv_flow_imp_page.create_page_process", [
            ("p_id", Ref(proc)), ("p_process_sequence", 10), ("p_process_point", "ON_DEMAND"),
            ("p_process_type", "NATIVE_PLSQL"), ("p_process_name", "DELETE_NOTE"),
            ("p_process_sql_clob", "begin\n   %s(to_number(apex_application.g_x01));\n"
                                   "   apex_json.open_object;\n   apex_json.write('ok', true);\n   apex_json.close_object;\nend;" % cfg["delete"]),
            ("p_process_clob_language", "PLSQL"), ("p_security_scheme", self.scheme(k.auth)), ("p_internal_uid", proc)])
        ev2 = self.id()
        o.call("wwv_flow_imp_page.create_page_da_event", [
            ("p_id", Ref(ev2)), ("p_name", "Hapus pesan"), ("p_event_sequence", 30),
            ("p_triggering_element_type", "JQUERY_SELECTOR"), ("p_triggering_element", ".js-lit-delete-note"),
            ("p_bind_type", "live"), ("p_bind_delegate_to_selector", "#lit-chat"),
            ("p_execution_type", "IMMEDIATE"), ("p_bind_event_type", "click")])
        o.call("wwv_flow_imp_page.create_page_da_action", [
            ("p_id", Ref(self.id())), ("p_event_id", Ref(ev2)), ("p_event_result", "TRUE"), ("p_action_sequence", 10),
            ("p_execute_on_page_init", "N"), ("p_action", "NATIVE_JAVASCRIPT_CODE"),
            ("p_attribute_01", """var id = $(this.triggeringElement).data('note-id');
apex.message.confirm('Hapus pesan ini?', function (ok) {
   if (!ok) { return; }
   apex.server.process('DELETE_NOTE', { x01: id }).done(function () {
      apex.region('lit-chat').refresh();
   }).fail(function (jqXHR) {
      var msg = (jqXHR.responseJSON && jqXHR.responseJSON.error) || 'Pesan tidak dapat dihapus.';
      apex.message.clearErrors();
      apex.message.showErrors([{ type: 'error', location: 'page', message: msg, unsafe: true }]);
   });
});""")])
        return rid

    def report_page(self, r):
        self.page(r.page, r.title, r.alias, r.group, r.auth, help_text=r.help)
        self.breadcrumb_region()
        cols = [{"name": c["name"], "label": c["label"], "type": {"money": "number", "qty": "number", "pct": "number"}.get(c.get("type"), c.get("type")),
                 "hidden": c.get("type") == "hidden"} for c in r.columns]
        sql = "select " + "\n      ,".join(c["name"].lower() for c in cols) + "\n  from %s" % r.view
        if r.sort:
            sql += "\n order by %s" % r.sort.lower()
        self.ir(r.title, sql, cols)
        self.end_page()

    def home(self):
        a = self.a
        d = a.dashboard
        self.page(100, "Home", "home", "home", "app-users", step_title=a.name)
        o = self.o
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(self.id())), ("p_plug_name", d.get("title", a.name)),
            ("p_region_template_options", "#DEFAULT#"), ("p_plug_template", self.t("region/hero")),
            ("p_plug_display_sequence", 10), ("p_plug_display_point", "REGION_POSITION_01"),
            ("p_plug_source", d.get("subtitle", a.description)), ("p_attribute_01", "N"), ("p_attribute_02", "HTML")])
        kpis = d.get("kpis", [])
        if kpis:
            parts = ["(%s) k%d" % (k["sql"], i) for i, k in enumerate(kpis, 1)]
            sql = "select " + "\n      ,".join(parts) + "\n  from dual"
            cols = [{"name": "K%d" % i, "label": k["label"]} for i, k in enumerate(kpis, 1)]
            ncol = 4 if len(kpis) >= 4 else len(kpis)
            self.classic("Ringkasan", sql, cols, 20, row_template="report/badge_list",
                         region_opts="#DEFAULT#:t-Region--hideHeader:t-Region--noBorder",
                         comp_opts="#DEFAULT#:t-BadgeList--large:t-BadgeList--cols t-BadgeList--%dcols:t-BadgeList--dash" % ncol,
                         rows=1)
        for ci, ch in enumerate(d.get("charts", []), 1):
            rid, cid = self.id(), self.id()
            o.call("wwv_flow_imp_page.create_page_plug", [
                ("p_id", Ref(rid)), ("p_plug_name", ch["title"]), ("p_region_template_options", "#DEFAULT#"),
                ("p_plug_template", self.t("region/standard")), ("p_plug_display_sequence", 30 + ci * 10),
                ("p_plug_new_grid_row", True if ci == 1 else False), ("p_plug_grid_column_span", 6),
                ("p_plug_source_type", "NATIVE_JET_CHART")])
            pie = ch.get("type") == "pie"
            o.call("wwv_flow_imp_page.create_jet_chart", [
                ("p_id", Ref(cid)), ("p_region_id", Ref(rid)), ("p_chart_type", "pie" if pie else "bar"),
                ("p_height", "320"), ("p_animation_on_display", "auto"), ("p_animation_on_data_change", "auto"),
                ("p_orientation", "vertical" if pie else "horizontal"), ("p_data_cursor", "auto"),
                ("p_data_cursor_behavior", "auto"), ("p_hover_behavior", "dim"), ("p_stack", "off"),
                ("p_stack_label", "off"), ("p_connect_nulls", "Y"), ("p_value_position", "auto"),
                ("p_sorting", "label-asc"), ("p_fill_multi_series_gaps", True), ("p_zoom_and_scroll", "off"),
                ("p_tooltip_rendered", "Y"), ("p_show_series_name", False), ("p_show_group_name", True),
                ("p_show_value", True), ("p_show_label", True), ("p_legend_rendered", "on" if pie else "off"),
                ("p_legend_position", "auto"), ("p_overview_rendered", "off"),
                ("p_horizontal_grid", "auto"), ("p_vertical_grid", "auto"),
                ("p_pie_other_threshold", 0 if pie else None), ("p_pie_selection_effect", "highlight" if pie else None)])
            for si, s in enumerate(ch.get("series", []), 1):
                o.call("wwv_flow_imp_page.create_jet_chart_series", [
                    ("p_id", Ref(self.id())), ("p_chart_id", Ref(cid)), ("p_seq", si * 10), ("p_name", s["name"]),
                    ("p_data_source_type", "SQL"),
                    ("p_data_source", "select label, value\n  from %s_dash_c%d_s%d_v" % (a.prefix, ci, si)),
                    ("p_items_value_column_name", "VALUE"), ("p_items_label_column_name", "LABEL"),
                    ("p_assigned_to_y2", "off"), ("p_items_label_rendered", pie),
                    ("p_items_label_display_as", "PERCENT" if pie else None),
                    ("p_threshold_display", "onIndicator")])
            if not pie:
                for ax in ("x", "y"):
                    o.call("wwv_flow_imp_page.create_jet_chart_axis", [
                        ("p_id", Ref(self.id())), ("p_chart_id", Ref(cid)), ("p_axis", ax), ("p_is_rendered", "on"),
                        ("p_format_scaling", "auto"), ("p_scaling", "linear"), ("p_baseline_scaling", "zero"),
                        ("p_major_tick_rendered", "on" if ax == "y" else "auto"), ("p_minor_tick_rendered", "off" if ax == "y" else "auto"),
                        ("p_tick_label_rendered", "on"), ("p_tick_label_rotation", "auto"), ("p_tick_label_position", "outside")])
        self.end_page()

    def admin_pages(self):
        a = self.a
        self.page(500, "Users & Roles", "users-roles", "administration", "admin-rights")
        self.breadcrumb_region()
        cols = [{"name": "USER_ROLE_ID", "label": "ID", "type": "number", "hidden": True},
                {"name": "USERNAME", "label": "Username"}, {"name": "ROLE_CODE", "label": "Kode Role"},
                {"name": "ROLE_NAME", "label": "Role"}, {"name": "CREATED_BY", "label": "Dibuat Oleh"},
                {"name": "CREATED_ON", "label": "Dibuat", "type": "date"}]
        sql = "select " + "\n      ,".join(c["name"].lower() for c in cols) + "\n  from %s_user_roles_v" % a.prefix
        rid = self.ir("Users & Roles", sql, cols, pk="USER_ROLE_ID",
                      link="f?p=&APP_ID.:501:&APP_SESSION.::&DEBUG.:RP:P501_USER_ROLE_ID:\\#USER_ROLE_ID#\\",
                      buttons=[{"name": "CREATE", "label": "Create", "url": "f?p=&APP_ID.:501:&APP_SESSION.::&DEBUG.:501::"}])
        self.refresh_on_dialog_close([rid], trigger_region=rid)
        self.end_page()
        # form user role (pakai mesin form entitas)
        raw = {"name": "USER_ROLES", "label": "User Role", "label_plural": "Users & Roles", "pk": "USER_ROLE_ID",
               "group": "administration", "pages": [500, 501], "auth": "admin-rights", "list_alias": "users-roles",
               "form_alias": "user-role", "display": "username", "operations": ["add", "update", "delete"],
               "columns": [
                   {"name": "USERNAME", "type": "text", "label": "Username (APEX)", "required": True, "size": 255,
                    "help": "Huruf besar, sama dengan akun APEX workspace."},
                   {"name": "ROLE_CODE", "type": "ref", "ref": "ROLES", "label": "Role", "required": True}]}
        e = specmod.Entity(raw, a)
        e.columns[1].lov_sql = None
        self.lov.setdefault("ROLES", self.lov["ROLES"])
        e.table = "%s_user_roles" % a.prefix
        self.form_page(e)

    def login(self):
        a = self.a
        o = self.o
        o.prompt("pages/page_09999")
        lp, reg, user, pwd, rem = (self.id() for _ in range(5))
        o.raw("begin")
        o.call("wwv_flow_imp_page.create_page", [
            ("p_id", 9999), ("p_name", "Login Page"), ("p_alias", "LOGIN"), ("p_step_title", "%s - Log In" % a.name),
            ("p_warn_on_unsaved_changes", "N"), ("p_first_item", "AUTO_FIRST_ITEM"), ("p_autocomplete_on_off", "OFF"),
            ("p_step_template", self.t("page/login")), ("p_page_template_options", "#DEFAULT#"),
            ("p_page_is_public_y_n", "Y"), ("p_protection_level", "C"),
            ("p_last_updated_by", "PANDAWA"), ("p_last_upd_yyyymmddhh24miss", "20261201000000")])
        o.call("wwv_flow_imp_page.create_page_plug", [
            ("p_id", Ref(reg)), ("p_plug_name", a.name), ("p_region_template_options", "#DEFAULT#"),
            ("p_plug_template", self.t("region/login")), ("p_plug_display_sequence", 10),
            ("p_region_image", "#APP_FILES#icons/app-icon-512.png"), ("p_attribute_01", "N"),
            ("p_attribute_02", "HTML"), ("p_attribute_03", "Y")])
        o.call("wwv_flow_imp_page.create_page_button", [
            ("p_id", Ref(lp)), ("p_button_sequence", 40), ("p_button_plug_id", Ref(reg)), ("p_button_name", "LOGIN"),
            ("p_button_action", "SUBMIT"), ("p_button_template_options", "#DEFAULT#"),
            ("p_button_template_id", self.t("button/text")), ("p_button_is_hot", "Y"), ("p_button_image_alt", "Sign In"),
            ("p_button_position", "NEXT"), ("p_button_alignment", "LEFT"), ("p_grid_new_row", "Y"),
            ("p_grid_new_column", "Y")])
        ft = self.t("label/optional_floating")
        o.call("wwv_flow_imp_page.create_page_item", [
            ("p_id", Ref(user)), ("p_name", "P9999_USERNAME"), ("p_item_sequence", 10), ("p_item_plug_id", Ref(reg)),
            ("p_prompt", "Username"), ("p_placeholder", "Username"), ("p_display_as", "NATIVE_TEXT_FIELD"),
            ("p_cSize", 40), ("p_cMaxlength", 100), ("p_tag_attributes", 'autocomplete="username"'),
            ("p_label_alignment", "RIGHT"), ("p_field_template", ft), ("p_item_icon_css_classes", "fa-user"),
            ("p_item_template_options", "#DEFAULT#"), ("p_is_persistent", "N"), ("p_attribute_01", "N"),
            ("p_attribute_02", "N"), ("p_attribute_03", "N"), ("p_attribute_04", "TEXT"), ("p_attribute_05", "NONE")])
        o.call("wwv_flow_imp_page.create_page_item", [
            ("p_id", Ref(pwd)), ("p_name", "P9999_PASSWORD"), ("p_item_sequence", 20), ("p_item_plug_id", Ref(reg)),
            ("p_prompt", "Password"), ("p_placeholder", "Password"), ("p_display_as", "NATIVE_PASSWORD"),
            ("p_cSize", 40), ("p_cMaxlength", 100), ("p_tag_attributes", 'autocomplete="current-password"'),
            ("p_label_alignment", "RIGHT"), ("p_field_template", ft), ("p_item_icon_css_classes", "fa-key"),
            ("p_item_template_options", "#DEFAULT#"), ("p_is_persistent", "N"), ("p_attribute_01", "Y")])
        o.call("wwv_flow_imp_page.create_page_item", [
            ("p_id", Ref(rem)), ("p_name", "P9999_REMEMBER"), ("p_item_sequence", 30), ("p_item_plug_id", Ref(reg)),
            ("p_prompt", "Remember username"), ("p_display_as", "NATIVE_SINGLE_CHECKBOX"),
            ("p_label_alignment", "RIGHT"), ("p_display_when", "apex_authentication.persistent_cookies_enabled"),
            ("p_display_when2", "PLSQL"), ("p_display_when_type", "EXPRESSION"), ("p_field_template", ft),
            ("p_item_template_options", "#DEFAULT#"), ("p_escape_on_http_output", "N"), ("p_attribute_01", "Y")])

        def invoke(seq, name, method, params):
            pid = self.id()
            o.call("wwv_flow_imp_page.create_page_process", [
                ("p_id", Ref(pid)), ("p_process_sequence", seq), ("p_process_point", "AFTER_SUBMIT"),
                ("p_process_type", "NATIVE_INVOKE_API"), ("p_process_name", name), ("p_attribute_01", "PLSQL_PACKAGE"),
                ("p_attribute_03", "APEX_AUTHENTICATION"), ("p_attribute_04", method),
                ("p_error_display_location", "INLINE_IN_NOTIFICATION"), ("p_internal_uid", pid)])
            for i, (pn, dt, vt, val, has_def) in enumerate(params, 1):
                o.call("wwv_flow_imp_shared.create_invokeapi_comp_param", [
                    ("p_id", Ref(self.id())), ("p_page_process_id", Ref(pid)), ("p_page_id", 9999), ("p_name", pn),
                    ("p_direction", "IN"), ("p_data_type", dt), ("p_has_default", has_def),
                    ("p_display_sequence", i), ("p_value_type", vt),
                    ("p_value_language", "PLSQL" if vt == "EXPRESSION" else None), ("p_value", val)])

        invoke(10, "Set Username Cookie", "SEND_LOGIN_USERNAME_COOKIE", [
            ("p_username", "VARCHAR2", "EXPRESSION", "lower( :P9999_USERNAME )", False),
            ("p_consent", "BOOLEAN", "ITEM", "P9999_REMEMBER", False)])
        invoke(20, "Login", "LOGIN", [
            ("p_username", "VARCHAR2", "ITEM", "P9999_USERNAME", False),
            ("p_password", "VARCHAR2", "ITEM", "P9999_PASSWORD", False),
            ("p_set_persistent_auth", "BOOLEAN", "API_DEFAULT", None, True)])
        pid = self.id()
        o.call("wwv_flow_imp_page.create_page_process", [
            ("p_id", Ref(pid)), ("p_process_sequence", 30), ("p_process_point", "AFTER_SUBMIT"),
            ("p_process_type", "NATIVE_SESSION_STATE"), ("p_process_name", "Clear Page(s) Cache"),
            ("p_attribute_01", "CLEAR_CACHE_CURRENT_PAGE"), ("p_error_display_location", "INLINE_IN_NOTIFICATION"),
            ("p_internal_uid", pid)])
        pid = self.id()
        o.call("wwv_flow_imp_page.create_page_process", [
            ("p_id", Ref(pid)), ("p_process_sequence", 10), ("p_process_point", "BEFORE_HEADER"),
            ("p_process_type", "NATIVE_PLSQL"), ("p_process_name", "Get Username Cookie"),
            ("p_process_sql_clob", ":P9999_USERNAME := apex_authentication.get_login_username_cookie;\n"
                                   ":P9999_REMEMBER := case when :P9999_USERNAME is not null then 'Y' end;"),
            ("p_process_clob_language", "PLSQL"), ("p_internal_uid", pid)])
        self.end_page()

    def global_page(self):
        o = self.o
        o.prompt("pages/page_00000")
        o.block([("wwv_flow_imp_page.create_page", [
            ("p_id", 0), ("p_name", "Global Page"), ("p_step_title", "Global Page"), ("p_autocomplete_on_off", "OFF"),
            ("p_page_template_options", "#DEFAULT#"), ("p_protection_level", "D"),
            ("p_last_updated_by", "PANDAWA"), ("p_last_upd_yyyymmddhh24miss", "20261201000000")])])

    def footer(self):
        o = self.o
        for s in ("deployment/definition", "deployment/checks", "deployment/buildoptions"):
            o.prompt(s)
            o.raw("begin\nnull;\nend;\n/")
        o.prompt("end_environment")
        o.raw("begin\nwwv_flow_imp.import_end(p_auto_install_sup_obj => nvl(wwv_flow_application_install.get_auto_install_sup_obj, false));\n"
              "commit;\nend;\n/\nset verify on feedback on define on\nprompt  ...done")

    def build(self):
        self.header()
        self.create_flow()
        self.user_interface()
        # auth scheme dibuat sebelum nav list (list item memakai security scheme)
        self.auth_schemes()
        self.nav_lists()
        self.files()
        self.lovs()
        self.page_groups()
        self.breadcrumb()
        self.theme()
        self.global_page()
        self.home()
        for e in self.a.entities:
            self.list_page(e)
            self.form_page(e)
            if e.workspace:
                self.workspace_page(e)
        for r in self.a.reports:
            self.report_page(r)
        self.admin_pages()
        self.login()
        self.footer()
        return self.o.text()


def main(argv):
    yaml_path = os.path.join(ROOT, "app.yaml")
    args = [a for a in argv[1:]]
    if args and not args[0].startswith("--"):
        yaml_path = args.pop(0)

    def opt(name, default):
        return type(default)(args[args.index(name) + 1]) if name in args else default

    app_id = opt("--app-id", 2610)
    ws_id = opt("--workspace-id", 76046088259792377)
    owner = opt("--owner", "XTD")
    import yaml
    raw = yaml.safe_load(open(yaml_path, encoding="utf-8"))
    app = specmod.App(raw, os.path.dirname(os.path.abspath(yaml_path)))
    secs, tmpl = load_theme(os.path.join(HERE, "base", "ut42_23_2.sql"))
    sql = Legacy(app, secs, tmpl, app_id, ws_id, owner).build()
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    out = os.path.join(HERE, "dist", "f%d_%s_apex23_2_generated.sql" % (app_id, app.alias.lower()))
    open(out, "w", encoding="utf-8").write(sql)
    print("OK %s (%d baris)" % (out, sql.count("\n")))


if __name__ == "__main__":
    main(sys.argv)
