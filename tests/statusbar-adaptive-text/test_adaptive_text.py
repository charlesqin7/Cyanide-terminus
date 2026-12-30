#!/usr/bin/env python3
"""StatBar, NSBar and NiceBar Lite use transparent, native-adaptive text.

The foreground App's scene status bar is the source of truth for Auto mode,
separately from SpringBoard's own Home/Lock bar. System automatic/inherited
styles are resolved from the App's actual native status bar, and a shared
500ms color-only watcher keeps the overlays in step without speeding up their
content refreshes. The settings fallback is shared by all three overlays, and
no overlay may paint the old solid black capsule behind its label.
"""
import plistlib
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
ZH = plistlib.loads(
    (ROOT / "Cyanide/Localization-zh-Hans.plist").read_bytes()
)["strings"]


def body(text, signature):
    pos = 0
    while True:
        start = text.index(signature, pos)
        open_brace = text.index("{", start)
        if ";" not in text[start:open_brace]:
            return text[start:text.index("\n}\n", open_brace) + 3]
        pos = start + len(signature)


# Shared policy: Auto first reads the foreground App scene's effective status
# bar style request. Concrete 1/2/3 styles map directly; automatic/inherited
# styles (0/4/64/128) are resolved from the App scene's actual native status
# bar. Only a missing foreground App falls back to SpringBoard's own Home/Lock
# status bar. Manual modes are overrides.
assert "StatusBarTextColorAuto = 0" in HELPER_H
assert "StatusBarTextColorWhite = 1" in HELPER_H
assert "StatusBarTextColorBlack = 2" in HELPER_H
assert "uint64_t statusbar_text_color_for_mode(StatusBarTextColorMode mode);" in HELPER_H
assert "uint64_t statusbar_text_color_generation(void);" in HELPER_H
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
STYLE_TONE = body(HELPER, "static SBTextTone sb_tone_from_style(")
assert "64" not in STYLE_TONE and "128" not in STYLE_TONE
assert "atomic_compare_exchange_strong_explicit" in HELPER
assert "auto poll #%lu tone=%s source=%s" in HELPER

# The foreground App's status bar is separate from SpringBoard's own bar. Its
# effective style request must be tried before the Home/Lock fallback.
assert "SBAdaptiveProbe" in HELPER
assert "sb_tone_from_foreground_app" in HELPER
assert 'r_responds_main(scene, "sceneManager")' in HELPER
assert 'r_ivar_value(app, "_sceneManager")' in HELPER
assert '"_externalForegroundApplicationSceneHandles"' in HELPER
assert 'r_responds_main(handle, "isEffectivelyForeground")' in HELPER
assert 'r_ivar_value(handle, "_isEffectivelyForeground")' in HELPER
assert 'r_msg2_main_retained(source, "immutableSet")' in HELPER
assert 'r_msg2_main_retained(immutable, "allObjects")' in HELPER
assert "r_array_items_of_class(handles, 0, handleList, 16)" in HELPER
assert "sb_read_style_value" in HELPER
assert "sb_probe_read_bundle_id" in HELPER
assert "r_read_nsstring(identifier, probe->bundle" in HELPER
assert "sb_format_probe" in HELPER
assert '" handles=%d fg=%d req=%d reqColor=%d resolved=%lld reqStyle=%lld"' in HELPER
assert '" handle=%lld provider=%d providerStyle=%lld bid=%s"' in HELPER
assert '" bar=%d bars=%d barSrc=%s stage=%s"' in HELPER
assert "probe->nativeBarSource" in HELPER
assert "probe->nativeBarCount" in HELPER
assert "atomic_load_explicit(&gSBColorGeneration" in HELPER
assert "atomic_fetch_add_explicit(&gSBColorGeneration, 1" in HELPER

RESOLVE = body(HELPER, "uint64_t statusbar_text_color_for_mode(")
assert "SBAdaptiveProbe probe;" in RESOLVE
assert RESOLVE.index("sb_tone_from_foreground_app(&source, &probe)") < RESOLVE.index(
    "const uint64_t manager = sb_status_bar_manager()"
)
assert "sb_format_probe(&probe, probeText, sizeof(probeText))" in RESOLVE
assert 'log_user("[STATUSBAR] text color %s (mode=%s source=%s)%s\\n"' in RESOLVE
assert 'log_user("[STATUSBAR] auto poll #%lu tone=%s source=%s%s\\n"' in RESOLVE

APP_STYLE = body(HELPER, "static SBTextTone sb_tone_from_foreground_app(")
assert APP_STYLE.index('"foregroundColor"') < APP_STYLE.index(
    'sb_read_style_value(request, "style"'
)
assert APP_STYLE.index('sb_read_style_value(request, "style"') < APP_STYLE.index(
    "sb_tone_from_foreground_native_bar("
)
assert APP_STYLE.index("sb_tone_from_foreground_native_bar(") < APP_STYLE.index(
    'sb_read_style_value(request, "resolvedStyle"'
)
assert APP_STYLE.index('sb_read_style_value(request, "resolvedStyle"') < (
    APP_STYLE.index('"currentStatusBarStyle"')
) < APP_STYLE.index('"statusBarStateProvider"')
assert 'sb_read_style_value(request, "resolvedStyle"' in APP_STYLE
assert 'sb_read_style_value(request, "style"' in APP_STYLE
assert 'sb_read_style_value(provider, "statusBarStyle"' in APP_STYLE
for app_source in (
    '"statusbar-app-color"',
    '"statusbar-app-style"',
    '"statusbar-app-status"',
    '"statusbar-app-provider"',
):
    assert app_source in APP_STYLE, app_source
assert 'probe->stage = "ok"' in APP_STYLE
assert "r_release(request)" in APP_STYLE
assert "r_release(provider)" in APP_STYLE
assert "r_release(handles)" in APP_STYLE

# A lookup only follows a single effectively-foreground handle. If the array
# is stale or ambiguous, defer to the manager path instead of picking an
# arbitrary App and presenting its color as current.
assert "probe->foregroundCount = foregroundCount;" in APP_STYLE
assert "if (foregroundCount == 0)" in APP_STYLE
assert "if (foregroundCount > 1)" in APP_STYLE
assert 'probe->stage = "ambiguous-foreground-app"' in APP_STYLE
assert "chosen = handleList[0]" not in APP_STYLE

# Automatic/inherited styles consult the App's actual native bar before a
# resolvedStyle/mirrored value can short-circuit it. App interface brightness
# is not a status-bar color and must not be used as a fallback.
assert "sb_tone_from_app_interface_style" not in HELPER
assert "statusbar-app-light-trait" not in HELPER
assert "statusbar-app-dark-trait" not in HELPER
assert "gSBLastResolvedAppTone" not in HELPER
assert "gSBLastAppTone" in HELPER
assert "sb_last_app_tone_store(tone, probe->scene)" in APP_STYLE
assert "sb_last_app_tone_load(probe->scene)" in APP_STYLE
assert APP_STYLE.count("sb_last_app_tone_clear();") >= 3
assert "sb_probe_read_scene_id(chosen, probe);" in APP_STYLE
CACHE_LOAD = body(HELPER, "static SBTextTone sb_last_app_tone_load(")
assert "strcmp(gSBLastAppScene, scene) == 0" in CACHE_LOAD
assert "pthread_mutex_lock" in CACHE_LOAD and "pthread_mutex_unlock" in CACHE_LOAD
CACHE_STORE = body(HELPER, "static void sb_last_app_tone_store(")
assert "snprintf(gSBLastAppScene" in CACHE_STORE
assert "pthread_mutex_lock" in CACHE_STORE and "pthread_mutex_unlock" in CACHE_STORE
SCENE_ID = body(HELPER, "static void sb_probe_read_scene_id(")
assert 'r_msg2_main_retained(handle, "sceneIdentifier")' in SCENE_ID
assert "r_read_nsstring(identifier, probe->scene" in SCENE_ID
assert '"statusbar-app-last-known"' in APP_STYLE
assert 'probe->stage = "app-last-known"' in APP_STYLE
assert 'probe->stage = "app-fallback"' in APP_STYLE

# The App scene's separate native bar comes from SBStatusBarReusePool and is
# matched to the foreground scene handle, not to SpringBoard's Home/Lock bar.
assert 'static uint64_t sb_bar_label_color(' in HELPER
assert "return sb_bar_label_color(bar, source);" in HELPER
assert "sb_app_status_bar_for_handle" in HELPER
assert "sb_tone_from_foreground_native_bar" in HELPER
APP_BAR = body(HELPER, "static uint64_t sb_app_status_bar_for_handle(")
assert 'r_responds_main(handle, "sceneIdentifier")' in APP_BAR
assert 'r_msg2_main_retained(handle, "sceneIdentifier")' in APP_BAR
assert 'r_responds_main(manager, "reusePool")' in APP_BAR
assert 'r_msg2_main_retained(manager, "reusePool")' in APP_BAR
assert 'r_ivar_value(manager, "_reusePool")' in APP_BAR
assert 'r_ivar_value(pool, "_statusBars")' in APP_BAR
assert 'r_msg2_main_retained(statusBars, "allObjects")' in APP_BAR
assert "r_array_items_of_class(containers, 0, containerList, 64)" in APP_BAR
assert 'r_msg2_main(container, "reason"' in APP_BAR
assert "strstr(reasonText, sceneID)" in APP_BAR
assert '"DeviceApplicationSceneViewController"' in APP_BAR
assert 'r_msg2_main_retained(container, "statusBar")' in APP_BAR
assert "probe->nativeBarCount = count;" in APP_BAR

ACTUAL_BAR = body(HELPER, "static SBTextTone sb_tone_from_foreground_native_bar(")
assert "sb_app_status_bar_for_handle(handle, probe)" in ACTUAL_BAR
assert "sb_bar_label_color(bar, &detailSource)" in ACTUAL_BAR
assert "sb_tone_from_status_bar(bar, &detailSource)" in ACTUAL_BAR
assert '"statusbar-app-clock-color"' in ACTUAL_BAR
assert '"statusbar-app-attributes"' in ACTUAL_BAR
assert 'probe->nativeBarSource = "label"' in ACTUAL_BAR
assert 'probe->nativeBarSource = "attrs"' in ACTUAL_BAR
assert 'probe->nativeBarSource = "unresolved"' in ACTUAL_BAR
assert "r_release(bar)" in ACTUAL_BAR

# A shared 500ms color-only watcher recolors existing labels when the resolved
# color changes. The content refresh loops keep their own intervals.
assert "static const useconds_t kStatusBarColorWatchIntervalUS = 500000;" in SETTINGS
assert "g_statusbar_color_watch_running" in SETTINGS
assert "g_statusbar_color_watch_stop_requested" in SETTINGS
WATCH = body(SETTINGS, "static void settings_start_statusbar_color_watch_loop(")
assert "kStatusBarColorWatchIntervalUS" in WATCH
assert "statusbar_text_color_for_mode(StatusBarTextColorAuto)" in WATCH
assert "statusbar_text_color_generation()" in WATCH
assert "colorMode != StatusBarTextColorAuto" in WATCH
assert "settings_statbar_screen_awake()" in WATCH
assert "!g_statbar_live_running" in WATCH
assert "!g_nsbar_live_running" in WATCH
assert "!g_nicebarlite_live_running" in WATCH
assert "generation != lastGeneration" in WATCH
assert "statbar_update_text_color_in_session(color)" in WATCH
assert "nsbar_update_text_color_in_session(color)" in WATCH
assert "nicebarlite_update_text_color_in_session(color)" in WATCH
assert "r_settle_us(0)" in WATCH
assert "r_settle_us(oldSettleUS)" in WATCH
assert "settings_live_loop_sleep_interruptible(" in WATCH
for content_apply in (
    "statbar_apply_in_session(",
    "nsbar_apply_in_session(",
    "nicebarlite_apply_in_session(",
):
    assert content_apply not in WATCH, content_apply
assert "settings_request_statusbar_color_watch_stop();" in body(
    SETTINGS, "static void settings_request_all_live_loops_stop("
)
for loop_signature in (
    "static void settings_start_statbar_live_loop(",
    "static void settings_start_nsbar_live_loop(",
    "static void settings_start_nicebarlite_live_loop(",
):
    assert "settings_start_statusbar_color_watch_loop();" in body(
        SETTINGS, loop_signature
    )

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
assert "bool nicebarlite_update_text_color_in_session(uint64_t textColor);" in NBL_H
NBL_COLOR = body(NBL, "bool nicebarlite_update_text_color_in_session(")
assert "for (int i = 0; i < NiceBarLiteSlotCount; i++)" in NBL_COLOR
assert "gNBLLabels[i]" in NBL_COLOR
assert 'r_msg2_main(label, "setTextColor:", textColor' in NBL_COLOR
assert "r_last_main_ok()" in NBL_COLOR

# NSBar and StatBar pass the shared mode into every install/update path and
# explicitly clear the label background.
assert "StatusBarTextColorMode textColorMode" in NSBAR_H
assert "StatusBarTextColorMode textColorMode" in STATBAR_H
assert "nsbar_apply_text_color" in NSBAR and "statbar_apply_text_color" in STATBAR
assert "statusbar_text_color_for_mode(mode)" in NSBAR
assert "statusbar_text_color_for_mode(mode)" in STATBAR
assert "nsbar_clear_color" in NSBAR and "statbar_clear_color" in STATBAR
assert "bool nsbar_update_text_color_in_session(uint64_t textColor);" in NSBAR_H
assert "bool statbar_update_text_color_in_session(uint64_t textColor);" in STATBAR_H
NSBAR_COLOR = body(NSBAR, "bool nsbar_update_text_color_in_session(")
assert 'r_msg2_main(gNSBarOverlayLabel, "setTextColor:", textColor' in NSBAR_COLOR
assert "r_last_main_ok()" in NSBAR_COLOR
STATBAR_COLOR = body(STATBAR, "bool statbar_update_text_color_in_session(")
assert 'r_msg2_main(gStatBarOverlayLabel, "setTextColor:", textColor' in STATBAR_COLOR
assert "r_last_main_ok()" in STATBAR_COLOR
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

# The picker builds option names and the subtitle dynamically, so those
# literals need explicit localization and matching Simplified Chinese keys.
assert 'return CyanideLocalized(@"White");' in SETTINGS
assert 'return CyanideLocalized(@"Black");' in SETTINGS
assert 'return CyanideLocalized(@"Auto (Match Status Bar)");' in SETTINGS
assert (
    '[NSString stringWithFormat:CyanideLocalized(@"%@ · Shared by StatBar, NSBar and NiceBar Lite"),'
    in SETTINGS
)
for key in (
    "White",
    "Black",
    "Auto (Match Status Bar)",
    "%@ · Shared by StatBar, NSBar and NiceBar Lite",
):
    assert ZH.get(key), key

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
