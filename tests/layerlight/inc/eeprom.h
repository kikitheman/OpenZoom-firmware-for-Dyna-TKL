#pragma once
#define eeprom_read_block(d, a, n) memset(d, 0, n)
#define eeprom_update_block(d, a, n) ((void)(d))
