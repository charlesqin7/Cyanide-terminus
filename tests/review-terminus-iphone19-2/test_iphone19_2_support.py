#!/usr/bin/env python3
"""Contract for the iPhone 18 Pro (iPhone19,2 / 24A446) iOS 27 target.

The A20 target keeps the iPhone19,4 / 24A94425 arm64e.x1 thread layout, which
differs from the iPhone18,2 H18 layout at t_tro, ctid, mutex, AST and exception
fields. Lumping iPhone19,2 into the H18 branch programs offsets that are eight
bytes low, so this check keeps the two exact targets separate.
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

# Cyanide's own kernel offsets must recognize iPhone19,2 and use the SPTM
# address window before selecting the A20 thread fields.
assert 'static bool offsets_machine_is_iphone19_2(void)' in OFFSETS
assert 'strcmp(machine, "iPhone19,2") == 0' in OFFSETS
start = OFFSETS.index('const bool isIPhone19_2 = offsets_machine_is_iphone19_2();')
common = OFFSETS[start:OFFSETS.index('if (isIPhone19_2) {', start)]
a20 = re.search(
    r'if \(isIPhone19_2\) \{(.*?)\n            \} else \{',
    OFFSETS,
    re.S,
).group(1)
assert 'VM_MIN_KERNEL_ADDRESS = 0xFFFFFE0000000000ULL;' in common
assert 't1sz_boot = 0x11;' in common
assert 'off_thread_machine_cpu_data = 0x1b8;' in common
assert 'off_proc_p_name = 0x56d;' in common
assert 'off_task_task_exc_guard = 0x614;' in common

# Exact A20 / 24A446 values from Fluidity's 24A94425 base table.
for name, value in {
    "off_thread_t_tro": "0x428",
    "off_thread_ctid": "0x500",
    "off_thread_mutex_lck_mtx_data": "0x450",
    "off_thread_mach_exc_info_code": "0x3d0",
    "off_thread_mach_exc_info_os_reason": "0x3c8",
    "off_thread_mach_exc_info_exception_type": "0x3cc",
    "off_thread_ast": "0x444",
    "off_thread_task_threads_next": "0x418",
}.items():
    assert f"{name} = {value};" in a20

# The H18 values must stay in the iPhone18,2 branch only.
for value in ("0x420", "0x4f8", "0x448", "0x43c"):
    assert value not in a20

assert "iPhone 18 Pro (`iPhone19,2`)" in README

# iPhone19,2 general-session diagnostics must reach the user-visible live log.
assert "log_user" in SELFTEST
assert "TerminusDuoLogger(), &error" in SELFTEST
assert "fprintf(stderr" not in WORKER
assert "RCWorkerLog(\n" in WORKER

# The A20 general session must not rely on a possibly sleeping second thread.
assert "KRWDuoRemoteCallTarget24A446" in REMOTE_IMPL
assert "RC DUO THREAD_SCAN" in REMOTE_IMPL
assert "thread_machine_cpu_data" in REMOTE_IMPL
assert "reason=fallback-second-no-on-cpu" in REMOTE_IMPL

# A20 kernel pointers carry MTE logical tags (0xfXfffe...). They must survive
# canonicalization and range checks, or a bulk-session read panics.
assert "(a & 0xF0FFFF0000000000ULL) == 0xF0FFFE0000000000ULL" in XPACI
assert "RCPreservesKernelMTETags" in REMOTE_IMPL
assert "RCPointerForAccess" in REMOTE_IMPL
assert "raw & kDuoTagMask" in REMOTE_IMPL
assert "gRCDuoLocalThreadTag" in REMOTE_IMPL
assert "gRCDuoTargetThreadTag" in REMOTE_IMPL
assert "&gRCDuoLocalThreadTag" in REMOTE_IMPL
assert "firstThread = RCRetagThreadPointer(firstThread, &gRCDuoTargetThreadTag)" in REMOTE_IMPL
assert "candidate = RCRetagThreadPointer(candidate," in REMOTE_IMPL
assert "addr | 0x0f00000000000000ULL" in KRW
assert "kvaddr |= 0x0f00000000000000ULL" in KSAFE
assert "value | 0x0f00000000000000ULL" in KUTILS
assert "norm >> 40" in KRW_HEADER
assert "kread_ptr(proc + off_proc_p_list_le_next)" in KUTILS
assert "kread_ptr(proc + off_proc_p_list_le_prev)" in KUTILS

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
