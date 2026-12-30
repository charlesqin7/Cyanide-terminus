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
// mode it follows the resolved style of SpringBoard's visible status bar.
uint64_t statusbar_text_color_for_mode(StatusBarTextColorMode mode);

#endif /* statusbar_style_h */
