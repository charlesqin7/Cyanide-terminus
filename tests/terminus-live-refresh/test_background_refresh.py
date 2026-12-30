#!/usr/bin/env python3
"""Live tweaks must stay refreshable while Cyanide is in the background.

The previous background kill was runningboardd's 80%/60 s CPU limit:
RCDuoCooperativePACThread busy-spun at 100% while idle. With the socket
carrier still installed, that SIGKILL became the sbflush panic. The signer
must sleep between requests, an early-returned UIKit run-loop slice must be
retried within the hold limit, and Settings must keep a live loop and its
carrier alive while covered by the background CPU safety guard.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DUO = (ROOT / "Cyanide/terminus/sources/krw/duo_milestone.m").read_text(encoding="utf-8")
SETTINGS = (ROOT / "Cyanide/SettingsViewController.m").read_text(encoding="utf-8")


def body(text, signature):
    pos = 0
    while True:
        start = text.index(signature, pos)
        open_brace = text.index("{", start)
        if ";" not in text[start:open_brace]:
            return text[start:text.index("\n}\n", open_brace) + 3]
        pos = start + len(signature)


wait = body(DUO, "static inline void RCDuoCoopWaitSlice(void)")
assert 'SWITCH_OPTION_WAIT' in wait
assert 'register uint64_t x2 __asm__("x2") = 5;' in wait
assert 'register int64_t x16 __asm__("x16") = -61;' in wait
assert 'svc #0x80' in wait

signer = body(DUO, "static void *RCDuoCooperativePACThread(void *rawContext)")
assert "__asm__ volatile(\"yield\")" not in signer
assert "RCDuoCoopWaitSlice();" not in signer
assert signer.count("RCDuoCoopSleep(RCDuoCoopIdleMs);") == 2

probe = body(DUO, "static void *RCDuoRunningPACProbeThread(void *rawContext)")
assert "__asm__ volatile(\"yield\")" not in probe
assert "RCDuoCoopWaitSlice();" in probe

release = body(DUO, "static BOOL RCDuoGeneralReleaseHold(")
assert "BOOL served = NO, returnedEarly = NO;" in release
assert "while (ok && !served && !returnedEarly &&" in release
assert "returnedEarly = part < RCDuoHoldReleaseSeconds / 2.0;" in release
assert "if (!ok || returnedEarly) break;" in release
assert "onlyEarlyReturns" not in release
assert "int early = 0;" not in release
assert "early=%d" not in release
assert "release->usable = served || returnedEarly;" in release
assert "release->retryAt = served ? 0 : RCDuoHeldSeconds() + 1.0;" in release
assert "held_s=%.1f ran_s=%.1f tries=%d probe=%d served=%d" in release

active = body(SETTINGS, "static BOOL settings_background_live_tweaks_active(void)")
assert "g_springboard_rc_ready" in active
assert "settings_has_persistent_springboard_remote_call_user()" in active

guard = body(SETTINGS, "static void settings_terminus_background_cpu_guard_tick(")
assert "procmgr_stats(getpid(), NULL, &cpuNs)" in guard
assert "fraction >= 0.55" in guard
assert "60ULL * NSEC_PER_SEC" in guard
assert 'settings_terminus_background_safety_cleanup("background CPU guard")' in guard

enter = body(SETTINGS, "void settings_application_did_enter_background(void)")
assert "settings_terminus_background_cpu_guard_start();" in enter
assert "settings_background_live_tweaks_active()" in enter

foreground = body(SETTINGS, "void settings_application_will_enter_foreground(void)")
assert "settings_terminus_background_cpu_guard_cancel();" in foreground
print("background live refresh ok")
