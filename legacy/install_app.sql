--------------------------------------------------------------------------------
-- Script : install_app.sql
-- Author : Tim PANDAWA
-- Date   : 2026-12-01
-- Purpose: Pasang Log & Issue Tracker (edisi APEX 23.2 / 24.2) ke workspace mana pun.
--          REQ-7.2
-- Pakai  : SQLcl / SQL*Plus, login sebagai schema parsing workspace tujuan:
--            @install_app.sql <WORKSPACE> <APP_ID> <SCHEMA>
--          contoh:
--            @install_app.sql XTD 2610 XTD
-- Urutan : 1) database/install.sql  (objek APX_LIT_*, sekali per schema)
--          2) script ini            (aplikasi APEX)
--          3) database/admin/create_users.sql (role user; opsional)
--------------------------------------------------------------------------------
set define on
set verify off
define l_ws     = '&1'
define l_app_id = '&2'
define l_schema = '&3'

begin
   apex_application_install.set_workspace(upper('&l_ws'));
   apex_application_install.set_application_id(&l_app_id);
   apex_application_install.generate_offset;           -- ID komponen unik di instance
   apex_application_install.set_schema(upper('&l_schema'));
   apex_application_install.set_application_alias('LIT');
end;
/

@@dist/f2610_lit_apex23_2.sql
