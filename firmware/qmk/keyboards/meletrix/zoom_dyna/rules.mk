# 256 KB flash part; local linker script keeps code out of the settings sectors
MCU_LDSCRIPT = zoom_dyna_AT32F405xC
# QMK only enables this itself when the linker script comes from ChibiOS-Contrib
USE_CHIBIOS_CONTRIB = yes

# Settings (VIA) persist in internal flash, see config.h for the region.
EEPROM_DRIVER = wear_leveling
WEAR_LEVELING_DRIVER = embedded_flash

COMBO_ENABLE = yes
TAP_DANCE_ENABLE = yes
KEY_OVERRIDE_ENABLE = yes
WPM_ENABLE = yes              # words per minute for the OpenZoom screen firmware (status byte 19)

# Screen module (USART5) and wireless radio module (USART2).
UART_DRIVER_REQUIRED = yes
SRC += zd_rgb_flush.c zd_screen_clean.c zd_screen_hid.c zd_screen_keep.c wireless.c wireless_radio.c zd_sleep.c zd_trace.c zd_keys.c zd_socd.c zd_game.c zd_steer.c zd_xpad.c zd_batlog.c zd_smart.c zd_health.c zd_retro.c zd_cat.c zd_taphold.c zd_extras.c zd_appmap.c zd_layerlight.c zd_themelight.c zd_autocorrect.c zd_provision.c zd_btvia.c zd_lamps.c zd_held.c zd_proglight.c

# Web configurator Tool page: run-time debounce and USB polling rate.
DEBOUNCE_TYPE = custom
SRC += zd_debounce.c zd_tune.c zd_matrix.c zd_perkey.c zd_audio.c

# Custom RGB Matrix effect ZD_PERKEY (rgb_matrix_kb.inc)
RGB_MATRIX_CUSTOM_KB = yes

# Screen module update (docs/screen-update.md, the PC app's "Update screen firmware", tools/screenwrite.py):
# ON in every build. The keyboard only talks to the module after the app arms it, never in the background.
# Leave it out with "make <keyboard>:default ZD_SCREEN_ROM=no" (and ZD_SCREEN_ROM_RESTORE=no for just the write part).
ZD_SCREEN_ROM ?= yes
ZD_SCREEN_ROM_RESTORE ?= yes
ifeq ($(strip $(ZD_SCREEN_ROM)), yes)
    SRC += zd_screen_rom.c
    OPT_DEFS += -DZD_SCREEN_ROM=1
    # Also allow rewriting the module's firmware area (the app's screen update, winhid.py screen romrestore).
    ifeq ($(strip $(ZD_SCREEN_ROM_RESTORE)), yes)
        OPT_DEFS += -DZD_SCREEN_ROM_RESTORE=1
    endif
endif

# Release build: "make <keyboard>:default ZD_RELEASE=yes" leaves the debug logs out (ZD_DIAG 0, config.h).
ifeq ($(strip $(ZD_RELEASE)), yes)
    OPT_DEFS += -DZD_DIAG=0
endif

# Test build only: "ZD_BATPROBE=yes" adds the command of tools/batprobe.py, which tries guessed commands on the radio module.
ifeq ($(strip $(ZD_BATPROBE)), yes)
    OPT_DEFS += -DZD_BATPROBE
endif
EXTRALDFLAGS += -Wl,--wrap=get_usb_descriptor -Wl,--wrap=ws2812_flush -Wl,--wrap=raw_hid_send -Wl,--wrap=usbStart
