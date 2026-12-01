/* SCSC H4 transport for the Samsung char device: no termios, no line discipline. */
#define BTSTACK_FILE__ "btstack_uart_scsc.c"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include "btstack_uart.h"
#include "btstack_run_loop.h"
#include "btstack_debug.h"


static btstack_data_source_t ds;
static void (*block_received)(void);
static void (*block_sent)(void);

static const uint8_t *tx_data;
static uint16_t tx_len;

/* The driver hands out H4 fragments (1, 2, N bytes), so bytes left over from a
 * read belong to the next packet and must survive until h4 asks for them. */
static uint8_t sx_buf[600];
static uint16_t sx_len;

static void scsc_receive_block(uint8_t *buf, uint16_t len);

static void log_block(const char *tag, const uint8_t *b, uint16_t n)
{
    if (!n) return;
    char line[3 * 32 + 8];
    int o = 0;
    for (uint16_t i = 0; i < n && i < 32; i++) o += snprintf(line + o, sizeof line - o, "%02x", b[i]);
    log_info("%s %u %s", tag, n, line);
    dprintf(2, "SCSC_%s %u %s\n", tag, n, line);
}

static void process_write(btstack_data_source_t *d)
{
    if (!tx_len) return;
    log_block("TX", tx_data, tx_len);
    ssize_t n = write(d->source.fd, tx_data, tx_len);
    if (n < 0) {
        if (errno == EAGAIN || errno == EWOULDBLOCK) return;
        log_error("scsc write errno %d", errno);
        return;
    }
    tx_data += n;
    tx_len  -= (uint16_t)n;
    if (tx_len) {
        btstack_run_loop_enable_data_source_callbacks(d, DATA_SOURCE_CALLBACK_WRITE);
    } else {
        btstack_run_loop_disable_data_source_callbacks(d, DATA_SOURCE_CALLBACK_WRITE);
        if (block_sent) block_sent();
    }
}

static void process(btstack_data_source_t *d, btstack_data_source_callback_type_t type)
{
    if (type == DATA_SOURCE_CALLBACK_WRITE) {
        process_write(d);
    } else if (!tx_len && block_received) {
        block_received();   /* flush: hand h4 whatever arrived (was a spin on len=0) */
    }
}

static int scsc_open(void)
{
    int fd = open("/dev/scsc_h4_0", O_RDWR | O_NOCTTY | O_NONBLOCK);
    if (fd < 0) {
        log_error("scsc open failed: %d", errno);
        return -1;
    }
    ds.source.fd = fd;
    btstack_run_loop_set_data_source_fd(&ds, fd);
    btstack_run_loop_set_data_source_handler(&ds, &process);
    btstack_run_loop_add_data_source(&ds);
    btstack_run_loop_enable_data_source_callbacks(&ds, DATA_SOURCE_CALLBACK_READ);
    log_info("scsc h4 open fd %d", fd);
    return 0;
}

static int scsc_close(void)
{
    btstack_run_loop_remove_data_source(&ds);
    if (ds.source.fd >= 0) close(ds.source.fd);
    ds.source.fd = -1;
    return 0;
}

static int  scsc_get_supported_sleep_modes(void)        { return 0; }
static void scsc_set_sleep(btstack_uart_sleep_mode_t m) { (void)m; }
static void scsc_set_wakeup_handler(void (*h)(void))    { (void)h; }
static void scsc_set_block_received(void (*h)(void))    { block_received = h; }
static void scsc_set_block_sent(void (*h)(void))        { block_sent = h; }
static int  scsc_set_baudrate(uint32_t b)               { (void)b; return 0; }
static int  scsc_set_parity(int p)                      { (void)p; return 0; }
static int  scsc_set_flowcontrol(int f)                 { (void)f; return 0; }

static void scsc_receive_block(uint8_t *buf, uint16_t len)
{
    /* h4 asks for the outstanding bytes of the packet it is parsing. Never block
     * waiting for them: buffer what arrived and return; h4 retries on the next
     * readable event. */
    if (sx_len < len) {
        ssize_t n = read(ds.source.fd, sx_buf + sx_len, sizeof sx_buf - sx_len);
        if (n > 0) sx_len += (uint16_t)n;
    }
    if (sx_len < len) {
        btstack_run_loop_enable_data_source_callbacks(&ds, DATA_SOURCE_CALLBACK_READ);
        return;
    }
    if (buf == NULL) return;   /* h4 re-asks on the next readable event */
    memcpy(buf, sx_buf, len);
    if (sx_len > len) {
        memmove(sx_buf, sx_buf + len, sx_len - len);
        sx_len -= len;
    } else {
        sx_len = 0;
    }
    log_block("RX", buf, len);
    if (block_received) block_received();
}

static void scsc_send_block(const uint8_t *data, uint16_t len)
{
    tx_data = data;
    tx_len  = len;
    process_write(&ds);
}

static int scsc_init(const btstack_uart_config_t *cfg)
{
    (void)cfg;
    ds.source.fd = -1;
    return 0;
}

static const btstack_uart_t scsc_uart = {
    .init                      = &scsc_init,
    .open                      = &scsc_open,
    .close                     = &scsc_close,
    .set_block_received        = &scsc_set_block_received,
    .set_block_sent            = &scsc_set_block_sent,
    .set_baudrate              = &scsc_set_baudrate,
    .set_parity                = &scsc_set_parity,
    .set_flowcontrol           = &scsc_set_flowcontrol,
    .receive_block             = &scsc_receive_block,
    .send_block                = &scsc_send_block,
    .get_supported_sleep_modes = &scsc_get_supported_sleep_modes,
    .set_sleep                 = &scsc_set_sleep,
    .set_wakeup_handler        = &scsc_set_wakeup_handler,
    .set_frame_received        = NULL,
    .set_frame_sent            = NULL,
    .receive_frame             = NULL,
    .send_frame                = NULL,
};

const btstack_uart_t * btstack_uart_scsc_instance(void)
{
    return &scsc_uart;
}
