#!/usr/bin/env python3
"""NiceBar Lite must expose a conditional, live VPN status badge.

The badge is a system item: it returns "VPN" while an active tunnel is
present and an empty string otherwise, so the existing slot hiding and window
layout code collapses it without a separate overlay or live loop.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADER = (ROOT / "Cyanide/tweaks/nicebarlite.h").read_text(encoding="utf-8")
IMPL = (ROOT / "Cyanide/tweaks/nicebarlite.m").read_text(encoding="utf-8")
SETTINGS = (ROOT / "Cyanide/SettingsViewController.m").read_text(encoding="utf-8")
SUPPORT = (ROOT / "Cyanide/NiceBarSettingsSupport.m").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")

# The new item is appended to preserve the stored values of older slots.
assert "NiceBarLiteSystemThermalState = 10," in HEADER
assert "NiceBarLiteSystemVPN = 11," in HEADER
assert "NiceBarLiteSystemLast = NiceBarLiteSystemVPN" in HEADER
assert 'case NiceBarLiteSystemVPN: return "vpn";' in IMPL
assert 'case NiceBarLiteSystemVPN:\n            return nbl_vpn_indicator_visible() ? @"VPN" : @"";' in IMPL

# Detection is a live, interface-based query with no new kernel dependency.
assert "getifaddrs(&head)" in IMPL
assert "freeifaddrs(head)" in IMPL
assert 'strncmp(name, "utun", 4) == 0' in IMPL
assert 'strncmp(name, "ppp", 3) == 0' in IMPL
assert 'strncmp(name, "ipsec", 5) == 0' in IMPL
assert "ifa->ifa_addr->sa_family != AF_INET" in IMPL
assert "const unsigned int requiredFlags = IFF_UP | IFF_RUNNING;" in IMPL
assert "(ifa->ifa_flags & requiredFlags) != requiredFlags" in IMPL
assert "(ifa->ifa_flags & IFF_LOOPBACK) != 0" in IMPL
assert "ntohl(networkAddress)" in IMPL

# Only tunnel address pools count, so always-on system utun interfaces do not
# produce a false badge. These pools cover private LANs, Tailscale/CGNAT and
# the benchmark range used by common proxy TUN implementations.
for rule in (
    "if (a == 10) return true;",
    "if (a == 172 && b >= 16 && b <= 31) return true;",
    "if (a == 192 && b == 168) return true;",
    "if (a == 100 && b >= 64 && b <= 127) return true;",
    "if (a == 198 && (b == 18 || b == 19)) return true;",
):
    assert rule in IMPL
assert "if (getifaddrs(&head) != 0) return -1;" in IMPL
assert "const int state = nbl_query_active_vpn();" in IMPL
assert "if (state < 0) return visible;" in IMPL

# Hide after a short grace period so a transport drop/reconnect does not flash.
assert "static const uint64_t kNBLVPNHideGraceUS = 1500000ULL;" in IMPL
assert "nowUs - lastActiveUs >= kNBLVPNHideGraceUS" in IMPL
assert 'log_user("[NICEBARLITE] VPN indicator shown\\n");' in IMPL
assert 'log_user("[NICEBARLITE] VPN indicator hidden\\n");' in IMPL

# The setting picker enumerates through NiceBarLiteSystemLast, so both display
# name tables must know the new value.
assert 'case NiceBarLiteSystemVPN: return @"VPN";' in SETTINGS
assert 'case NiceBarLiteSystemVPN: return @"VPN";' in SUPPORT
assert "Shows a VPN badge while a VPN tunnel is active." in SUPPORT
assert "VPN status (shown only while a VPN tunnel is active)" in README
print("nicebar VPN indicator ok")
