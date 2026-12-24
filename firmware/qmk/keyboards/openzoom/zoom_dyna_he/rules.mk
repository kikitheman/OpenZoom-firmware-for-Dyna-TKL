# matrix.c reads the sensors.
CUSTOM_MATRIX = lite
SRC += matrix.c
# Settings stay in the chip's flash, see config.h.
EEPROM_DRIVER = wear_leveling
WEAR_LEVELING_DRIVER = embedded_flash
