//
//  statbar.h
//  StatBar port: reads battery temp + free RAM in our app process, then
//  installs/updates a dedicated SpringBoard overlay UIWindow via the
//  remote-call bridge.
//

#ifndef statbar_h
#define statbar_h

#import <stdbool.h>
#import "statusbar_style.h"

bool statbar_apply(bool celsius, bool showNet, bool showCPU, bool showLabels,
                   bool networkOnly, StatusBarTextColorMode textColorMode);
bool statbar_apply_in_session(bool celsius, bool showNet, bool showCPU,
                              bool showLabels, bool networkOnly,
                              StatusBarTextColorMode textColorMode);
// Recolor the existing label without refreshing its content. The caller must
// hold the SpringBoard RemoteCall lock.
bool statbar_update_text_color_in_session(uint64_t textColor);
bool statbar_stop_in_session(void);
void statbar_forget_remote_state(void);

#endif
