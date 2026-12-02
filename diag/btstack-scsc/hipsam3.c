/* hip4 sampler reader: READY, errno-aware, monotonic deadline, no FIFO overflow drops.
 * Only prints CTRL/FAPI records (val high byte 0x20..0x2f) to keep the file small. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include <time.h>
struct rec { uint32_t num; int64_t ts; uint32_t val; } __attribute__((packed));
static double now(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec + t.tv_nsec/1e9; }
int main(int argc,char**argv){
    double secs = argc>1 ? atof(argv[1]) : 30.0;
    int fd=open("/dev/hip4_0_sam_str",O_RDONLY|O_NONBLOCK);
    if(fd<0){perror("open");return 1;}
    printf("READY pid=%d fd=%d secs=%.0f\n",(int)getpid(),fd,secs); fflush(stdout);
    unsigned char buf[65536], carry[16]; int cfill=0;
    double t0=now(); long total=0, kept=0; int eagain=0,eio=0,eint=0;
    while(now()-t0 < secs){
        ssize_t n=read(fd,buf,sizeof buf);
        if(n<0){
            if(errno==EAGAIN||errno==EWOULDBLOCK){eagain++;usleep(20000);continue;}
            if(errno==EINTR){eint++;continue;}
            eio++; fprintf(stderr,"read errno=%d (%s)\n",errno,strerror(errno)); break;
        }
        if(n==0){eio++; break;}
        total+=n;
        unsigned char *p=buf; ssize_t len=n;
        if(cfill){ /* complete a record split across reads */
            int need=sizeof(struct rec)-cfill;
            if(len<need){memcpy(carry+cfill,p,len);cfill+=len;continue;}
            memcpy(carry+cfill,p,need);p+=need;len-=need;
            struct rec r; memcpy(&r,carry,sizeof r);
            unsigned p1=(r.val>>24)&0xff;
            if(p1>=0x20&&p1<0x30){printf("t=%.3f n=%u v=0x%08x\n",now()-t0,r.num,r.val);kept++;}
            cfill=0;
        }
        int cnt=(int)(len/sizeof(struct rec));
        for(int k=0;k<cnt;k++){
            struct rec r; memcpy(&r,p+k*sizeof r,sizeof r);
            unsigned p1=(r.val>>24)&0xff;
            if(p1>=0x20&&p1<0x30){printf("t=%.3f n=%u v=0x%08x\n",now()-t0,r.num,r.val);kept++;}
        }
        ssize_t rest=len-cnt*(ssize_t)sizeof(struct rec);
        if(rest>0){memcpy(carry,p+cnt*sizeof(struct rec),rest);cfill=(int)rest;}
        fflush(stdout);
    }
    fprintf(stderr,"done bytes=%ld kept=%ld eagain=%d eint=%d eio=%d\n",total,kept,eagain,eint,eio);
    return 0;
}
