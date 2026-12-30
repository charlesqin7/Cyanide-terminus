#!/usr/bin/env python3
"""iOS 27: kernel access must be closed before iOS can end Cyanide.

Ending the process with the socket carrier open panics in sbflush
(uipc_socket2.c): panic-full-2026-12-28-183155, -183656 and -192151.
The same panic reaches the live-tweak path when a backgrounded app with an
active socket carrier is terminated by iOS.
"""
import re
from pathlib import Path
src = (Path(__file__).resolve().parents[2] / "Cyanide/SettingsViewController.m").read_text(encoding="utf-8")
def body(sig):
    at = src.index(sig + "\n{"); return src[at:src.index("\n}\n", at)]

safety = body("static void settings_terminus_background_safety_cleanup(const char *reason)")
assert "settings_request_all_live_loops_stop(" in safety
assert safety.index("settings_request_all_live_loops_stop(") < safety.index("settings_wait_live_loops_stopped_for_switch(")
assert safety.index("settings_wait_live_loops_stopped_for_switch(") < safety.index("settings_stop_springboard_tweaks_locked(")
assert safety.index("settings_stop_springboard_tweaks_locked(") < safety.index("kernel_session_shutdown()")
assert "g_settings_preserve_persistent_tweaks = 1" in safety
assert "g_settings_preserve_statusbar_overlays = 1" in safety
assert "settings_destroy_springboard_remote_call_locked_internal_ex(" in safety
assert '"Terminus background safety", NO, YES);' in safety
assert "cleanupOnTermination" in safety
assert "settings_mark_tweak_applied(entry->key, NO);" in safety
assert "pm_teardown_fastkill_session_for_terminate(" in safety
assert "ds_keepalive_release_idle();" in safety
assert "expirationHandler" in safety
assert "g_terminus_background_safety_running" in safety
cleanup_state = body("static BOOL settings_cleanup_in_progress(void)")
assert "g_terminus_background_safety_running != 0" in cleanup_state
stop_rule_start = src.index("static BOOL settings_cleanup_entry_should_stop(")
stop_rule = src[stop_rule_start:src.index("\n}\n", stop_rule_start)]
assert "g_settings_preserve_statusbar_overlays" in stop_rule
for key in ("kSettingsStatBarEnabled", "kSettingsNSBarEnabled", "kSettingsNiceBarLiteEnabled"):
    assert key in stop_rule, key

enter = body("void settings_application_did_enter_background(void)")
entered = enter.index('settings_terminus_background_safety_cleanup("entered background");')
assert entered < enter.index("settings_arm_terminus_live_duo_session();")
assert re.search(r'settings_terminus_background_safety_cleanup\("entered background"\);\s*return;', enter)
assert "if (!settings_background_live_tweaks_active())" in enter
assert enter.index("settings_terminus_background_cpu_guard_start();") < enter.index("settings_arm_terminus_live_duo_session();")

screen = body("static void settings_krw_follow_screen_transition(void)")
assert 'settings_terminus_background_safety_cleanup("screen asleep");' in screen
assert "if (settings_background_live_tweaks_active()) return;" in screen

detach = body("void settings_detach_krw_for_background(void)")
assert 'settings_terminus_background_safety_cleanup("background");' in detach
assert "if (settings_background_live_tweaks_active()) return;" in detach

term = body("void settings_best_effort_termination_cleanup(const char *reason)")
skipped = term[term.index("if (!locked)"):]
assert skipped.index("kernel_session_shutdown()") < skipped.index("return;")
prep = body("static BOOL settings_prepare_for_restart_sync(BOOL reboot)")
assert "(reboot || !terminus) && settings_ensure_kexploit_for_read()" in prep   # no session just to respring
assert prep.index("} else if (!terminus) {") < prep.index("respring_schedule_in_session(")
assert "g_kexploit_done || terminus_backend_is_active()" in prep
print("terminus exit ok")
