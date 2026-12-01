
/* Decode hip4_sampler records: {u32 record_num; s64 ts; u32 record} packed = 16 bytes. */
#include <stdio.h>
#include <stdint.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
struct rec { uint32_t num; int64_t ts; uint32_t val; } __attribute__((packed));
int main(int argc,char**argv){
    int fd=open("/dev/hip4_0_sam_str",O_RDONLY|O_NONBLOCK);
    if(fd<0){perror("open");return 1;}
    unsigned char buf[65536];
    for(int i=0;i<24;i++){
        ssize_t n=read(fd,buf,sizeof buf);
        if(n<=0){usleep(300000);continue;}
        int cnt=(int)(n/sizeof(struct rec));
        for(int k=0;k<cnt;k++){
            struct rec r; memcpy(&r,buf+k*sizeof r,sizeof r);
            unsigned p1=(r.val>>24)&0xff,p2=(r.val>>16)&0xff,p3=(r.val>>8)&0xff,p4=r.val&0xff;
            printf("n=%u p1=0x%02x p2=0x%02x p3=0x%02x p4=0x%02x\n",r.num,p1,p2,p3,p4);
        }
        fflush(stdout);
    }
    return 0;
}
