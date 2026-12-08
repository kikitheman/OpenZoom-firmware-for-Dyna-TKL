// Host test: zd_strbuild.h gives the same text as the snprintf calls it replaced. Build and run: see tests/radio_cmd/run.sh
#include <stdio.h>
#include <string.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_strbuild.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void) {
    const char *base = "OpenZoom TKL";
    for (size_t n = 1; n <= 40; n++) {      // every buffer size, including ones that cut the text
        char a[64], b[64];
        for (unsigned v = 0; v < 300; v += 7) {
            memset(a, 'x', sizeof a); memset(b, 'x', sizeof b);
            snprintf(a, n, "AT+KEYBOARD=%u", v);
            size_t i = zd_put(b, n, 0, "AT+KEYBOARD=");
            zd_putu(b, n, i, v);
            CHECK(strcmp(a, b) == 0);
            memset(a, 'x', sizeof a); memset(b, 'x', sizeof b);
            snprintf(a, n, "AT+NAME=%s BT%u", base, v % 4);
            i = zd_put(b, n, 0, "AT+NAME=OpenZoom TKL BT");
            zd_putu(b, n, i, v % 4);
            CHECK(strcmp(a, b) == 0);
        }
        char a2[64], b2[64];
        snprintf(a2, n, "AT+BATCHARGE=%u", 3u);
        size_t j = zd_put(b2, n, 0, "AT+BATCHARGE=");
        zd_putu(b2, n, j, 3u);
        CHECK(strcmp(a2, b2) == 0);
        snprintf(a2, n, "AT");
        zd_put(b2, n, 0, "AT");
        CHECK(strcmp(a2, b2) == 0);
    }
    char c[8];
    zd_putu(c, sizeof c, 0, 0);   CHECK(strcmp(c, "0") == 0);
    zd_putu(c, sizeof c, 0, 4294967295u); CHECK(strcmp(c, "4294967") == 0); // cut to fit, like snprintf
    printf(fails ? "FAILED\n" : "ok\n");
    return fails != 0;
}
