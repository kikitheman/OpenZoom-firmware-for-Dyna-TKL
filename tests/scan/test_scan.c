// SPDX-License-Identifier: GPL-2.0-or-later
// Electrical model test of the matrix reader in zd_matrix.c (docs/latency.md, stage 1).
// It is a MODEL (RC recovery of rows and columns, ideal diodes), not a measurement: it shows that the
// logic holds for any row/column recovery time in the range tried, and what the shortcuts without the
// confirm read / pressed wait would do. Build and run (QMK MSYS or any gcc), from tests/scan:
//   gcc -O1 -I. -I../../firmware/qmk/keyboards/meletrix/zoom_dyna -Dmatrix_read_rows_on_col=zd_read \
//       test_scan.c ../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_matrix.c -o test_scan -lm && ./test_scan
// Add -DZD_SCAN_PRESSED_US=10 -DZD_SCAN_CONFIRM_US=10 to test the shorter waits of the max build.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "quantum.h"
#include "zd_trace.h"
#ifdef ZD_SCAN_PRESSED_US
#    define ZD_SCAN_PRESSED_US_T ZD_SCAN_PRESSED_US
#else
#    define ZD_SCAN_PRESSED_US_T 30
#endif
#ifdef ZD_SCAN_CONFIRM_US
#    define ZD_SCAN_CONFIRM_US_T ZD_SCAN_CONFIRM_US
#else
#    define ZD_SCAN_CONFIRM_US_T 30
#endif

zd_trace_t   zd_trace;
matrix_row_t raw_matrix[MATRIX_ROWS];

void zd_cols_all(bool low);
void zd_read(matrix_row_t current_matrix[], uint8_t current_col, matrix_row_t row_shifter);

// ------------------------------------------------------------------ electrical model
static double tau_row_ns, tau_col_ns;
static double now_ns;
static double v_row[MATRIX_ROWS], v_col[MATRIX_COLS];
static int    row_dig[MATRIX_ROWS]; // input reads 0 below 1.0 V and 1 above 2.3 V (Schmitt trigger: 0.3 and 0.7 of 3.3 V)
static bool   col_low[MATRIX_COLS];
static bool   key[MATRIX_ROWS][MATRIX_COLS];
typedef struct { double t; int r, c; bool down; } ev_t;
static ev_t ev[200000];
static int  nev, iev;

static void model_step(double dt) {
    double fc = 1 - exp(-dt / tau_col_ns), fr = 1 - exp(-dt / tau_row_ns);
    for (int c = 0; c < MATRIX_COLS; c++) {
        if (col_low[c]) v_col[c] = 0;
        else v_col[c] += (3.3 - v_col[c]) * fc;
    }
    for (int r = 0; r < MATRIX_ROWS; r++) {
        bool pulled = false;
        for (int c = 0; c < MATRIX_COLS; c++)
            if (key[r][c] && v_col[c] < 0.4) pulled = true; // diode conducts: row follows column + Vf
        if (pulled) v_row[r] = 0.5;
        else v_row[r] += (3.3 - v_row[r]) * fr;
        if (v_row[r] < 1.0) row_dig[r] = 0;
        else if (v_row[r] > 2.3) row_dig[r] = 1;
    }
}

void sim_wait_ns(int ns) {
    double end = now_ns + ns;
    while (now_ns < end) {
        double dt = end - now_ns > 500 ? 500 : end - now_ns;
        while (iev < nev && ev[iev].t <= now_ns) {
            key[ev[iev].r][ev[iev].c] = ev[iev].down;
            iev++;
        }
        model_step(dt);
        now_ns += dt;
    }
}
void sim_col_output_low(pin_t p) { col_low[p - 100] = true; sim_wait_ns(50); }
void sim_col_input_pullup(pin_t p) { col_low[p - 100] = false; sim_wait_ns(50); }
int  sim_read_row(pin_t p) { sim_wait_ns(20); return row_dig[p]; }

// ------------------------------------------------------------------ comparison readers
static int wait_after_unselect_us = 30;
static void qmk_read(matrix_row_t cur[], uint8_t col, matrix_row_t shifter) { // QMK: wait after every column
    sim_col_output_low(100 + col);
    sim_wait_ns(250);
    for (int r = 0; r < MATRIX_ROWS; r++) {
        if (sim_read_row(r) == 0) cur[r] |= shifter; else cur[r] &= ~shifter;
    }
    sim_col_input_pullup(100 + col);
    sim_wait_ns(wait_after_unselect_us * 1000);
}
static void naive_read(matrix_row_t cur[], uint8_t col, matrix_row_t shifter) { // wait only after a pressed column, no confirm
    bool any = false;
    sim_col_output_low(100 + col);
    sim_wait_ns(250);
    for (int r = 0; r < MATRIX_ROWS; r++) {
        if (sim_read_row(r) == 0) { cur[r] |= shifter; any = true; } else cur[r] &= ~shifter;
    }
    sim_col_input_pullup(100 + col);
    if (any) sim_wait_ns(30000);
}
static void none_read(matrix_row_t cur[], uint8_t col, matrix_row_t shifter) { // no wait at all
    sim_col_output_low(100 + col);
    sim_wait_ns(250);
    for (int r = 0; r < MATRIX_ROWS; r++) {
        if (sim_read_row(r) == 0) cur[r] |= shifter; else cur[r] &= ~shifter;
    }
    sim_col_input_pullup(100 + col);
}
typedef void (*reader_t)(matrix_row_t[], uint8_t, matrix_row_t);

// ------------------------------------------------------------------ scenarios
static unsigned rng = 12345;
static unsigned rnd(void) { rng = rng * 1664525u + 1013904223u; return rng >> 8; }

static void reset_model(void) {
    memset(key, 0, sizeof key); memset(raw_matrix, 0, sizeof raw_matrix);
    memset(col_low, 0, sizeof col_low); memset(v_row, 0, sizeof v_row); for (int r = 0; r < MATRIX_ROWS; r++) row_dig[r] = 1;
    for (int c = 0; c < MATRIX_COLS; c++) v_col[c] = 3.3;
    for (int r = 0; r < MATRIX_ROWS; r++) v_row[r] = 3.3;
    now_ns = 0; nev = iev = 0;
}

// Random typing with bounce, many keys held. Returns glitches (a key reported although it was up during the whole scan,
// or reported up although it was down during the whole scan), and fills the mean scan time.
static long run_random(reader_t rd, double sim_ms, int held_keys, double *scan_us, long *nscans_out) {
    reset_model();
    // held keys
    for (int i = 0; i < held_keys; i++) { ev[nev++] = (ev_t){0, rnd() % MATRIX_ROWS, rnd() % MATRIX_COLS, true}; }
    // random edges with bounce (3 toggles within 0.5 ms)
    double t = 1e6;
    while (t < sim_ms * 1e6 && nev < 199990) {
        int r = rnd() % MATRIX_ROWS, c = rnd() % MATRIX_COLS;
        bool to = !(rnd() & 1);
        for (int b = 0; b < 3; b++) { ev[nev++] = (ev_t){t + b * 150000.0 + (rnd() % 50000), r, c, (b & 1) ? !to : to}; }
        ev[nev++] = (ev_t){t + 600000.0, r, c, to};
        t += 100000.0 + (rnd() % 3000000);
    }
    // sort events by time
    for (int i = 1; i < nev; i++) { ev_t x = ev[i]; int j = i - 1; while (j >= 0 && ev[j].t > x.t) { ev[j + 1] = ev[j]; j--; } ev[j + 1] = x; }
    long glitches = 0, nscans = 0; double scan_total = 0;
    static bool always_down[MATRIX_ROWS][MATRIX_COLS], ever_down[MATRIX_ROWS][MATRIX_COLS];
    while (now_ns < sim_ms * 1e6) {
        for (int r = 0; r < MATRIX_ROWS; r++) for (int c = 0; c < MATRIX_COLS; c++) { always_down[r][c] = key[r][c]; ever_down[r][c] = key[r][c]; }
        double t0 = now_ns;
        matrix_row_t cur[MATRIX_ROWS] = {0};
        // track key state through the scan: sample every column step
        for (int col = 0; col < MATRIX_COLS; col++) {
            rd(cur, col, (matrix_row_t)1 << col);
            for (int r = 0; r < MATRIX_ROWS; r++) { always_down[r][col] &= key[r][col]; ever_down[r][col] |= key[r][col]; }
        }
        // events during the scan also count: key state was sampled at column ends only, so widen with events in [t0, now]
        for (int i = 0; i < nev; i++) if (ev[i].t > t0 - 1 && ev[i].t <= now_ns) { ever_down[ev[i].r][ev[i].c] |= ev[i].down; always_down[ev[i].r][ev[i].c] &= ev[i].down; }
        for (int r = 0; r < MATRIX_ROWS; r++) for (int c = 0; c < MATRIX_COLS; c++) {
            bool rep = cur[r] >> c & 1;
            if (rep && !ever_down[r][c]) glitches++;
            if (!rep && always_down[r][c]) glitches++;
        }
        memcpy(raw_matrix, cur, sizeof cur);
        scan_total += now_ns - t0; nscans++;
        sim_wait_ns(20000); // rest of the main loop (about 20 us here; the real one is about 75 us)
    }
    *scan_us = scan_total / nscans / 1000; *nscans_out = nscans;
    return glitches;
}

// Held key next to a released neighbour on the same row: the neighbour's release must be seen.
static int run_stuck(reader_t rd) {
    reset_model();
    key[2][5] = true; key[2][6] = true; // both down
    matrix_row_t cur[MATRIX_ROWS] = {0};
    for (int i = 0; i < 3; i++) { for (int c = 0; c < MATRIX_COLS; c++) rd(cur, c, 1 << c); memcpy(raw_matrix, cur, sizeof cur); }
    key[2][6] = false; // release the neighbour, (2,5) stays held
    int ok = 0;
    for (int i = 0; i < 3; i++) { memset(cur, 0, sizeof cur); for (int c = 0; c < MATRIX_COLS; c++) rd(cur, c, 1 << c); memcpy(raw_matrix, cur, sizeof cur); }
    ok = !(cur[2] >> 6 & 1) && (cur[2] >> 5 & 1) && cur[0] == 0;
    return ok;
}

// One key pressed at a random moment inside an otherwise idle scan: count scans that report any key other than
// the pressed one (a ghost). Also gives the idle scan time and the time of the scan that sees the press.
static long run_press_window(reader_t rd, double *idle_us, double *press_us) {
    long ghosts = 0; double tp = 0; int np = 0;
    for (int trial = 0; trial < 3000; trial++) {
        reset_model();
        matrix_row_t cur[MATRIX_ROWS] = {0};
        double t0 = now_ns;
        for (int c = 0; c < MATRIX_COLS; c++) rd(cur, c, 1 << c);
        if (trial == 0) *idle_us = (now_ns - t0) / 1000;
        memcpy(raw_matrix, cur, sizeof cur);
        int r = rnd() % MATRIX_ROWS, c = rnd() % MATRIX_COLS;
        ev[nev++] = (ev_t){now_ns + (rnd() % 24000), r, c, true}; // inside the next scan (an idle scan takes about 8 to 20 us)
        for (int scan = 0; scan < 2; scan++) {
            memset(cur, 0, sizeof cur); t0 = now_ns;
            for (int cc = 0; cc < MATRIX_COLS; cc++) rd(cur, cc, 1 << cc);
            if (scan == 0) { tp += (now_ns - t0) / 1000; np++; }
            for (int rr = 0; rr < MATRIX_ROWS; rr++) for (int c2 = 0; c2 < MATRIX_COLS; c2++)
                if ((cur[rr] >> c2 & 1) && !(rr == r && c2 == c)) { ghosts++; goto next; }
            memcpy(raw_matrix, cur, sizeof cur);
        }
    next:;
    }
    *press_us = tp / np;
    return ghosts;
}

// The scan after zd_key_wait(): all columns were held low, a key went down at a random moment of that wait (or just after
// it), the columns were let go and the rest of the loop ran (3 to 60 us). Counts scans that report another key, and presses
// not seen by the second scan.
static long run_after_wait(void) {
    long bad = 0;
    for (int trial = 0; trial < 3000; trial++) {
        reset_model();
        int r = rnd() % MATRIX_ROWS, c = rnd() % MATRIX_COLS;
        ev[nev++] = (ev_t){500 + rnd() % 14000, r, c, true};
        zd_cols_all(true);
        sim_wait_ns(5000);
        while (now_ns < ev[0].t && now_ns < 10000) sim_wait_ns(100);
        zd_cols_all(false);
        sim_wait_ns(3000 + rnd() % 57000);
        matrix_row_t cur[MATRIX_ROWS];
        for (int scan = 0; scan < 2; scan++) {
            memset(cur, 0, sizeof cur);
            for (int cc = 0; cc < MATRIX_COLS; cc++) zd_read(cur, cc, 1 << cc);
            for (int rr = 0; rr < MATRIX_ROWS; rr++)
                if (cur[rr] & ~(rr == r ? 1 << c : 0)) { bad++; goto next; }
            memcpy(raw_matrix, cur, sizeof cur);
        }
        if (!(cur[r] >> c & 1)) bad++;
    next:;
    }
    return bad;
}

int main(void) {
    struct { const char *name; reader_t rd; } rds[] = {{"QMK 30us/col", qmk_read}, {"no confirm, wait after pressed", naive_read}, {"no waits at all", none_read}, {"zd_matrix.c", zd_read}};
    double pairs[][2] = {{1000, 1000}, {3000, 3000}, {6000, 6000}, {12000, 12000}, {25000, 25000}, {25000, 3000}, {3000, 25000}};
    int bad_zd = 0;
    printf("PRESSED_US=%d CONFIRM_US=%d\n", ZD_SCAN_PRESSED_US_T, ZD_SCAN_CONFIRM_US_T);
    printf("%-32s %8s %8s | %-22s | glitches per 100 ms of typing (0 / 3 / 8 keys held)\n", "reader", "tau_row", "tau_col", "stuck-neighbour test");
    for (int k = 0; k < 4; k++) {
        for (int i = 0; i < 7; i++) {
            {
                tau_row_ns = pairs[i][0]; tau_col_ns = pairs[i][1];
                int stuck = run_stuck(rds[k].rd);
                long g[3]; double us[3]; long n[3]; int held[3] = {0, 3, 8};
                for (int h = 0; h < 3; h++) { rng = 777 + h; g[h] = run_random(rds[k].rd, 100, held[h], &us[h], &n[h]); }
                printf("%-32s %6.0fus %6.0fus | %-22s | %5ld %5ld %5ld  (scan %.0f / %.0f / %.0f us)\n", rds[k].name, tau_row_ns / 1000, tau_col_ns / 1000,
                       stuck ? "ok" : "STUCK/GHOST", g[0], g[1], g[2], us[0], us[1], us[2]);
                if (k == 3 && (!stuck || g[0] || g[1] || g[2])) bad_zd++;
            }
        }
    }
    printf("\nOne key pressed at a random moment inside a scan (3000 trials): trials with a ghost key, idle scan, scan with the press\n");
    for (int k = 0; k < 4; k++) {
        for (int i = 0; i < 7; i++) {
            tau_row_ns = pairs[i][0]; tau_col_ns = pairs[i][1]; rng = 99;
            double idle, pr; long g = run_press_window(rds[k].rd, &idle, &pr);
            printf("%-32s %6.0fus %6.0fus | ghost trials %4ld / 3000 | idle scan %5.1f us, press scan %5.1f us\n", rds[k].name, tau_row_ns / 1000, tau_col_ns / 1000, g, idle, pr);
            if (k == 3 && g) bad_zd++;
        }
    }
    printf("\nFirst scans after the key-wake wait (3000 trials)\n");
    for (int i = 0; i < 7; i++) {
        tau_row_ns = pairs[i][0]; tau_col_ns = pairs[i][1]; rng = 7;
        long g = run_after_wait();
        printf("%6.0fus %6.0fus | wrong %4ld / 3000\n", tau_row_ns / 1000, tau_col_ns / 1000, g);
        if (g) bad_zd++;
    }
    printf("zd_matrix.c failures: %d\n", bad_zd);
    return bad_zd != 0;
}
