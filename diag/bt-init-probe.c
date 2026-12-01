/* Does the stock Android bluedroid HAL initialise on plain ARM Linux? */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>

#define HAL "/run/m6-bt/bluetooth.default.so"

static volatile int cb_calls;
static int on_init(void)              { cb_calls++; printf("CB init\n");   return 0; }
static int on_enable(void)            { cb_calls++; printf("CB enable\n"); return 0; }
static int on_disable(void)           { cb_calls++; printf("CB disable\n"); return 0; }
static int on_props(void)             { cb_calls++; printf("CB props\n");  return 0; }
static int on_cleanup(void)           { cb_calls++; printf("CB cleanup\n"); return 0; }

int main(void)
{
    signal(SIGALRM, SIG_DFL);
    alarm(40);
    setvbuf(stdout, NULL, _IONBF, 0);

    void *h = dlopen(HAL, RTLD_NOW | RTLD_LOCAL);
    if (!h) { printf("DLOPEN_FAIL %s\n", dlerror()); return 10; }
    printf("DLOPEN_OK\n");

    void *hmi = dlsym(h, "HMI");
    if (!hmi) { printf("HMI_MISSING\n"); return 11; }
    uint32_t *m = (uint32_t *)hmi;
    printf("HMI tag=%08x id=%u name=%s author=%s methods=%p\n",
           m[0], m[1], (char *)m[2], (char *)m[3], (void *)(uintptr_t)m[4]);

    typedef struct { uint32_t size;
                     int (*init)(void *); int (*cleanup)(void);
                     int (*enable)(void); int (*disable)(void);
                     int (*get_adapter_properties)(void); } bt_if_t;
    bt_if_t *iface = (bt_if_t *)(uintptr_t)m[4];
    printf("IFACE size=%u init=%p cleanup=%p enable=%p disable=%p\n",
           iface->size, (void *)iface->init, (void *)iface->cleanup,
           (void *)iface->enable, (void *)iface->disable);

    /* bt_callbacks_t: size first, then function pointers. */
    static uintptr_t cbs[32];
    cbs[0] = sizeof cbs;
    cbs[1] = (uintptr_t)on_init;
    cbs[2] = (uintptr_t)on_enable;
    cbs[3] = (uintptr_t)on_disable;
    cbs[4] = (uintptr_t)on_cleanup;
    cbs[5] = (uintptr_t)on_props;

    int rc = iface->init(cbs);
    printf("INIT_RC %d callbacks=%d\n", rc, cb_calls);
    return rc == 0 ? 0 : 20;
}
