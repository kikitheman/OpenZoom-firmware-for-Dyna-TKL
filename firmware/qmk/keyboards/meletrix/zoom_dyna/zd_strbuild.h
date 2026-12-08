// SPDX-License-Identifier: GPL-3.0-or-later
// Tiny string builder for the radio's AT commands. Replaces snprintf, which pulled a general printf (about 2 KB) into the image
// for a handful of fixed strings and one or two small numbers. Same result as snprintf with "%s" and "%u": the text is cut off
// to fit (n - 1 characters) and always ends with a zero byte.
#pragma once
#include <stddef.h>

// Append s to b at index i (b has room for n bytes, n >= 1). Returns the new length.
static inline size_t zd_put(char *b, size_t n, size_t i, const char *s) {
    while (*s != 0 && i + 1 < n) b[i++] = *s++;
    b[i] = 0;
    return i;
}

// Append an unsigned decimal number. Returns the new length.
static inline size_t zd_putu(char *b, size_t n, size_t i, unsigned v) {
    char tmp[10];
    int  k = 0;
    do {
        tmp[k++] = (char)('0' + v % 10);
        v /= 10;
    } while (v != 0);
    while (k > 0 && i + 1 < n) b[i++] = tmp[--k];
    b[i] = 0;
    return i;
}
