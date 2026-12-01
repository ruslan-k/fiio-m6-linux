#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

#ifndef HAL_PATH
#define HAL_PATH "/run/m6-bt/bluetooth.default.so"
#endif

/* ELF constructors run; exit before the host main or any HAL callback. */
__attribute__((constructor)) static void inspect_hal(void)
{
    if (signal(SIGALRM, SIG_DFL) == SIG_ERR)
        _exit(13);
    alarm(5);
    void *handle = dlopen(HAL_PATH, RTLD_NOW | RTLD_LOCAL);
    if (!handle) {
        dprintf(STDERR_FILENO, "M6_BT_HAL_DLOPEN_FAIL: %s\n", dlerror());
        _exit(10);
    }
    dlerror();
    void *module = dlsym(handle, "HMI");
    const char *error = dlerror();
    if (error || !module) {
        dprintf(STDERR_FILENO, "M6_BT_HAL_HMI_FAIL: %s\n",
                error ? error : "null module");
        _exit(11);
    }
    if (dprintf(STDOUT_FILENO,
                "M6_BT_HAL_HMI_OK_CALLBACKS_NOT_CALLED\n") < 0)
        _exit(12);
    _exit(0);
}
