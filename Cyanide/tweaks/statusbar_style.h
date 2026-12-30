//
//  statusbar_style.h
//  Shared native status-bar text color policy for the status-bar overlays.
//

#ifndef statusbar_style_h
#define statusbar_style_h

#import <stdint.h>

typedef enum {
    StatusBarTextColorAuto = 0,
    StatusBarTextColorWhite = 1,
    StatusBarTextColorBlack = 2
} StatusBarTextColorMode;

// Returns a UIColor belonging to SpringBoard for the requested mode. In Auto
// mode it follows the foreground App scene's status-bar style request and,
// for system automatic/inherited styles, the foreground App's actual native
// status-bar color. Only a unique effectively-foreground App is used; otherwise
// the manager chain is retained. SpringBoard's own Home/Lock bar is only the
// no-App fallback.
uint64_t statusbar_text_color_for_mode(StatusBarTextColorMode mode);

// Monotonic value that advances when the resolved Auto color/source changes.
uint64_t statusbar_text_color_generation(void);

#endif /* statusbar_style_h */
