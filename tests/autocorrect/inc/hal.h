#pragma once
#include <stdint.h>
typedef struct { int x; } BaseFlash;
typedef int flash_error_t;
extern BaseFlash EFLD1;
#define FLASH_NO_ERROR 0
#define HAL_RET_SUCCESS 0
static inline int  eflStart(BaseFlash *f, void *c) { (void)f; (void)c; return 0; }
static inline void eflStop(BaseFlash *f) { (void)f; }
flash_error_t flashStartEraseSector(BaseFlash *f, uint32_t sector);
static inline flash_error_t flashWaitErase(BaseFlash *f) { (void)f; return 0; }
flash_error_t flashProgram(BaseFlash *f, uint32_t at, uint32_t n, const uint8_t *d);
