#!/usr/bin/env python3
"""StatBar, NSBar and NiceBar Lite use transparent, native-adaptive text.

The active SpringBoard status bar is the source of truth for Auto mode. The
settings fallback is shared by all three overlays, and no overlay may paint the
old solid black capsule behind its label.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HELPER_H = (ROOT / "Cyanide/tweaks/statusbar_style.h").read_text(encoding="utf-8")
HELPER = (ROOT / "Cyanide/tweaks/statusbar_style.m").read_text(encoding="utf-8")
NBL_H = (ROOT / "Cyanide/tweaks/nicebarlite.h").read_text(encoding="utf-8")
NBL = (ROOT / "Cyanide/tweaks/nicebarlite.m").read_text(encoding="utf-8")
NSBAR_H = (ROOT / "Cyanide/tweaks/nsbar.h").read_text(encoding="utf-8")
NSBAR = (ROOT / "Cyanide/tweaks/nsbar.m").read_text(encoding="utf-8")
STATBAR_H = (ROOT / "Cyanide/tweaks/statbar.h").read_text(encoding="utf-8")
STATBAR = (ROOT / "Cyanide/tweaks/statbar.m").read_text(encoding="utf-8")
SETTINGS = (ROOT / "Cyanide/SettingsViewController.m").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def body(text, signature):
    pos = 0
    while True:
        start = text.index(signature, pos)
        open_brace = text.index("{", start)
        if ";" not in text[start:open_brace]:
            return text[start:text.index("\n}\n", open_brace) + 3]
        pos = start + len(signature)


# Shared policy: Auto reads the live clock label from SpringBoard's embedded
# status-bar manager, then falls back through style requests, status-bar
# attributes, traits and UIStatusBarManager. Manual modes are overrides.
assert "StatusBarTextColorAuto = 0" in HELPER_H
assert "StatusBarTextColorWhite = 1" in HELPER_H
assert "StatusBarTextColorBlack = 2" in HELPER_H
assert "uint64_t statusbar_text_color_for_mode(StatusBarTextColorMode mode);" in HELPER_H
assert "statusBar" in HELPER and "statusBarWindow" in HELPER
assert "styleAttributes" in HELPER and 'r_msg2_main(attrs, "style"' in HELPER
assert "sb_unwrap_status_bar" in HELPER
assert 'r_ivar_value(bar, "_statusBar")' in HELPER
assert "statusBarForEmbeddedDisplay" in HELPER
assert "statusBarWindowForEmbeddedDisplay" in HELPER
assert "sb_bar_from_window" in HELPER
assert "SBWindowSceneStatusBarManager" in HELPER
assert 'r_responds_main(cls, "windowSceneStatusBarManagerForEmbeddedDisplay")' in HELPER
assert "sb_status_bar_manager" in HELPER
assert 'r_msg2_main(manager, "statusBar"' in HELPER
assert "sb_clock_label_color" in HELPER
assert "sb_manager_style_request_color" in HELPER
assert "nativeColor = sb_clock_label_color(manager, &source)" in HELPER
assert "if (r_is_objc_ptr(nativeColor)) return nativeColor;" in HELPER
assert "sb_collect_statusbar_labels" in HELPER
assert 'r_class("STUIStatusBarStringView")' in HELPER
assert 'r_class("_UIStatusBarStringView")' in HELPER
assert 'r_class("UILabel")' in HELPER
assert 'r_msg2_main_retained(view, "subviews")' in HELPER
assert "r_array_items_of_class(subviews, 0, children, 64)" in HELPER
assert "r_release(subviews)" in HELPER
assert "sb_label_has_clock_text" in HELPER
assert "strchr(buffer, ':')" in HELPER
assert '"statusbar-clock-color"' in HELPER
assert '"statusbar-label-color"' in HELPER
assert '"statusbar-style-request-color"' in HELPER
assert '"statusbar-style-request"' in HELPER
assert "frontmostStatusBarStyleRequest" in HELPER
assert "leadingStatusBarStyleRequest" in HELPER
assert "trailingStatusBarStyleRequest" in HELPER
assert "resolvedStyle" in HELPER
assert HELPER.index('"statusbar-clock-color"') < HELPER.index('"statusbar-attributes-color"')
assert '"statusbar-attributes-color"' in HELPER
assert '"statusbar-foreground"' in HELPER
assert '"getRed:green:blue:alpha:"' in HELPER
assert '"getWhite:alpha:"' in HELPER
assert "luminance >= 0.5" in HELPER
assert HELPER.index('"statusbar-attributes-color"') < HELPER.index('"statusbar-attributes";')
assert "statusBarResolvedStyle" in HELPER
assert "r_main_window_scene()" in HELPER
assert 'r_responds_main(manager, "statusBarStyle")' in HELPER
assert "traitCollection" in HELPER
assert 'mode == StatusBarTextColorWhite ? "white"' in HELPER
assert 'tone == SBTextToneBlack ? "blackColor" : "whiteColor"' in HELPER
assert 'source = "fallback"' in HELPER
assert "SBTextToneWhite = 1" in HELPER and "SBTextToneBlack = 2" in HELPER
assert "style == 1" in HELPER and "style == 2 || style == 3" in HELPER
assert "atomic_compare_exchange_strong_explicit" in HELPER
assert "auto poll #%lu tone=%s source=%s" in HELPER

# NiceBar Lite: the text color is resolved on every live tick, while the label
# itself is transparent with no border.
assert "int textColorMode;" in NBL_H
assert "statusbar_text_color_for_mode(" in NBL
assert "(StatusBarTextColorMode)config.textColorMode" in NBL
style = body(NBL, "static void nbl_apply_label_style(")
assert 'nbl_clear_color()' in style
assert 'setBackgroundColor:' in style
assert '"setBorderWidth:"' in style
assert "blackColor" not in style and "colorWithWhite:alpha:" not in style
for dead in (
    "kNBLPillFillAlpha",
    "kNBLPillBorderAlpha",
    "kNBLCornerRadius",
    "nbl_pill_fill_color",
    "nbl_pill_border_color",
    "nbl_refresh_text_colors",
):
    assert dead not in NBL, dead
assert 'r_msg2_main(label, "setTextColor:", textColor' in NBL

# NSBar and StatBar pass the shared mode into every install/update path and
# explicitly clear the label background.
assert "StatusBarTextColorMode textColorMode" in NSBAR_H
assert "StatusBarTextColorMode textColorMode" in STATBAR_H
assert "nsbar_apply_text_color" in NSBAR and "statbar_apply_text_color" in STATBAR
assert "statusbar_text_color_for_mode(mode)" in NSBAR
assert "statusbar_text_color_for_mode(mode)" in STATBAR
assert "nsbar_clear_color" in NSBAR and "statbar_clear_color" in STATBAR
assert "gNSBarBorderColor" not in NSBAR
assert "kNSBarPillBorderAlpha" not in NSBAR
assert "blackColor" not in STATBAR and "whiteColor" not in STATBAR
assert "setCornerRadius:" not in STATBAR
ns_style = body(NSBAR, "static void nsbar_apply_overlay_style(")
assert 'setBackgroundColor:' in ns_style and 'nsbar_clear_color' in ns_style
assert '"setBorderWidth:"' in ns_style
ns_install = body(NSBAR, "static bool nsbar_install_overlay(")
assert "StatusBarTextColorMode textColorMode" in ns_install
assert ns_install.count("nsbar_apply_text_color(") == 3
st_install = body(STATBAR, "static bool statbar_install_overlay(")
assert "StatusBarTextColorMode textColorMode" in st_install
assert st_install.count("statbar_apply_text_color(") == 3

# The setting is one shared Auto/White/Black value with Auto as default.
assert 'NSString * const kSettingsStatusBarTextColorMode = @"StatusBarTextColorMode";' in SETTINGS
assert "kSettingsStatusBarTextColorMode: @(StatusBarTextColorAuto)" in SETTINGS
assert "cfg.textColorMode = (int)[d integerForKey:kSettingsStatusBarTextColorMode];" in SETTINGS
assert SETTINGS.count('@"action": @"statusbar-text-color"') == 3
assert SETTINGS.count("settings_statusbar_text_color_subtitle()") == 3
assert "presentStatusBarTextColorPicker" in SETTINGS
assert "Status Bar Text Color" in SETTINGS
assert "Auto (Match Status Bar)" in SETTINGS
assert SETTINGS.count("Shared by StatBar, NSBar and NiceBar Lite") == 1
assert "statusbar-text-color" in SETTINGS
assert "settings_apply_statbar_once_async(\"status text color\")" in SETTINGS
assert "settings_apply_nsbar_once_async(\"status text color\")" in SETTINGS
assert "settings_apply_nicebarlite_once_async(\"status text color\")" in SETTINGS

# Every apply call site must resolve the shared mode from defaults.
assert len(re.findall(r"statbar_apply_in_session\(", SETTINGS)) == 4
assert len(re.findall(r"nsbar_apply_in_session\(", SETTINGS)) == 3
assert SETTINGS.count(
    "(StatusBarTextColorMode)[d integerForKey:kSettingsStatusBarTextColorMode]"
) == 7

assert "without a" in README and "backing capsule" in README
assert "resolved light or dark style" in README
assert "Auto, White, or Black" in README
print("status bar adaptive text ok")
