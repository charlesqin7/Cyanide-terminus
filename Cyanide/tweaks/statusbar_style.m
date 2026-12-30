//
//  statusbar_style.m
//  Resolve the native SpringBoard status-bar foreground for text overlays.
//

#import "statusbar_style.h"
#import "remote_objc.h"
#import "../TaskRop/RemoteCall.h"
#import "../LogTextView.h"

#import <Foundation/Foundation.h>
#import <stdatomic.h>

typedef enum {
    SBTextToneUnknown = 0,
    SBTextToneWhite = 1,
    SBTextToneBlack = 2
} SBTextTone;

static uint64_t sb_shared_application(void)
{
    uint64_t cls = r_class("UIApplication");
    if (!r_is_objc_ptr(cls)) return 0;
    return r_msg2_main(cls, "sharedApplication", 0, 0, 0, 0);
}

/*
 * UIApplication.statusBar is an STUIStatusBar_Wrapper on iOS 17+. The wrapper
 * owns the real STUIStatusBar in its _statusBar ivar; that inner view receives
 * the foreground App's resolved style through FrontBoard. Reading the wrapper
 * only exposes SpringBoard's own scene style (wrong while an App is frontmost).
 */
static uint64_t sb_unwrap_status_bar(uint64_t bar)
{
    if (!r_is_objc_ptr(bar)) return 0;
    for (int depth = 0; depth < 3; depth++) {
        uint64_t inner = r_ivar_value(bar, "_statusBar");
        if (!r_is_objc_ptr(inner) || inner == bar) break;
        bar = inner;
    }
    return bar;
}

static uint64_t sb_bar_from_window(uint64_t window)
{
    if (!r_is_objc_ptr(window)) return 0;
    if (r_responds_main(window, "statusBar")) {
        uint64_t bar = r_msg2_main(window, "statusBar", 0, 0, 0, 0);
        if (r_is_objc_ptr(bar)) return sb_unwrap_status_bar(bar);
    }

    // UIStatusBarWindow keeps its status bar in the private _statusBar ivar.
    uint64_t key = r_cfstr("statusBar");
    if (!key) return 0;
    uint64_t bar = r_msg2_main(window, "valueForKey:", key, 0, 0, 0);
    r_dlsym_call(R_TIMEOUT, "CFRelease", key, 0, 0, 0, 0, 0, 0, 0);
    return r_is_objc_ptr(bar) ? sb_unwrap_status_bar(bar) : 0;
}

static uint64_t sb_visible_status_bar(void)
{
    uint64_t app = sb_shared_application();
    if (!r_is_objc_ptr(app)) return 0;

    // SpringBoard exposes the status bar attached to the built-in display
    // separately from UIApplication's local status bar. This is the one that
    // actually renders over the foreground App (lara_tools uses it too).
    if (r_responds_main(app, "statusBarForEmbeddedDisplay")) {
        uint64_t bar = r_msg2_main(app, "statusBarForEmbeddedDisplay",
                                   0, 0, 0, 0);
        if (r_is_objc_ptr(bar)) return sb_unwrap_status_bar(bar);
    }
    if (r_responds_main(app, "statusBarWindowForEmbeddedDisplay")) {
        uint64_t window = r_msg2_main(app, "statusBarWindowForEmbeddedDisplay",
                                      0, 0, 0, 0);
        uint64_t bar = sb_bar_from_window(window);
        if (r_is_objc_ptr(bar)) return bar;
    }

    if (r_responds_main(app, "statusBar")) {
        uint64_t bar = r_msg2_main(app, "statusBar", 0, 0, 0, 0);
        if (r_is_objc_ptr(bar)) return sb_unwrap_status_bar(bar);
    }
    if (r_responds_main(app, "statusBarWindow")) {
        uint64_t window = r_msg2_main(app, "statusBarWindow", 0, 0, 0, 0);
        uint64_t bar = sb_bar_from_window(window);
        if (r_is_objc_ptr(bar)) return bar;
    }
    return 0;
}

static SBTextTone sb_tone_from_style(long long style)
{
    // STUIStatusBar / _UIStatusBar resolved style values:
    //   1 = light content (white foreground)
    //   2 = dark content  (black foreground)
    if (style == 1) return SBTextToneWhite;
    if (style == 2 || style == 3) return SBTextToneBlack;
    return SBTextToneUnknown;
}

/*
 * styleAttributes.textColor / foregroundColor can be concrete or dynamic.
 * Resolve them through UIColor itself instead of guessing from the status-bar
 * style integer. This is also the last-resort path for automatic styles.
 */
static SBTextTone sb_tone_from_color(uint64_t color)
{
    if (!r_is_objc_ptr(color)) return SBTextToneUnknown;
    uint64_t scratch = r_dlsym_call(R_TIMEOUT, "malloc", 32, 0, 0, 0, 0, 0, 0, 0);
    if (!scratch) return SBTextToneUnknown;

    double rgba[4] = { 0.0, 0.0, 0.0, 0.0 };
    bool haveColor = false;
    if (r_responds_main(color, "getRed:green:blue:alpha:")) {
        const bool ok = (r_msg2_main(color, "getRed:green:blue:alpha:",
                                      scratch, scratch + 8, scratch + 16,
                                      scratch + 24) & 0xff) != 0 &&
                        r_last_main_ok();
        if (ok) haveColor = remote_read(scratch, rgba, sizeof(rgba));
    }
    if (!haveColor && r_responds_main(color, "getWhite:alpha:")) {
        double whiteAlpha[2] = { 0.0, 0.0 };
        const bool ok = (r_msg2_main(color, "getWhite:alpha:",
                                      scratch, scratch + 8, 0, 0) & 0xff) != 0 &&
                        r_last_main_ok();
        if (ok && remote_read(scratch, whiteAlpha, sizeof(whiteAlpha))) {
            rgba[0] = whiteAlpha[0];
            rgba[1] = whiteAlpha[0];
            rgba[2] = whiteAlpha[0];
            rgba[3] = whiteAlpha[1];
            haveColor = true;
        }
    }
    r_free(scratch);
    if (!haveColor || rgba[3] < 0.05) return SBTextToneUnknown;

    const double luminance =
        0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2];
    return luminance >= 0.5 ? SBTextToneWhite : SBTextToneBlack;
}

static SBTextTone sb_tone_from_status_bar(uint64_t bar, const char **source)
{
    if (!r_is_objc_ptr(bar)) return SBTextToneUnknown;

    if (r_responds_main(bar, "styleAttributes")) {
        uint64_t attrs = r_msg2_main(bar, "styleAttributes", 0, 0, 0, 0);
        if (r_is_objc_ptr(attrs)) {
            // The concrete text color is authoritative. The style integer can
            // still describe the base style while the live App's resolved
            // content is rendered in the opposite tone.
            if (r_responds_main(attrs, "textColor")) {
                uint64_t color = r_msg2_main(attrs, "textColor", 0, 0, 0, 0);
                const SBTextTone tone = sb_tone_from_color(color);
                if (tone != SBTextToneUnknown) {
                    *source = "statusbar-attributes-color";
                    return tone;
                }
            }
            if (r_responds_main(attrs, "style")) {
                const long long style =
                    (long long)r_msg2_main(attrs, "style", 0, 0, 0, 0);
                const SBTextTone tone = sb_tone_from_style(style);
                if (tone != SBTextToneUnknown) {
                    *source = "statusbar-attributes";
                    return tone;
                }
            }
        }
    }

    if (r_responds_main(bar, "foregroundColor")) {
        uint64_t color = r_msg2_main(bar, "foregroundColor", 0, 0, 0, 0);
        const SBTextTone tone = sb_tone_from_color(color);
        if (tone != SBTextToneUnknown) {
            *source = "statusbar-foreground";
            return tone;
        }
    }

    if (r_responds_main(bar, "style")) {
        const long long style =
            (long long)r_msg2_main(bar, "style", 0, 0, 0, 0);
        const SBTextTone tone = sb_tone_from_style(style);
        if (tone != SBTextToneUnknown) {
            *source = "statusbar-style";
            return tone;
        }
    }
    if (r_responds_main(bar, "textColor")) {
        uint64_t color = r_msg2_main(bar, "textColor", 0, 0, 0, 0);
        const SBTextTone tone = sb_tone_from_color(color);
        if (tone != SBTextToneUnknown) {
            *source = "statusbar-textcolor";
            return tone;
        }
    }
    return SBTextToneUnknown;
}

static SBTextTone sb_tone_from_manager(const char **source)
{
    uint64_t scene = r_main_window_scene();
    if (!r_is_objc_ptr(scene) || !r_responds_main(scene, "statusBarManager")) {
        return SBTextToneUnknown;
    }
    uint64_t manager = r_msg2_main(scene, "statusBarManager", 0, 0, 0, 0);
    if (!r_is_objc_ptr(manager)) return SBTextToneUnknown;

    if (r_responds_main(manager, "statusBarResolvedStyle")) {
        const long long style =
            (long long)r_msg2_main(manager, "statusBarResolvedStyle",
                                   0, 0, 0, 0);
        const SBTextTone tone = sb_tone_from_style(style);
        if (tone != SBTextToneUnknown) {
            *source = "manager-resolved";
            return tone;
        }
    }

    if (r_responds_main(manager, "statusBarStyle")) {
        const long long style =
            (long long)r_msg2_main(manager, "statusBarStyle", 0, 0, 0, 0);
        // UIStatusBarStyle: 1 = lightContent, 3 = darkContent. Value 2 is
        // the older dark-content representation used by some builds.
        if (style == 1) {
            *source = "manager-style";
            return SBTextToneWhite;
        }
        if (style == 2 || style == 3) {
            *source = "manager-style";
            return SBTextToneBlack;
        }
    }
    return SBTextToneUnknown;
}

static SBTextTone sb_tone_from_trait(uint64_t object, const char **source)
{
    if (!r_is_objc_ptr(object) || !r_responds_main(object, "traitCollection")) {
        return SBTextToneUnknown;
    }
    uint64_t traits = r_msg2_main(object, "traitCollection", 0, 0, 0, 0);
    if (!r_is_objc_ptr(traits) ||
        !r_responds_main(traits, "userInterfaceStyle")) {
        return SBTextToneUnknown;
    }
    const long long style =
        (long long)r_msg2_main(traits, "userInterfaceStyle", 0, 0, 0, 0);
    if (style == 2) {
        *source = "dark-trait";
        return SBTextToneWhite;
    }
    if (style == 1) {
        *source = "light-trait";
        return SBTextToneBlack;
    }
    return SBTextToneUnknown;
}

static _Atomic int gSBLastLoggedTone = 0;
static _Atomic uintptr_t gSBLastLoggedSource = 0;
static _Atomic unsigned long gSBPollCount = 0;

uint64_t statusbar_text_color_for_mode(StatusBarTextColorMode mode)
{
    if (mode != StatusBarTextColorWhite && mode != StatusBarTextColorBlack) {
        mode = StatusBarTextColorAuto;
    }
    const bool autoMode = mode == StatusBarTextColorAuto;

    SBTextTone tone = SBTextToneUnknown;
    const char *source = "manual";
    if (mode == StatusBarTextColorWhite) {
        tone = SBTextToneWhite;
    } else if (mode == StatusBarTextColorBlack) {
        tone = SBTextToneBlack;
    } else {
        const uint64_t bar = sb_visible_status_bar();
        tone = sb_tone_from_status_bar(bar, &source);
        if (tone == SBTextToneUnknown) {
            tone = sb_tone_from_trait(bar, &source);
        }
        if (tone == SBTextToneUnknown) {
            tone = sb_tone_from_manager(&source);
        }
        if (tone == SBTextToneUnknown) {
            tone = sb_tone_from_trait(sb_shared_application(), &source);
        }
        if (tone == SBTextToneUnknown) {
            tone = SBTextToneWhite;
            source = "fallback";
        }
    }

    const int previous = atomic_load_explicit(&gSBLastLoggedTone,
                                               memory_order_relaxed);
    const uintptr_t sourceToken = (uintptr_t)source;
    const uintptr_t previousSource =
        atomic_load_explicit(&gSBLastLoggedSource, memory_order_relaxed);
    if (previous != (int)tone || previousSource != sourceToken) {
        int expected = previous;
        if (atomic_compare_exchange_strong_explicit(
                &gSBLastLoggedTone, &expected, (int)tone,
                memory_order_relaxed, memory_order_relaxed)) {
            atomic_store_explicit(&gSBLastLoggedSource, sourceToken,
                                  memory_order_relaxed);
            log_user("[STATUSBAR] text color %s (mode=%s source=%s)\n",
                     tone == SBTextToneBlack ? "black" : "white",
                     mode == StatusBarTextColorWhite ? "white" :
                     mode == StatusBarTextColorBlack ? "black" : "auto",
                     source);
        }
    }

    if (autoMode) {
        const unsigned long poll =
            atomic_fetch_add_explicit(&gSBPollCount, 1,
                                      memory_order_relaxed) + 1;
        if (poll % 20 == 0) {
            log_user("[STATUSBAR] auto poll #%lu tone=%s source=%s\n",
                     poll, tone == SBTextToneBlack ? "black" : "white",
                     source);
        }
    }

    const uint64_t cls = r_class("UIColor");
    if (!r_is_objc_ptr(cls)) return 0;
    return r_msg2_main(cls,
                       tone == SBTextToneBlack ? "blackColor" : "whiteColor",
                       0, 0, 0, 0);
}
