# Local override of QMK's GENERIC_AT32_F405XX board: only board.h differs
# (AT32F405KC instead of AT32F405KB). configs/ is still the generic board's.
BOARDSRC = $(CHIBIOS_CONTRIB)/os/hal/boards/AT_START_F405/board.c
# ":=" so this resolves to the keyboard folder before BOARD_PATH changes below.
BOARDINC := $(BOARD_PATH)/boards/GENERIC_AT32_F405XX
ALLCSRC += $(BOARDSRC)
ALLINC  += $(BOARDINC)
# platform.mk looks up configs/config.h through BOARD_PATH.
BOARD_PATH := $(TOP_DIR)/platforms/chibios/boards/GENERIC_AT32_F405XX
KEYBOARD_PATHS += $(BOARD_PATH)/configs
