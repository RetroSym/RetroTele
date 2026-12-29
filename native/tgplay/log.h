// The sound engine's log calls (RetroYTM's log.h writes a file; this app keeps its own log).
#ifndef YT_LOG_H
#define YT_LOG_H
#include <e32std.h>
static inline void LogLine(const char*) {}
static inline void LogF(const char*, ...) {}
#endif
