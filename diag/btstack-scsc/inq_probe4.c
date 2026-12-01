
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>
static int fd;
static void snd(const unsigned char *b,int n){printf("TX ");for(int i=0;i<n;i++)printf("%02x",b[i]);printf("\n");fflush(stdout);write(fd,b,n);}
static void drain(int ms,const char*tag){
  int idle=0; while(idle<ms){struct pollfd pf={fd,POLLIN,0}; if(poll(&pf,1,50)<=0){idle+=50;continue;}
  unsigned char r[600]; ssize_t n=read(fd,r,sizeof r); if(n<=0){idle+=50;continue;} idle=0;
  printf("%s RX %zd: ",tag,n); for(ssize_t k=0;k<n&&k<48;k++)printf("%02x",r[k]); printf("\n"); fflush(stdout);}
}
int main(void){
  fd=open("/dev/scsc_h4_0",O_RDWR|O_NOCTTY|O_NONBLOCK); if(fd<0){perror("open");return 1;}
  unsigned char rst[4]={1,3,0x0c,0};
  unsigned char scn[5]={1,0x1a,0x0c,1,3};
  /* GIAC = 0x9E8B33 little-endian in params */
  unsigned char inqA[9]={1,0x01,0x04,5,0x33,0x8b,0x9e,0x0a,0x00};
  unsigned char inqB[8]={1,0x01,0x04,4,0x33,0x8b,0x9e,0x0a};
  unsigned char inqC[9]={1,0x01,0x04,5,0x33,0x8b,0x9e,0x04,0x00};
  snd(rst,4); drain(300,"rst");
  snd(scn,5); drain(300,"scan");
  printf("== A (5 params)\n"); snd(inqA,9); drain(1500,"A");
  printf("== C (5 params, 0x30)\n"); snd(inqC,9); drain(1500,"C");
  unsigned char can[4]={1,0x02,0x04,0};
  printf("== cancel\n"); snd(can,4); drain(400,"can");
  printf("== B (4 params)\n"); snd(inqB,8); drain(1500,"B");
  close(fd); return 0;}
