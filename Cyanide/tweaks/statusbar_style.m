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
#import <pthread.h>
#import <stdio.h>
#import <string.h>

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
 * SpringBoard's own status-bar manager. Its statusBar is the Home/Lock/System
 * bar, not the separate native bar that SBDeviceApplicationSceneViewController
 * creates and styles for the foreground App. Keep this for the no-foreground-
 * App fallback only.
 */
static uint64_t sb_status_bar_manager(void)
{
    uint64_t scene = r_main_window_scene();
    if (r_is_objc_ptr(scene) && r_responds_main(scene, "statusBarManager")) {
        uint64_t manager =
            r_msg2_main(scene, "statusBarManager", 0, 0, 0, 0);
        if (r_is_objc_ptr(manager)) return manager;
    }

    uint64_t cls = r_class("SBWindowSceneStatusBarManager");
    if (!r_is_objc_ptr(cls) ||
        !r_responds_main(cls, "windowSceneStatusBarManagerForEmbeddedDisplay")) {
        return 0;
    }
    return r_msg2_main(cls, "windowSceneStatusBarManagerForEmbeddedDisplay",
                       0, 0, 0, 0);
}

/*
 * The App scene manager is the source of the foreground App's scene handles.
 * SBWindowScene.sceneManager is the primary accessor; SpringBoard._sceneManager
 * is the direct fallback because SBSceneManagerCoordinator is gone on iOS 27.
 */
static uint64_t sb_main_scene_manager(void)
{
    uint64_t scene = r_main_window_scene();
    if (r_is_objc_ptr(scene) && r_responds_main(scene, "sceneManager")) {
        uint64_t manager = r_msg2_main(scene, "sceneManager", 0, 0, 0, 0);
        if (r_is_objc_ptr(manager)) return manager;
    }

    uint64_t app = sb_shared_application();
    if (r_is_objc_ptr(app)) {
        uint64_t manager = r_ivar_value(app, "_sceneManager");
        if (r_is_objc_ptr(manager)) return manager;
    }

    uint64_t cls = r_class("SBSceneManagerCoordinator");
    if (r_is_objc_ptr(cls) &&
        r_responds_main(cls, "mainDisplaySceneManager")) {
        uint64_t manager =
            r_msg2_main(cls, "mainDisplaySceneManager", 0, 0, 0, 0);
        if (r_is_objc_ptr(manager)) return manager;
    }
    return 0;
}

/*
 * UIApplication.statusBar is an STUIStatusBar_Wrapper on iOS 17+. The wrapper
 * belongs to SpringBoard's own Home/Lock/System scene, not to the App scene
 * bar. Unwrapping is only part of the legacy fallback chain.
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

static uint64_t sb_visible_status_bar(uint64_t manager)
{
    if (r_is_objc_ptr(manager) && r_responds_main(manager, "statusBar")) {
        uint64_t bar = r_msg2_main(manager, "statusBar", 0, 0, 0, 0);
        if (r_is_objc_ptr(bar)) return sb_unwrap_status_bar(bar);
    }

    uint64_t app = sb_shared_application();
    if (!r_is_objc_ptr(app)) return 0;

    // SpringBoard's embedded-display bar is separate from its local scene bar.
    // It is still not the foreground App's scene bar, so use it only after the
    // foreground-App style lookup has failed or when no App is foreground.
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

static uint64_t sb_color_for_tone(SBTextTone tone)
{
    const uint64_t cls = r_class("UIColor");
    if (!r_is_objc_ptr(cls)) return 0;
    return r_msg2_main(cls,
                       tone == SBTextToneBlack ? "blackColor" : "whiteColor",
                       0, 0, 0, 0);
}

typedef struct {
    uint64_t classes[2];
    uint64_t labels[32];
    int labelCount;
    int visited;
    int budget;
    uint64_t isKindSelector;
} SBStatusBarLabelSearch;

static bool sb_view_is_kind(uint64_t view, uint64_t cls, uint64_t selector)
{
    if (!r_is_objc_ptr(view) || !r_is_objc_ptr(cls) || !selector) return false;
    return (r_msg(view, selector, cls, 0, 0, 0) & 0xff) != 0;
}

static void sb_collect_statusbar_labels(uint64_t view,
                                        SBStatusBarLabelSearch *search,
                                        int depth)
{
    if (!r_is_objc_ptr(view) || depth > 10 ||
        search->visited >= search->budget ||
        search->labelCount >=
            (int)(sizeof(search->labels) / sizeof(search->labels[0]))) {
        return;
    }
    search->visited++;
    for (int i = 0; i < 2; i++) {
        if (sb_view_is_kind(view, search->classes[i], search->isKindSelector)) {
            search->labels[search->labelCount++] = view;
            return;
        }
    }

    // Retain the immutable snapshot while its elements are traversed so a
    // status-bar rebuild cannot release a child view between bridge calls.
    uint64_t subviews = r_msg2_main_retained(view, "subviews");
    if (!r_is_objc_ptr(subviews)) return;
    uint64_t children[64];
    const int count = r_array_items_of_class(subviews, 0, children, 64);
    for (int i = 0; i < count; i++) {
        sb_collect_statusbar_labels(children[i], search, depth + 1);
    }
    r_release(subviews);
}

static uint64_t sb_label_text_color(uint64_t label)
{
    if (!r_is_objc_ptr(label) || !r_responds_main(label, "textColor")) return 0;
    const uint64_t color = r_msg2_main(label, "textColor", 0, 0, 0, 0);
    return r_is_objc_ptr(color) ? color : 0;
}

static bool sb_label_has_clock_text(uint64_t label)
{
    if (!r_is_objc_ptr(label) || !r_responds_main(label, "text")) return false;
    const uint64_t text = r_msg2_main(label, "text", 0, 0, 0, 0);
    if (!r_is_objc_ptr(text)) return false;
    char buffer[64] = {0};
    if (!r_read_nsstring(text, buffer, sizeof(buffer))) return false;
    return strchr(buffer, ':') != NULL;
}

/*
 * Read the color of the live native clock label in one UIStatusBar view tree.
 * Callers pass the specific bar they want (the Home/Lock bar or the App scene's
 * own bar); this function itself does not infer which bar is visible.
 */
static uint64_t sb_bar_label_color(uint64_t bar, const char **source)
{
    if (!r_is_objc_ptr(bar)) return 0;
    const uint64_t isKindSelector = r_sel("isKindOfClass:");
    if (!isKindSelector) return 0;

    SBStatusBarLabelSearch search;
    memset(&search, 0, sizeof(search));
    search.isKindSelector = isKindSelector;
    search.budget = 256;
    search.classes[0] = r_class("STUIStatusBarStringView");
    search.classes[1] = r_class("_UIStatusBarStringView");
    if (r_is_objc_ptr(search.classes[0]) || r_is_objc_ptr(search.classes[1])) {
        sb_collect_statusbar_labels(bar, &search, 0);
    }

    if (search.labelCount == 0) {
        memset(&search, 0, sizeof(search));
        search.isKindSelector = isKindSelector;
        search.budget = 256;
        search.classes[0] = r_class("UILabel");
        if (r_is_objc_ptr(search.classes[0])) {
            sb_collect_statusbar_labels(bar, &search, 0);
        }
    }
    if (search.labelCount == 0) return 0;

    uint64_t fallbackColor = 0;
    for (int i = 0; i < search.labelCount; i++) {
        const uint64_t color = sb_label_text_color(search.labels[i]);
        if (!r_is_objc_ptr(color)) continue;
        if (sb_label_has_clock_text(search.labels[i])) {
            *source = "statusbar-clock-color";
            return color;
        }
        if (!r_is_objc_ptr(fallbackColor)) fallbackColor = color;
    }
    if (r_is_objc_ptr(fallbackColor)) {
        *source = "statusbar-label-color";
        return fallbackColor;
    }
    return 0;
}

static uint64_t sb_clock_label_color(uint64_t manager, const char **source)
{
    if (!r_is_objc_ptr(manager) || !r_responds_main(manager, "statusBar")) {
        return 0;
    }
    const uint64_t bar = r_msg2_main(manager, "statusBar", 0, 0, 0, 0);
    if (!r_is_objc_ptr(bar)) return 0;
    return sb_bar_label_color(bar, source);
}

static uint64_t sb_manager_style_request_color(uint64_t manager,
                                               const char **source)
{
    if (!r_is_objc_ptr(manager)) return 0;
    static const char *const requestSelectors[] = {
        "frontmostStatusBarStyleRequest",
        "leadingStatusBarStyleRequest",
        "trailingStatusBarStyleRequest",
    };
    for (size_t i = 0;
         i < sizeof(requestSelectors) / sizeof(requestSelectors[0]); i++) {
        if (!r_responds_main(manager, requestSelectors[i])) continue;
        const uint64_t request =
            r_msg2_main(manager, requestSelectors[i], 0, 0, 0, 0);
        if (!r_is_objc_ptr(request)) continue;

        if (r_responds_main(request, "foregroundColor")) {
            const uint64_t color =
                r_msg2_main(request, "foregroundColor", 0, 0, 0, 0);
            if (r_is_objc_ptr(color)) {
                *source = "statusbar-style-request-color";
                return color;
            }
        }

        long long style = -1;
        if (r_responds_main(request, "resolvedStyle")) {
            style = (long long)r_msg2_main(request, "resolvedStyle",
                                           0, 0, 0, 0);
        } else if (r_responds_main(request, "style")) {
            style = (long long)r_msg2_main(request, "style", 0, 0, 0, 0);
        }
        const SBTextTone tone = sb_tone_from_style(style);
        if (tone != SBTextToneUnknown) {
            *source = "statusbar-style-request";
            return sb_color_for_tone(tone);
        }
    }
    return 0;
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

/*
 * Auto color for an App comes from the same style request that
 * SBDeviceApplicationSceneViewController hands to its own UIStatusBar:
 *   SBDeviceApplicationSceneHandle.currentEffectiveStatusBarStyleRequest
 * SBWindowSceneStatusBarManager.statusBar is SpringBoard's Home/Lock/System
 * bar and must not be used while an App is foreground.
 * Automatic/inherited styles (0/4/64/128) are resolved from the App scene's
 * own reuse-pool status bar, whose concrete label color is already resolved.
 * Only a unique effectively-foreground handle is used; an ambiguous set falls
 * through to the manager chain. An unresolved App keeps its own last resolved
 * tone instead of reusing another App's color or guessing from brightness.
 */
typedef struct {
    int handleCount;
    int foregroundCount;
    int styleRequest;
    int requestColor;
    int provider;
    long long resolvedStyle;
    long long requestStyle;
    long long handleStyle;
    long long providerStyle;
    int nativeBar;
    int nativeBarCount;
    const char *nativeBarSource;
    char bundle[48];
    char scene[96];
    const char *stage;
} SBAdaptiveProbe;

static void sb_probe_init(SBAdaptiveProbe *probe, const char *stage)
{
    memset(probe, 0, sizeof(*probe));
    probe->resolvedStyle = -1;
    probe->requestStyle = -1;
    probe->handleStyle = -1;
    probe->providerStyle = -1;
    probe->nativeBarCount = -1;
    probe->nativeBarSource = "none";
    probe->bundle[0] = '?';
    probe->bundle[1] = '\0';
    probe->scene[0] = '?';
    probe->scene[1] = '\0';
    probe->stage = stage;
}

static pthread_mutex_t gSBLastAppToneLock = PTHREAD_MUTEX_INITIALIZER;
static int gSBLastAppTone = 0;
static char gSBLastAppScene[96] = {0};

static void sb_last_app_tone_clear(void)
{
    pthread_mutex_lock(&gSBLastAppToneLock);
    gSBLastAppTone = 0;
    gSBLastAppScene[0] = '\0';
    pthread_mutex_unlock(&gSBLastAppToneLock);
}

static void sb_last_app_tone_store(SBTextTone tone, const char *scene)
{
    const bool validTone =
        tone == SBTextToneWhite || tone == SBTextToneBlack;
    const bool validScene =
        scene && scene[0] && !(scene[0] == '?' && scene[1] == '\0');
    pthread_mutex_lock(&gSBLastAppToneLock);
    if (validTone && validScene) {
        gSBLastAppTone = (int)tone;
        snprintf(gSBLastAppScene, sizeof(gSBLastAppScene), "%s", scene);
    } else {
        gSBLastAppTone = 0;
        gSBLastAppScene[0] = '\0';
    }
    pthread_mutex_unlock(&gSBLastAppToneLock);
}

static SBTextTone sb_last_app_tone_load(const char *scene)
{
    if (!scene || !scene[0] || (scene[0] == '?' && scene[1] == '\0')) {
        return SBTextToneUnknown;
    }
    SBTextTone tone = SBTextToneUnknown;
    pthread_mutex_lock(&gSBLastAppToneLock);
    if ((gSBLastAppTone == SBTextToneWhite ||
         gSBLastAppTone == SBTextToneBlack) &&
        strcmp(gSBLastAppScene, scene) == 0) {
        tone = (SBTextTone)gSBLastAppTone;
    }
    pthread_mutex_unlock(&gSBLastAppToneLock);
    return tone;
}

static bool sb_handle_is_effectively_foreground(uint64_t handle)
{
    if (!r_is_objc_ptr(handle)) return false;
    if (r_responds_main(handle, "isEffectivelyForeground")) {
        const uint64_t value =
            r_msg2_main(handle, "isEffectivelyForeground", 0, 0, 0, 0);
        return (value & 0xff) != 0;
    }
    const uint64_t value = r_ivar_value(handle, "_isEffectivelyForeground");
    return (value & 0xff) != 0;
}

/*
 * SBSceneManager keeps its foreground handles in a BSCopyingCacheSet, which
 * exposes immutableSet rather than NSSet's allObjects. Accept both shapes and
 * always return a retained immutable array snapshot.
 */
static uint64_t sb_foreground_handle_array(uint64_t manager)
{
    if (!r_is_objc_ptr(manager)) return 0;

    uint64_t source = 0;
    uint64_t ownedSource = 0;
    if (r_responds_main(manager, "externalForegroundApplicationSceneHandles")) {
        source = r_msg2_main_retained(
            manager, "externalForegroundApplicationSceneHandles");
        ownedSource = source;
    }
    if (!r_is_objc_ptr(source)) {
        source = r_ivar_value(
            manager, "_externalForegroundApplicationSceneHandles");
        ownedSource = 0;
    }
    if (!r_is_objc_ptr(source)) return 0;

    uint64_t array = 0;
    if (r_responds_main(source, "allObjects")) {
        array = r_msg2_main_retained(source, "allObjects");
    } else if (r_responds_main(source, "immutableSet")) {
        const uint64_t immutable =
            r_msg2_main_retained(source, "immutableSet");
        if (r_is_objc_ptr(immutable)) {
            if (r_responds_main(immutable, "allObjects")) {
                array = r_msg2_main_retained(immutable, "allObjects");
            }
            r_release(immutable);
        }
    } else if (ownedSource &&
               r_responds_main(source, "count") &&
               r_responds_main(source, "objectAtIndex:")) {
        array = source;
        ownedSource = 0;
    }

    if (r_is_objc_ptr(ownedSource)) r_release(ownedSource);
    return array;
}

static bool sb_read_style_value(uint64_t object,
                                const char *selector,
                                long long *value)
{
    if (!r_is_objc_ptr(object) || !r_responds_main(object, selector)) {
        return false;
    }
    const uint64_t raw = r_msg2_main(object, selector, 0, 0, 0, 0);
    if (!r_last_main_ok()) return false;
    *value = (long long)raw;
    return true;
}

/*
 * The App scene's native status bar is vended from SBWindowSceneStatusBarManager's
 * SBStatusBarReusePool. Its SBStatusBarContainer reason is
 * "<scene view controller class> - <scene identifier>". Resolve 0/4/64/128
 * styles from that real bar so the system's automatic-bias resolution is
 * already applied.
 */
static uint64_t sb_app_status_bar_for_handle(uint64_t handle,
                                             SBAdaptiveProbe *probe)
{
    if (!r_is_objc_ptr(handle) ||
        !r_responds_main(handle, "sceneIdentifier")) {
        return 0;
    }
    const uint64_t sceneIdentifier =
        r_msg2_main_retained(handle, "sceneIdentifier");
    if (!r_is_objc_ptr(sceneIdentifier)) return 0;
    char sceneID[96] = {0};
    const bool haveSceneID =
        r_read_nsstring(sceneIdentifier, sceneID, sizeof(sceneID));
    r_release(sceneIdentifier);
    if (!haveSceneID) return 0;

    const uint64_t manager = sb_status_bar_manager();
    if (!r_is_objc_ptr(manager)) return 0;

    uint64_t pool = 0;
    uint64_t ownedPool = 0;
    if (r_responds_main(manager, "reusePool")) {
        pool = r_msg2_main_retained(manager, "reusePool");
        ownedPool = pool;
    }
    if (!r_is_objc_ptr(pool)) {
        pool = r_ivar_value(manager, "_reusePool");
        ownedPool = 0;
    }
    if (!r_is_objc_ptr(pool)) return 0;

    uint64_t bar = 0;
    const uint64_t statusBars = r_ivar_value(pool, "_statusBars");
    const uint64_t containers =
        r_is_objc_ptr(statusBars)
            ? r_msg2_main_retained(statusBars, "allObjects")
            : 0;
    if (r_is_objc_ptr(containers)) {
        uint64_t containerList[64];
        const int count =
            r_array_items_of_class(containers, 0, containerList, 64);
        probe->nativeBarCount = count;
        for (int i = 0; i < count; i++) {
            const uint64_t container = containerList[i];
            if (!r_responds_main(container, "reason") ||
                !r_responds_main(container, "statusBar")) {
                continue;
            }
            const uint64_t reason =
                r_msg2_main(container, "reason", 0, 0, 0, 0);
            if (!r_is_objc_ptr(reason)) continue;
            char reasonText[192] = {0};
            if (!r_read_nsstring(reason, reasonText,
                                 sizeof(reasonText))) {
                continue;
            }
            if (!strstr(reasonText, sceneID) ||
                !strstr(reasonText, "DeviceApplicationSceneViewController")) {
                continue;
            }
            bar = r_msg2_main_retained(container, "statusBar");
            if (r_is_objc_ptr(bar)) break;
        }
        r_release(containers);
    }
    if (r_is_objc_ptr(ownedPool)) r_release(ownedPool);
    probe->nativeBar = r_is_objc_ptr(bar) ? 1 : 0;
    return bar;
}

static SBTextTone sb_tone_from_foreground_native_bar(uint64_t handle,
                                                     SBAdaptiveProbe *probe,
                                                     const char **source)
{
    uint64_t bar = sb_app_status_bar_for_handle(handle, probe);
    if (!r_is_objc_ptr(bar)) {
        probe->nativeBarSource = "none";
        return SBTextToneUnknown;
    }

    SBTextTone tone = SBTextToneUnknown;
    const char *detailSource = NULL;
    const uint64_t labelColor = sb_bar_label_color(bar, &detailSource);
    if (r_is_objc_ptr(labelColor)) {
        tone = sb_tone_from_color(labelColor);
        if (tone != SBTextToneUnknown) {
            probe->nativeBarSource = "label";
            *source = "statusbar-app-clock-color";
        }
    }
    if (tone == SBTextToneUnknown) {
        tone = sb_tone_from_status_bar(bar, &detailSource);
        if (tone != SBTextToneUnknown) {
            probe->nativeBarSource = "attrs";
            *source = "statusbar-app-attributes";
        }
    }
    if (tone == SBTextToneUnknown) {
        probe->nativeBarSource = "unresolved";
    }
    (void)detailSource;
    r_release(bar);
    return tone;
}

static void sb_probe_read_bundle_id(uint64_t handle, SBAdaptiveProbe *probe)
{
    if (!r_is_objc_ptr(handle) || !r_responds_main(handle, "application")) {
        return;
    }
    const uint64_t app = r_msg2_main(handle, "application", 0, 0, 0, 0);
    if (!r_is_objc_ptr(app) ||
        !r_responds_main(app, "bundleIdentifier")) {
        return;
    }
    const uint64_t identifier =
        r_msg2_main(app, "bundleIdentifier", 0, 0, 0, 0);
    if (!r_is_objc_ptr(identifier)) return;
    r_read_nsstring(identifier, probe->bundle, sizeof(probe->bundle));
}

static void sb_probe_read_scene_id(uint64_t handle, SBAdaptiveProbe *probe)
{
    if (!r_is_objc_ptr(handle) ||
        !r_responds_main(handle, "sceneIdentifier")) {
        return;
    }
    const uint64_t identifier =
        r_msg2_main_retained(handle, "sceneIdentifier");
    if (!r_is_objc_ptr(identifier)) return;
    r_read_nsstring(identifier, probe->scene, sizeof(probe->scene));
    r_release(identifier);
}

static void sb_format_probe(const SBAdaptiveProbe *probe,
                            char *out,
                            size_t outSize)
{
    if (!out || outSize == 0) return;
    snprintf(out, outSize,
             " handles=%d fg=%d req=%d reqColor=%d resolved=%lld reqStyle=%lld"
             " handle=%lld provider=%d providerStyle=%lld bid=%s"
             " bar=%d bars=%d barSrc=%s stage=%s",
             probe->handleCount,
             probe->foregroundCount,
             probe->styleRequest,
             probe->requestColor,
             probe->resolvedStyle,
             probe->requestStyle,
             probe->handleStyle,
             probe->provider,
             probe->providerStyle,
             probe->bundle,
             probe->nativeBar,
             probe->nativeBarCount,
             probe->nativeBarSource ? probe->nativeBarSource : "none",
             probe->stage ? probe->stage : "?");
}

static SBTextTone sb_tone_from_foreground_app(const char **source,
                                               SBAdaptiveProbe *probe)
{
    sb_probe_init(probe, "no-scene-manager");
    const uint64_t sceneManager = sb_main_scene_manager();
    if (!r_is_objc_ptr(sceneManager)) return SBTextToneUnknown;

    uint64_t handles = sb_foreground_handle_array(sceneManager);
    if (!r_is_objc_ptr(handles)) {
        probe->stage = "no-foreground-handles";
        return SBTextToneUnknown;
    }

    uint64_t handleList[16];
    const int handleCount =
        r_array_items_of_class(handles, 0, handleList, 16);
    probe->handleCount = handleCount;
    if (handleCount <= 0) {
        probe->stage = "no-foreground-app";
        sb_last_app_tone_clear();
        r_release(handles);
        return SBTextToneUnknown;
    }

    uint64_t chosen = 0;
    int foregroundCount = 0;
    for (int i = 0; i < handleCount; i++) {
        if (sb_handle_is_effectively_foreground(handleList[i])) {
            foregroundCount++;
            chosen = handleList[i];
        }
    }
    probe->foregroundCount = foregroundCount;
    if (foregroundCount == 0) {
        probe->stage = "no-foreground-app";
        sb_last_app_tone_clear();
        r_release(handles);
        return SBTextToneUnknown;
    }
    if (foregroundCount > 1) {
        probe->stage = "ambiguous-foreground-app";
        sb_last_app_tone_clear();
        r_release(handles);
        return SBTextToneUnknown;
    }
    probe->stage = "app-style-unresolved";
    sb_probe_read_bundle_id(chosen, probe);
    sb_probe_read_scene_id(chosen, probe);

    SBTextTone tone = SBTextToneUnknown;
    uint64_t request = 0;
    if (r_responds_main(chosen,
                        "currentEffectiveStatusBarStyleRequest")) {
        request = r_msg2_main_retained(
            chosen, "currentEffectiveStatusBarStyleRequest");
    }
    if (r_is_objc_ptr(request)) {
        probe->styleRequest = 1;
        if (r_responds_main(request, "foregroundColor")) {
            const uint64_t color =
                r_msg2_main(request, "foregroundColor", 0, 0, 0, 0);
            probe->requestColor = r_is_objc_ptr(color) ? 1 : 0;
            if (probe->requestColor) {
                tone = sb_tone_from_color(color);
                if (tone != SBTextToneUnknown) {
                    *source = "statusbar-app-color";
                }
            }
        }
        if (tone == SBTextToneUnknown &&
            sb_read_style_value(request, "style",
                                &probe->requestStyle)) {
            tone = sb_tone_from_style(probe->requestStyle);
            if (tone != SBTextToneUnknown) {
                *source = "statusbar-app-style";
            }
        }
    }

    // Concrete requested styles map directly. For default, automatic or
    // inherited styles, consult the App's actual native status bar before a
    // resolved/mirrored style value can short-circuit the lookup.
    if (tone == SBTextToneUnknown) {
        tone = sb_tone_from_foreground_native_bar(chosen, probe, source);
        if (tone != SBTextToneUnknown) probe->stage = "ok";
    }

    if (tone == SBTextToneUnknown && r_is_objc_ptr(request) &&
        sb_read_style_value(request, "resolvedStyle",
                            &probe->resolvedStyle)) {
        tone = sb_tone_from_style(probe->resolvedStyle);
        if (tone != SBTextToneUnknown) {
            *source = "statusbar-app-style";
        }
    }
    if (r_is_objc_ptr(request)) {
        r_release(request);
    }

    if (tone == SBTextToneUnknown &&
        sb_read_style_value(chosen, "currentStatusBarStyle",
                            &probe->handleStyle)) {
        tone = sb_tone_from_style(probe->handleStyle);
        if (tone != SBTextToneUnknown) {
            *source = "statusbar-app-status";
        }
    }

    if (tone == SBTextToneUnknown &&
        r_responds_main(chosen, "statusBarStateProvider")) {
        const uint64_t provider = r_msg2_main_retained(
            chosen, "statusBarStateProvider");
        if (r_is_objc_ptr(provider)) {
            probe->provider = 1;
            if (sb_read_style_value(provider, "statusBarStyle",
                                    &probe->providerStyle)) {
                tone = sb_tone_from_style(probe->providerStyle);
                if (tone != SBTextToneUnknown) {
                    *source = "statusbar-app-provider";
                }
            }
            r_release(provider);
        }
    }

    if (tone != SBTextToneUnknown) {
        sb_last_app_tone_store(tone, probe->scene);
        if (probe->stage &&
            strcmp(probe->stage, "app-style-unresolved") == 0) {
            probe->stage = "ok";
        }
    } else {
        const SBTextTone lastTone = sb_last_app_tone_load(probe->scene);
        if (lastTone != SBTextToneUnknown) {
            tone = lastTone;
            *source = "statusbar-app-last-known";
            probe->stage = "app-last-known";
        } else {
            tone = SBTextToneWhite;
            *source = "statusbar-app-fallback";
            probe->stage = "app-fallback";
        }
    }
    r_release(handles);
    return tone;
}

static _Atomic int gSBLastLoggedTone = 0;
static _Atomic uintptr_t gSBLastLoggedSource = 0;
static _Atomic unsigned long gSBPollCount = 0;
static _Atomic uint64_t gSBColorGeneration = 0;

uint64_t statusbar_text_color_generation(void)
{
    return atomic_load_explicit(&gSBColorGeneration, memory_order_relaxed);
}

static const char *sb_tone_name(SBTextTone tone)
{
    if (tone == SBTextToneBlack) return "black";
    if (tone == SBTextToneWhite) return "white";
    return "unknown";
}

uint64_t statusbar_text_color_for_mode(StatusBarTextColorMode mode)
{
    if (mode != StatusBarTextColorWhite && mode != StatusBarTextColorBlack) {
        mode = StatusBarTextColorAuto;
    }
    const bool autoMode = mode == StatusBarTextColorAuto;
    unsigned long poll = 0;
    if (autoMode) {
        poll = atomic_fetch_add_explicit(&gSBPollCount, 1,
                                         memory_order_relaxed) + 1;
    }

    SBTextTone tone = SBTextToneUnknown;
    const char *source = "manual";
    uint64_t nativeColor = 0;
    SBAdaptiveProbe probe;
    char probeText[448] = {0};
    memset(&probe, 0, sizeof(probe));
    if (mode == StatusBarTextColorWhite) {
        tone = SBTextToneWhite;
    } else if (mode == StatusBarTextColorBlack) {
        tone = SBTextToneBlack;
    } else {
        tone = sb_tone_from_foreground_app(&source, &probe);
        if (tone == SBTextToneUnknown) {
            const uint64_t manager = sb_status_bar_manager();
            nativeColor = sb_clock_label_color(manager, &source);
            if (!r_is_objc_ptr(nativeColor)) {
                nativeColor =
                    sb_manager_style_request_color(manager, &source);
            }
            if (r_is_objc_ptr(nativeColor)) {
                tone = sb_tone_from_color(nativeColor);
            } else {
                const uint64_t bar = sb_visible_status_bar(manager);
                tone = sb_tone_from_status_bar(bar, &source);
                if (tone == SBTextToneUnknown) {
                    tone = sb_tone_from_trait(bar, &source);
                }
                if (tone == SBTextToneUnknown) {
                    tone = sb_tone_from_manager(&source);
                }
                if (tone == SBTextToneUnknown) {
                    tone = sb_tone_from_trait(sb_shared_application(),
                                              &source);
                }
                if (tone == SBTextToneUnknown) {
                    tone = SBTextToneWhite;
                    source = "fallback";
                }
            }
        }
        sb_format_probe(&probe, probeText, sizeof(probeText));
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
            atomic_fetch_add_explicit(&gSBColorGeneration, 1,
                                      memory_order_relaxed);
            log_user("[STATUSBAR] text color %s (mode=%s source=%s)%s\n",
                     sb_tone_name(tone),
                     mode == StatusBarTextColorWhite ? "white" :
                     mode == StatusBarTextColorBlack ? "black" : "auto",
                     source,
                     probeText);
        }
    }

    if (autoMode && poll % 20 == 0) {
        log_user("[STATUSBAR] auto poll #%lu tone=%s source=%s%s\n",
                 poll, sb_tone_name(tone), source, probeText);
    }

    if (r_is_objc_ptr(nativeColor)) return nativeColor;
    return sb_color_for_tone(tone);
}
