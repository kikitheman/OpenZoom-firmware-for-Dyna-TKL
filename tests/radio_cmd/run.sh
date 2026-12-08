#!/bin/bash
# Host test for zd_strbuild.h (needs gcc, for example C:/QMK_MSYS/mingw64/bin on PATH)
set -e
cd "$(dirname "$0")"
gcc -Wall -Wextra -o /tmp/test_strbuild test_strbuild.c
/tmp/test_strbuild
