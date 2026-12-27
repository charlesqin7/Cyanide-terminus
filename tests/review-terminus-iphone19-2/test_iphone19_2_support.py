#!/usr/bin/env python3
"""Contract for the iPhone 18 Pro (iPhone19,2 / 24A446) iOS 27 target.

After merging upstream lasting-home-layout, every non-A13 iOS 27 layout is
derived from the RemoteCall target table for the exact machine/build.  The
iPhone18 Pro is admitted as its own A20 target and must keep the vendor table's
thread/task values, the upstream MTE tag restoration, and this fork's Duo
session/lifecycle and diagnostic-log controls.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
OFFSETS = (ROOT / "Cyanide/kexploit/offsets.m").read_text(encoding="utf-8")
BACKEND = (ROOT / "Cyanide/kexploit/terminus_backend.m").read_text(encoding="utf-8")
PROFILE = (ROOT / "Cyanide/terminus/sources/krw/target_profile.m").read_text(encoding="utf-8")
REMOTE = (ROOT / "Cyanide/terminus/sources/krw/offsets_24a94425.h").read_text(encoding="utf-8")
REMOTE_IMPL = (ROOT / "Cyanide/terminus/sources/krw/duo_milestone.m").read_text(encoding="utf-8")
WORKER = (ROOT / "Cyanide/terminus/sources/krw/duo_worker_io.m").read_text(encoding="utf-8")
SELFTEST = (ROOT / "Cyanide/kexploit/terminus_duo_selftest.m").read_text(encoding="utf-8")
XPACI = (ROOT / "Cyanide/kexploit/xpaci.h").read_text(encoding="utf-8")
KRW = (ROOT / "Cyanide/kexploit/krw.m").read_text(encoding="utf-8")
KSAFE = (ROOT / "Cyanide/kexploit/ksafe.m").read_text(encoding="utf-8")
KUTILS = (ROOT / "Cyanide/kexploit/kutils.m").read_text(encoding="utf-8")
KRW_HEADER = (ROOT / "Cyanide/kexploit/krw.h").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
HOME = (ROOT / "Cyanide/installer/HomeViewController.m").read_text(encoding="utf-8")
SETTINGS = (ROOT / "Cyanide/SettingsViewController.m").read_text(encoding="utf-8")

# Exact machine/build admission and the matching Terminus profile.
assert 'TerminusCyanideOffsetsSupported' in BACKEND
assert '[machine isEqualToString:@"iPhone19,2"]' in BACKEND
assert 'strcmp(identifier, "iphone19,2-24A446") == 0' in BACKEND
assert 'return 0xfffffe000b7c8840ULL;' in BACKEND
assert re.search(
    r'\.identifier = "iphone19,2-24A446",\s*'
    r'\.machine = "iPhone19,2",\s*'
    r'\.build = "24A446"',
    PROFILE,
)

# The vendored RemoteCall table must select the A20 target and its globals.
assert 'KRWDuoSystemValueEquals("hw.machine", "iPhone19,2")' in REMOTE
assert 'KRWDuoSystemValueEquals("kern.osversion", "24A446")' in REMOTE
assert 'KRWDuoRemoteCallTarget24A446' in REMOTE
assert 'offsets.allproc = UINT64_C(0xfffffe000b7c8840)' in REMOTE
assert 'offsets.pid_hash_descriptor = UINT64_C(0xfffffe000b87f948)' in REMOTE
assert 'offsets.platform_task_policy = UINT64_C(0xfffffe0007ee4d88)' in REMOTE

# Cyanide's kernel offsets must derive the layout from the exact RemoteCall
# target table, so the two cannot disagree.  The A20 row is the 24A94425 table
# with the iPhone19,2-specific globals applied by the target selector.
assert 'KRWDuoRemoteCallCurrentTarget' in OFFSETS
assert 'KRWDuoRemoteCallOffsetsForCurrentTarget' in OFFSETS
assert 'duo->thread_t_tro' in OFFSETS
assert 'duo->thread_ctid' in OFFSETS
assert 'duo->thread_mutex_lck_mtx_data' in OFFSETS
assert 'duo->thread_ast' in OFFSETS
assert 'duo->proc_name' in OFFSETS
assert 'duo->task_exc_guard' in OFFSETS
assert 'if ((duo->allproc >> 40) == 0xFFFFFE)' in OFFSETS
assert 'VM_MIN_KERNEL_ADDRESS = 0xFFFFFE0000000000ULL;' in OFFSETS
assert 't1sz_boot = 0x11;' in OFFSETS

# Exact A20 / 24A446 values from the vendored 24A94425 base table.
a20_table = re.search(
    r'kKRWDuoRemoteCallOffsets24A94425 = \{(.*?)\n\};',
    REMOTE,
    re.S,
).group(1)
for name, value in {
    "thread_t_tro": "0x428",
    "thread_ctid": "0x500",
    "thread_mutex_lck_mtx_data": "0x450",
    "thread_mach_exc_code": "0x3d0",
    "thread_mach_exc_os_reason": "0x3c8",
    "thread_mach_exc_type": "0x3cc",
    "thread_ast": "0x444",
    "thread_task_threads": "0x418",
    "thread_machine_cpu_data": "0x1b8",
    "proc_name": "0x56d",
    "task_exc_guard": "0x614",
}.items():
    assert f".{name} = {value}," in a20_table

# The H18/A19 values must not leak into the A20 table.
assert ".thread_t_tro = 0x420," not in a20_table
assert ".thread_ctid = 0x4f8," not in a20_table
assert ".thread_mutex_lck_mtx_data = 0x448," not in a20_table
assert ".thread_ast = 0x43c," not in a20_table

assert "iPhone 18 Pro (`iPhone19,2`)" in README

# The upstream Home and MTE tool gates are re-enabled for this fork's
# iPhone19,2 validation build so the normal Run Exploit UI is reachable.
assert "static const BOOL kHomeToolsAvailable = YES;" in HOME
assert "static const BOOL kKernelToolsVerifiedOnMTE = YES;" in SETTINGS

# iPhone19,2 general-session diagnostics must reach the user-visible live log.
assert "log_user" in SELFTEST
assert "logger ?: TerminusDuoLogger()" in SELFTEST
assert "sessionLogger" in SELFTEST
assert "fprintf(stderr" not in WORKER
assert "RCWorkerLog(\n" in WORKER

# The A20 general session must not rely on a possibly sleeping second thread.
assert "KRWDuoRemoteCallTarget24A446" in REMOTE_IMPL
assert "RC DUO THREAD_SCAN" in REMOTE_IMPL
assert "thread_machine_cpu_data" in REMOTE_IMPL
assert "reason=fallback-second-no-on-cpu" in REMOTE_IMPL

# MTE: the upstream fix restores raw bits 59:56 of PAC-signed heap pointers,
# including task->itk_space (a XNU_PTRAUTH_SIGNED_PTR field).  Range checks
# normalize the tag nibble, while dereferences keep the restored tag.
assert "kptr_strip" in XPACI
assert "kptr_untag_for_range_check" in XPACI
assert "RCKernelUsesMTE" in REMOTE_IMPL
assert "RCRestoreMTETag" in REMOTE_IMPL
assert "raw & kDuoTagMask" in REMOTE_IMPL
assert "canonical < 0xfffffe0100000000ULL" in REMOTE_IMPL
assert "kptr_untag_for_range_check" in KRW
assert "return kptr_strip(kread64(va));" in KRW
assert "kvaddr |= 0x0f00000000000000ULL" in KSAFE
assert "kptr_untag_for_range_check" in KUTILS
assert "norm >> 40" in KRW_HEADER
assert "kread_ptr(proc + off_proc_p_list_le_next)" in KUTILS
assert "kread_ptr(proc + off_proc_p_list_le_prev)" in KUTILS

# The fork-only thread tag cache and the xpaci() tag special-case were removed
# in favour of the upstream per-granule restoration above. They must not creep
# back in as a substitute for RCRestoreMTETag/kptr_strip.
assert "RCRetagThreadPointer" not in REMOTE_IMPL
assert "gRCDuoLocalThreadTag" not in REMOTE_IMPL
assert "gRCDuoTargetThreadTag" not in REMOTE_IMPL
assert "(a & 0xF0FFFF0000000000ULL) == 0xF0FFFE0000000000ULL" not in XPACI

# Session lifecycle: do not hold the global host_statistics cache while idle,
# close the worker read session after a short idle window, and clear the
# SpringBoard exception action before returning from a session.
assert "TerminusBulkSessionBegin" not in BACKEND
assert "exact read/write route; idle bulk session not opened" in BACKEND
assert "krw_kread_bulk_session_end();" in BACKEND
assert "kReadSessionIdleNs" in REMOTE_IMPL
assert "pthread_cond_timedwait(&gRCDuoGeneral.cond" in REMOTE_IMPL
assert "RCDuoClearInstalledHandler" in REMOTE_IMPL
assert "handler_cleared=1" in REMOTE_IMPL
assert "remainingPorts" in REMOTE_IMPL
assert "handler clear action port" in REMOTE_IMPL
assert "handler_clear_verify=0 actions=0x%016llx ports_remaining=%llu tro=0x%016llx" in REMOTE_IMPL
assert "target exception ports remained after clear: %llu" in REMOTE_IMPL
assert "reason=handler-clear-unverified" in REMOTE_IMPL
# The old verification required tro_exc_actions itself to be zero; XNU keeps
# that array allocated and clears the per-type ports instead.
assert "handler_clear_verify=0 actions=0x%016llx tro=0x%016llx" not in REMOTE_IMPL
assert "off_vm_map_header_nentries = 0x28;" in OFFSETS

# High-volume Duo/worker tracing is opt-in through verbose logging.
assert "TerminusDuoLineIsHighFrequency" in SELFTEST
assert "TerminusDuoLineIsMilestone" in SELFTEST
assert "log_live_flush()" in SELFTEST
assert '"VerboseLoggingEnabled"' in SELFTEST
assert "static void RCWorkerLog" in WORKER
assert '"VerboseLoggingEnabled"' in WORKER
assert WORKER.count("log_user(") == 1

print("iPhone19,2 / 24A446 support contract: PASS")
