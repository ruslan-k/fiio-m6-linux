#ifndef COMPAS_M6_DECON_H
#define COMPAS_M6_DECON_H
#include "lvgl.h"
lv_display_t *m6_decon_create(void);
bool m6_decon_failed(lv_display_t *display);
bool m6_decon_presented(lv_display_t *display);
void m6_decon_benchmark_start(lv_display_t *display);
int m6_decon_destroy(lv_display_t *display);
#endif
