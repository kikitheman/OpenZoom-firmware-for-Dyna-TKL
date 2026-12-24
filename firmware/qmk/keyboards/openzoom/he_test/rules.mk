# matrix.c reads the sensors and the switch contacts.
CUSTOM_MATRIX = lite
SRC += matrix.c he_usb.c
WS2812_DRIVER_REQUIRED = yes
# Settings live in memory only; this board never writes its own flash.
EEPROM_DRIVER = transient
