#!/bin/sh
# Build the OpenZoom screen BLE beacon image: ble_beacon.bin (padded with 0xFF to the 0x26000-byte firmware area, like screen.bin).
# Build only. Do not write it to a module without reading docs/screen-bluetooth.md section 8.3.
# Optional second variant (the owner has not decided yet, nothing in the repository supplies it): EXTRA_CFLAGS='-DOZ_RF_TABLE_HEADER="rf_table_private.h"'
# with a header that the owner generates himself from his own private dump; see section 8.3 of the note.
# LOCAL-ONLY radio-table variant: RFTABLE=1 (with SLOW=6 etc.) -> <name>_rftable.bin; needs the private git-ignored rf_table_private.h; NEVER commit, publish or bundle it
# DEFAULT = fast quiet monitor image (see below); PLAIN=1 = original first beacon; WALK=1 SLOW=6 = old walkthrough
# Diagnostic variant v6 (live radio monitor in the advertising phase): SLOW=6 sh build.sh -> ble_beacon_slow6.bin; HCIRESET=skip / IRQ=poll as for v4
# Diagnostic variant v5 (v4 plus the RTOS hook, slot hook and option display): SLOW=5 sh build.sh -> ble_beacon_slow5.bin; HCIRESET=skip / IRQ=poll as for v4
# Diagnostic variant v4 (fault capture, HCI sub-steps, trim skipped): SLOW=4 sh build.sh -> ble_beacon_slow4.bin; add HCIRESET=skip and/or IRQ=poll (names get _skipreset / _poll)
# Diagnostic variant v3 (efuse trim in sub-steps): SLOW=3 sh build.sh -> ble_beacon_slow3.bin; SLOW=3 EFUSE=skip -> ble_beacon_slow3_skip.bin (no trim); SLOW=3 EFUSE=noapply -> ble_beacon_slow3_noapply.bin (read, no PMU writes)
# Diagnostic variant v2 (stage 1 in sub-steps, display re-initialised, backlight blink code): SLOW=2 sh build.sh -> ble_beacon_slow2.bin
# Diagnostic variant (large stage text, 1.5 s pause before each stage, 5 s "previous run did not end"): SLOW=1 sh build.sh -> ble_beacon_slow.bin
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
N=ble_beacon
# DEFAULT: the fast, quiet monitor image (v6 code, no holds, no backlight signal, advertising >= 120 s with live counters). PLAIN=1: the original
# first beacon without diagnostics. WALK=1 (with SLOW=6): the old step-by-step walkthrough (holds, backlight blinking) -> name _walk.
# MODE=conn: connectable advertising + connection events on the screen (ble_conn.bin); MODE=echo: also our L2CAP/ATT/GATT layer with the RX/TX echo service (ble_echo.bin)
if [ -z "$SLOW" ] && [ -z "$PLAIN" ]; then
    SLOW=6
    QUIET_DEFAULT=1
fi
if [ "$SLOW" = 4 ] || [ "$SLOW" = 5 ] || [ "$SLOW" = 6 ]; then
    N=ble_beacon_slow$SLOW
    if [ -n "$QUIET_DEFAULT" ]; then
        N=ble_beacon
    fi
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_SLOW$SLOW"
    if [ "$MODE" = conn ]; then
        N=ble_conn
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_CONN"
    elif [ "$MODE" = diag ]; then # connectable + scan response + receive diagnostics; OWN=random, ADVINT=<ms>
        N=ble_diag
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_DIAG"
        if [ "$OWN" = random ]; then
            N=${N}_rnd
            EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_OWN_RANDOM"
        fi
        if [ -n "$ADVINT" ]; then
            N=${N}_i$ADVINT
            EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_ADV_INT=$((ADVINT * 8 / 5))"
        fi
    elif [ "$MODE" = diagatt ]; then # as diag, plus our L2CAP/ATT/GATT echo service (the image that worked on hardware with the table)
        N=ble_diagatt
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_DIAG -DOZ_ATT"
    elif [ "$MODE" = auth ]; then # LOCAL-ONLY: as diagatt, plus the authenticated link (oz_auth.h); the image contains the test key of ble_key_private.h
        N=ble_auth
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_DIAG -DOZ_ATT -DOZ_AUTH"
    elif [ "$MODE" = authfast ]; then # LOCAL-ONLY: MODE=auth plus the speed options (docs 8.14): ATT MTU 247, 251-byte link-layer buffers, big chunks, data length, runtime experiments
        N=ble_auth_fast
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_DIAG -DOZ_ATT -DOZ_AUTH -DOZ_SPEED -DOZ_MTU=247u -DOZ_CFG_BUF=251u -DOZ_CFG_NUM=4u -DOZ_TXQ=4u "
    elif [ "$MODE" = echo ]; then
        N=ble_echo
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_ATT"
    fi
    if [ -n "$WALK" ]; then
        N=${N}_walk
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_WALK"
    fi
    if [ "$HCIRESET" = skip ]; then
        N=${N}_skipreset
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_HCI_RESET_SKIP"
    fi
    if [ "$IRQ" = poll ]; then
        N=${N}_poll
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_IRQ_POLL"
    fi
elif [ "$SLOW" = 3 ]; then
    N=ble_beacon_slow3
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_SLOW3"
    if [ "$EFUSE" = skip ]; then
        N=ble_beacon_slow3_skip
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_EFUSE_SKIP"
    elif [ "$EFUSE" = noapply ]; then
        N=ble_beacon_slow3_noapply
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_EFUSE_NOAPPLY"
    fi
elif [ "$SLOW" = 2 ]; then
    N=ble_beacon_slow2
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_SLOW2"
elif [ -n "$SLOW" ]; then
    N=ble_beacon_slow
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_SLOW"
fi
# RFSTEP=1: add the RF analog calibration sweep (docs 8.8); RFSTEP=2: also the vendor offset table from the local-only rf_cal_private.h. Names _rfstep1/_rfstep2.
if [ "$RFSTEP" = 1 ]; then
    N=${N}_rfstep1
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_RFSTEP"
elif [ "$RFSTEP" = 2 ]; then
    N=${N}_rfstep2
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_RFSTEP -DOZ_RF_CAL_HEADER=\"rf_cal_private.h\""
fi
if [ -n "$RFTABLE" ]; then # LOCAL ONLY: needs rf_table_private.h (git-ignored, made by the owner's private generator); the image must never be committed or shared
    N=${N}_rftable
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_RF_TABLE_HEADER=\"rf_table_private.h\""
fi
# RADIOBLOCK=1: the radio words come from the 256-byte block at flash offset 0x25F00 (empty in this build; the PC app or tools/radiowords_patch.py fills it in from
# the user's own module); without a valid block the image shows NO RADIO DATA and does not start the radio. No private header is needed. Name gets _blk.
if [ -n "$RADIOBLOCK" ]; then
    N=${N}_blk
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_RADIO_BLOCK"
fi
# TABLE BISECTION (needs RFTABLE=1; docs 8.9). RFMASK=<token>: ONE fixed mask applied at boot -> name _m<tag>. RFMASKS="tok,tok,..." (at most 8): the image
# cycles through the masks, RFWIN seconds each (default 50), with RFROUND=<id> -> name _bis<id>. Token: all | none | a-b+c-d (only these word indices) | !a-b (all except).
# RFRESET=1 (with RFMASKS): every window is a fresh start (system reset between windows; docs 8.9 bisr3).
# A token may be "label=expr" to choose the on-screen text (8 characters). Words not selected are put back to the value the radio block had before the table was written (the neutral value). Indices only; no table values appear anywhere.
if [ -n "$RFMASK" ] || [ -n "$RFMASKS" ]; then
    [ -n "$RFTABLE" ] || { echo "RFMASK needs RFTABLE=1" >&2; exit 1; }
    MASKS=${RFMASKS:-$RFMASK}
    TAG=$(echo "$MASKS" | tr '!+,-' 'xp__')
    if [ -n "$RFMASKS" ]; then
        N=${N}_bis${RFROUND:-r}
        EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_BISECT -DOZ_RFWIN=${RFWIN:-50}"
        [ -n "$RFRESET" ] && EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_BISRESET"
    else
        N=${N}_m$TAG
    fi
    $PYTHON - "$MASKS" <<'PYEOF'
import sys
toks = sys.argv[1].split(',')
assert 1 <= len(toks) <= 8
full = (1 << 84) - 1
def parse(t):
    if t == 'all': return full
    if t == 'none': return 0
    neg = t.startswith('!')
    m = 0
    for part in (t[1:] if neg else t).split('+'):
        a, _, c = part.partition('-')
        a = int(a); c = int(c) if c else a
        assert 0 <= a <= c <= 83
        for i in range(a, c + 1): m |= 1 << i
    return (full & ~m) if neg else m
labels = [t.split('=')[0] if '=' in t else t for t in toks]   # optional "label=expr" (label at most 8 characters on the screen)
toks = [t.split('=')[1] if '=' in t else t for t in toks]
ms = [parse(t) for t in toks]
o = open('rf_mask_cfg.h', 'w')
o.write('// generated by build.sh: word-index masks only (no table values); git-ignored\n#define OZ_NMASK %d\n' % len(ms))
o.write('static const uint32_t oz_masks[%d][3] = {%s};\n' % (len(ms), ','.join('{0x%08X,0x%08X,0x%08X}' % (m & 0xFFFFFFFF, (m >> 32) & 0xFFFFFFFF, m >> 64) for m in ms)))
o.write('static const char oz_mask_label[%d][9] = {%s};\n' % (len(ms), ','.join('"%s"' % t[:8] for t in labels)))
o.close()
PYEOF
    EXTRA_CFLAGS="$EXTRA_CFLAGS -DOZ_RF_MASKS"
fi
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common $EXTRA_CFLAGS -T ble_beacon.ld -o $N.elf ble_beacon.c
$OBJCOPY -O binary $N.elf ${N}_raw.bin
$PYTHON -c "
d = open('${N}_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('$N.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('$N.bin: %d bytes of image, padded to 0x26000' % len(d))
"
