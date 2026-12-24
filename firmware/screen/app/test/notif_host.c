// SPDX-License-Identifier: GPL-3.0-or-later
// Runs notif_read.h on the PC. Lines on stdin: "c <hex payload>" command 0x7C, "k <n>" a navigation key, "t <ms>" time passes,
// "o" the overview arrives, "g" the PC is gone, "p <page> <notifications page 0/1> <upload 0/1>" what shows, "h <n>" a key as screen.c takes it (reading,
// home, page keys not included), its answer has the page and "was for reading or home" at the end. After each: status, value, page read (0 = overview), pages, redraw wanted, frozen.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define TH_CODE
#define PC_PAGE_MAX 448u
#define THEME_HEADER 64u
static uint8_t        ram[8192], over[448];
#define NT_RAM ((uintptr_t)ram)
#define PC_PAGE_RAM ((uintptr_t)over)
static const uint8_t *th_pc_img[2];
static uint32_t       pc_page_id[2], ms_now = 4294960000u, rep_value; // the clock wraps during the test
static uint8_t        power_on = 1, page, page_change, up_cmd, rep_status;
static struct { uint8_t active; } up;
static uint8_t shown = 1; // the notifications page is showing
static int  builtin_shown(uint8_t k) { return shown && k == 2; }
static int  th_valid(const uint8_t *d, uint32_t n) { return n >= 64u && d[0] == 'O' && d[1] == 'Z'; }
static void send_reply(uint8_t cmd, uint8_t status, uint32_t value) { (void)cmd; rep_status = status; rep_value = value; }
#include "../notif_read.h"

int main(void) {
    static char line[1100];
    rest_ok = 1;
    while (fgets(line, sizeof line, stdin)) {
        static uint8_t p[512];
        uint32_t       n = 0;
        int took    = 0;
        page_change = rep_status = 0;
        rep_value = 0;
        if (line[0] == 'c') {
            for (char *q = line + 2; q[0] > ' ' && q[1] > ' '; q += 2) {
                char h[3] = {q[0], q[1], 0};
                p[n++] = (uint8_t)strtoul(h, 0, 16);
            }
            nt_command(p, n);
        } else if (line[0] == 'k') {
            nt_nav((uint8_t)atoi(line + 2));
        } else if (line[0] == 'p') {
            page      = (uint8_t)atoi(line + 2);
            shown     = line[4] == '1';
            up.active = line[6] == '1';
        } else if (line[0] == 'h') {
            uint8_t dir = (uint8_t)atoi(line + 2);
            took        = nt_nav(dir) || nav_home(dir);
        } else if (line[0] == 't') {
            ms_now += (uint32_t)atoi(line + 2);
        } else if (line[0] == 'o') {
            pc_page_id[0] = 1;
        } else {
            nt_drop();
        }
        int frozen = nt_task();
        nt_pick();
        int at = th_pc_img[0] >= ram && th_pc_img[0] < ram + sizeof ram ? (int)((th_pc_img[0] - ram) / PC_PAGE_MAX) + 1 : 0;
        printf("%u %u %d %u %u %d", rep_status, (unsigned)rep_value, at, nt_count, page_change != 0, frozen);
        if (line[0] == 'h') {
            printf(" %u %d", page, took);
        }
        printf("\n");
        fflush(stdout);
    }
    return 0;
}
