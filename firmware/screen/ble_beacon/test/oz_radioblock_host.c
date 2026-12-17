// Reads a block file (256 bytes) made by pc-app/openzoom_app/radiowords.py and prints "OK <15 words as hex>" or "INVALID".
// Used by pc-app/tests/test_radiowords_fw.py with SYNTHETIC words only. Build: gcc -Wall -Wextra -Werror -o oz_radioblock_host oz_radioblock_host.c
#include <stdio.h>
#include "../oz_radioblock.h"
int main(int argc, char **argv) {
    uint8_t  b[OZ_RB_SIZE];
    uint32_t w[OZ_RB_COUNT];
    if (argc < 2) {
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(b, 1, sizeof b, f) != sizeof b) {
        return 2;
    }
    fclose(f);
    if (!oz_rb_parse(b, w)) {
        printf("INVALID\n");
        return 0;
    }
    printf("OK");
    for (uint32_t i = 0; i < OZ_RB_COUNT; i++) {
        printf(" %08x", (unsigned)w[i]);
    }
    printf("\n");
    return 0;
}
