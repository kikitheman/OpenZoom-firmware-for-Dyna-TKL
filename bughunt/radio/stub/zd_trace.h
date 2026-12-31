#pragma once
#include <stdint.h>
struct zd_run { uint16_t wake_link_ms; };
struct zd_tr { struct zd_run run[1]; uint8_t dropped_keys, sleep_reqs; };
extern struct zd_tr zd_trace;
#define zd_rlog_add(a, b) ((void)0)
