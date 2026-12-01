/* FiiO M6: LVGL RGB565 partial flush -> two fenced ION/DECON RGBA surfaces. */
#if defined(BOARD_FIIO_M6) && !defined(HOST_BUILD)
#define _GNU_SOURCE
#include "m6_decon.h"
#include "m6_decon_abi.h"
#include "m6_pixels.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#define W 480
#define H 800
#define BYTES (W*H*4)
struct surface { int fd, handle, fence; uint8_t *pixels; struct m6_dirty dirty; };
struct driver {
    int ion, fb, active, failed;
    int *close_status;
    unsigned frames, retired;
    int trace;
    uint8_t *shadow, *draw;
    struct surface s[2];
};

/* Application-only linker wrappers: do not rebuild or alter frozen musl. */
int __wrap___clock_gettime64(clockid_t clock, struct timespec *out) {
    struct { int32_t sec, nsec; } t;
    _Static_assert(SYS_clock_gettime32 == 263, "M6 compat clock syscall");
    if (syscall(SYS_clock_gettime32, clock, &t) < 0) return -1;
    out->tv_sec = t.sec; out->tv_nsec = t.nsec;
    return 0;
}
/* musl time(), clock() and timed waits use this internal time64 entry. */
int __wrap___clock_gettime(clockid_t clock, struct timespec *out) {
    return __wrap___clock_gettime64(clock, out);
}

static int retire(struct surface *s) {
    if (s->fence < 0) return 0;
    char path[64], name[128];
    snprintf(path,sizeof path,"/proc/self/fd/%d",s->fence);
    ssize_t n=readlink(path,name,sizeof name-1);
    if(n<0) return -1;
    name[n]=0;
    if(!strstr(name,"sync_fence") && !strstr(name,"sync-file")) return -1;
    struct pollfd p={.fd=s->fence,.events=POLLIN};
    int r; do {r=poll(&p,1,2000);} while(r<0 && errno==EINTR);
    if(r<=0 || !(p.revents&POLLIN) || (p.revents&(POLLERR|POLLNVAL))) {
        fprintf(stderr,"M6 retire failed fd=%d poll=%d revents=%x\n",s->fence,r,p.revents);
        return -1;
    }
    close(s->fence);s->fence=-1;
    return 0;
}

static void cleanup(struct driver *d) {
    if(d->frames) {
        struct m6_win_config_data off;memset(&off,0,sizeof off);off.fence=off.fd_odma=-1;
        if(ioctl(d->fb,M6_IOCTL_WIN_CONFIG,&off)<0) {perror("M6 disable");d->failed=1;}
        if(off.fence>=0) {struct surface tmp={.fence=off.fence};if(retire(&tmp)<0){close(off.fence);d->failed=1;}}
    }
    for(int i=0;i<2;i++) {
        int pending=d->s[i].fence>=0;
        if(retire(&d->s[i])<0 && d->s[i].fence>=0) {close(d->s[i].fence);d->failed=1;}
        else if(pending)++d->retired;
        if(d->s[i].pixels!=MAP_FAILED && munmap(d->s[i].pixels,BYTES)<0)d->failed=1;
        if(d->s[i].fd>=0)close(d->s[i].fd);
        if(d->s[i].handle) {
            struct m6_ion_handle h={.handle=d->s[i].handle};
            if(ioctl(d->ion,M6_ION_IOC_FREE,&h)<0){perror("M6 ION FREE");d->failed=1;}
        }
    }
    if(d->fb>=0)close(d->fb);
    if(d->ion>=0)close(d->ion);
    fprintf(stderr,"M6_DISPLAY_CLOSED frames=%u retired=%u failed=%d\n",d->frames,d->retired,d->failed);
    if(d->close_status)*d->close_status=d->failed?1:0;
    free(d->draw);free(d->shadow);free(d);
}
static void deleted(lv_event_t *event) { cleanup(lv_event_get_user_data(event)); }
int m6_decon_destroy(lv_display_t *display) {
    int result=0;
    struct driver *d=lv_display_get_driver_data(display);
    d->close_status=&result;
    lv_display_delete(display); /* LVGL synchronously dispatches LV_EVENT_DELETE. */
    return result;
}

static int present(struct driver *d) {
    int index=d->active<0?0:1-d->active;
    struct surface *s=&d->s[index];
    if(s->fence>=0) {errno=EBUSY;return -1;}
    struct m6_dirty *r=&s->dirty;
    if(r->x2>=0) for(int y=r->y1;y<=r->y2;y++) {
        size_t offset=(y*W+r->x1)*4;
        memcpy(s->pixels+offset,d->shadow+offset,(r->x2-r->x1+1)*4);
    }
    r->x2=-1;
    struct m6_ion_fd sync={.handle=s->handle,.fd=s->fd};
    if(ioctl(d->ion,M6_ION_IOC_SYNC,&sync)<0)return -1;
    struct m6_win_config_data config;memset(&config,0,sizeof config);
    config.fence=config.fd_odma=-1;
    struct m6_win_config *c=&config.config[0];
    c->state=M6_WIN_BUFFER;c->fd_idma[0]=s->fd;c->fd_idma[1]=c->fd_idma[2]=-1;
    c->fence_fd=-1;c->plane_alpha=255;c->blending=M6_BLENDING_NONE;
    c->idma_type=1;c->format=M6_FMT_RGBA_8888;
    c->src=(struct m6_frame){0,0,W,H,W,H};c->dst=c->src;
    if(ioctl(d->fb,M6_IOCTL_WIN_CONFIG,&config)<0)return -1;
    ++d->frames;
    if(config.fence<0){errno=EIO;return -1;}
    s->fence=config.fence;
    if(d->active>=0) {
        if(retire(&d->s[d->active])<0)return -1;
        ++d->retired;
    }
    d->active=index;
    if(d->trace) {
        struct timespec t;
        if(clock_gettime(CLOCK_MONOTONIC,&t)<0)return -1;
        unsigned long long ns=(unsigned long long)t.tv_sec*1000000000ULL+t.tv_nsec;
        fprintf(stderr,"M6_FRAME seq=%u ns=%llu\n",d->frames,ns);
    }
    if(d->frames==1 || d->frames%100==0)fprintf(stderr,"M6_PRESENT frames=%u\n",d->frames);
    return 0;
}

static void flush(lv_display_t *display,const lv_area_t *area,uint8_t *pixels) {
    struct driver *d=lv_display_get_driver_data(display);
    if(d->failed) {lv_display_flush_ready(display);return;}
    if(area->x1<0 || area->y1<0 || area->x2>=W || area->y2>=H || area->x2<area->x1 || area->y2<area->y1) {
        d->failed=1;lv_display_flush_ready(display);return;
    }
    int width=area->x2-area->x1+1;
    uint32_t stride=lv_draw_buf_width_to_stride(width,LV_COLOR_FORMAT_RGB565);
    for(int y=area->y1;y<=area->y2;y++) {
        const uint16_t *row=(const uint16_t *)(pixels+(y-area->y1)*stride);
        for(int x=area->x1;x<=area->x2;x++)m6_rgb565_rgba(row[x-area->x1],d->shadow+(y*W+x)*4);
    }
    for(int i=0;i<2;i++)m6_dirty_add(&d->s[i].dirty,area->x1,area->y1,area->x2,area->y2);
    if(lv_display_flush_is_last(display) && present(d)<0) {perror("M6 present");d->failed=1;}
    lv_display_flush_ready(display);
}

bool m6_decon_failed(lv_display_t *display) {
    struct driver *d=lv_display_get_driver_data(display);return d->failed!=0;
}
bool m6_decon_presented(lv_display_t *display) {
    struct driver *d=lv_display_get_driver_data(display);return d->frames>0 && !d->failed;
}

static void bench_x(void *object,int32_t x) {
    lv_obj_set_x(object,x);
    lv_display_trigger_activity(NULL); /* A supervised animation must not idle-suspend. */
}
void m6_decon_benchmark_start(lv_display_t *display) {
    const char *enabled=getenv("COMPAS_M6_BENCH");
    if(!enabled || strcmp(enabled,"1"))return;
    struct driver *d=lv_display_get_driver_data(display);
    d->trace=1;
    lv_obj_t *scene=lv_obj_create(lv_display_get_layer_top(display));
    lv_obj_set_pos(scene,0,0);lv_obj_set_size(scene,W,H);
    lv_obj_remove_flag(scene,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_pad_all(scene,0,0);
    lv_obj_set_style_radius(scene,0,0);lv_obj_set_style_border_width(scene,0,0);
    lv_obj_set_style_bg_color(scene,lv_color_hex(0x101820),0);
    lv_obj_set_style_bg_opa(scene,LV_OPA_COVER,0);
    lv_obj_set_style_text_color(scene,lv_color_white(),0);
    lv_obj_t *label=lv_label_create(scene);
    lv_label_set_text(label,"TOP LEFT (0,0) / LVGL 480x800");lv_obj_set_pos(label,8,8);
    label=lv_label_create(scene);lv_label_set_text(label,"BOTTOM RIGHT (479,799)");
    lv_obj_align(label,LV_ALIGN_BOTTOM_RIGHT,-8,-8);
    const uint32_t colors[]={0xff0000,0x00ff00,0x0000ff};
    for(int i=0;i<3;i++) {
        lv_obj_t *swatch=lv_obj_create(scene);
        lv_obj_set_pos(swatch,i*160,80);lv_obj_set_size(swatch,160,80);
        lv_obj_set_style_radius(swatch,0,0);lv_obj_set_style_border_width(swatch,0,0);
        lv_obj_set_style_bg_color(swatch,lv_color_hex(colors[i]),0);
        lv_obj_set_style_bg_opa(swatch,LV_OPA_COVER,0);
    }
    lv_obj_t *box=lv_obj_create(scene);lv_obj_set_size(box,64,64);lv_obj_set_pos(box,8,360);
    lv_obj_set_style_bg_color(box,lv_color_hex(0xffff00),0);
    lv_obj_set_style_bg_opa(box,LV_OPA_COVER,0);
    lv_anim_t animation;lv_anim_init(&animation);lv_anim_set_var(&animation,box);
    lv_anim_set_exec_cb(&animation,bench_x);lv_anim_set_values(&animation,8,W-72);
    lv_anim_set_duration(&animation,1800);lv_anim_set_reverse_duration(&animation,1800);
    lv_anim_set_repeat_count(&animation,LV_ANIM_REPEAT_INFINITE);lv_anim_start(&animation);
    fprintf(stderr,"M6_LVGL_BENCH_STARTED scene=480x800 swatches=RGB animation=yellow-box\n");
}

lv_display_t *m6_decon_create(void) {
    struct driver *d=calloc(1,sizeof *d);if(!d)return NULL;
    d->ion=d->fb=d->active=-1;
    for(int i=0;i<2;i++) {d->s[i].fd=d->s[i].fence=-1;d->s[i].pixels=MAP_FAILED;d->s[i].dirty=(struct m6_dirty){0,0,W-1,H-1};}
    d->shadow=calloc(1,BYTES);d->draw=malloc(W*40*2);
    if(!d->shadow || !d->draw)goto fail;
    for(int i=3;i<BYTES;i+=4)d->shadow[i]=255;
    d->ion=open("/dev/ion",O_RDWR|O_CLOEXEC);if(d->ion<0)goto fail;
    for(int i=0;i<2;i++) {
        struct m6_ion_alloc a={.len=BYTES,.heap_id_mask=1};
        if(ioctl(d->ion,M6_ION_IOC_ALLOC,&a)<0)goto fail;
        d->s[i].handle=a.handle;
        struct m6_ion_fd shared={.handle=a.handle,.fd=-1};
        if(ioctl(d->ion,M6_ION_IOC_SHARE,&shared)<0)goto fail;
        d->s[i].fd=shared.fd;
        d->s[i].pixels=mmap(NULL,BYTES,PROT_READ|PROT_WRITE,MAP_SHARED,shared.fd,0);
        if(d->s[i].pixels==MAP_FAILED)goto fail;
    }
    d->fb=open("/dev/graphics/fb0",O_RDWR|O_CLOEXEC);if(d->fb<0)goto fail;
    if(ioctl(d->fb,FBIOBLANK,FB_BLANK_UNBLANK)<0)goto fail;
    lv_display_t *display=lv_display_create(W,H);if(!display)goto fail;
    lv_display_set_driver_data(display,d);
    lv_display_set_color_format(display,LV_COLOR_FORMAT_RGB565);
    lv_display_set_buffers(display,d->draw,NULL,W*40*2,LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(display,flush);
    lv_display_add_event_cb(display,deleted,LV_EVENT_DELETE,d);
    fprintf(stderr,"M6_DISPLAY_READY 480x800 RGB565->RGBA ION=2\n");
    return display;
fail:
    perror("M6 display init");d->failed=1;cleanup(d);return NULL;
}
#endif
