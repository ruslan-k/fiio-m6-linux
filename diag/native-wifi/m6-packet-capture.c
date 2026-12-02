#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <linux/if_ether.h>
#include <linux/if_packet.h>
#include <net/if.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
/* Capture Ethernet frames without libpcap; deadline bounds RAM usage. */
int main(int argc,char **argv){
 if(argc!=4){fprintf(stderr,"usage: %s interface seconds output.pcap\n",argv[0]);return 2;}
 char *endarg; errno=0; long seconds=strtol(argv[2],&endarg,10);
 if(errno||*endarg||seconds<1||seconds>3600){fprintf(stderr,"seconds must be 1..3600\n");return 2;}
 unsigned idx=if_nametoindex(argv[1]); if(!idx){perror("if_nametoindex");return 1;}
 int fd=socket(AF_PACKET,SOCK_RAW,htons(ETH_P_ALL)); if(fd<0){perror("socket");return 1;}
 struct sockaddr_ll sa={.sll_family=AF_PACKET,.sll_protocol=htons(ETH_P_ALL),.sll_ifindex=idx};
 if(bind(fd,(void*)&sa,sizeof(sa))){perror("bind");return 1;}
 /* Linux old timestamp ABI avoids time64 socket options absent in kernel 3.18. */
 int one=1;if(setsockopt(fd,SOL_SOCKET,35,&one,sizeof(one))){perror("SO_TIMESTAMPNS_OLD");return 1;}
 FILE*f=fopen(argv[3],"wb"); if(!f){perror("fopen");return 1;}
 uint32_t hdr[]={0xa1b2c3d4,0x00040002,0,0,65535,1};
 if(fwrite(hdr,1,sizeof(hdr),f)!=sizeof(hdr))return 1;
 struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);time_t end=t.tv_sec+seconds;
 unsigned count=0;unsigned char buf[65535];
 while(1){clock_gettime(CLOCK_MONOTONIC,&t);if(t.tv_sec>=end)break;
  struct pollfd p={.fd=fd,.events=POLLIN};int ret=poll(&p,1,500);if(ret<0&&errno==EINTR)continue;if(ret<0){perror("poll");return 1;}if(!ret)continue;
  union {struct cmsghdr align; char data[256];} control;
  struct iovec iov={.iov_base=buf,.iov_len=sizeof(buf)};
  struct msghdr msg={.msg_iov=&iov,.msg_iovlen=1,.msg_control=control.data,.msg_controllen=sizeof(control.data)};
  ssize_t n=recvmsg(fd,&msg,0);if(n<0){perror("recvmsg");return 1;}
  if(msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC)){fprintf(stderr,"truncated capture\n");return 1;}
  int found=0;int64_t sec=0,nsec=0;
  for(struct cmsghdr*c=CMSG_FIRSTHDR(&msg);c;c=CMSG_NXTHDR(&msg,c)){
   if(c->cmsg_level!=SOL_SOCKET)continue;
   if(c->cmsg_type==35&&c->cmsg_len>=CMSG_LEN(2*sizeof(long))){long*ts=(long*)CMSG_DATA(c);sec=ts[0];nsec=ts[1];found=1;}
   /* musl may translate an old kernel timestamp to the time64 ancillary ABI. */
   if(c->cmsg_type==64&&c->cmsg_len>=CMSG_LEN(2*sizeof(int64_t))){int64_t*ts=(int64_t*)CMSG_DATA(c);sec=ts[0];nsec=ts[1];found=1;}
  }
  if(!found||sec<0||sec>UINT32_MAX||nsec<0||nsec>=1000000000){fprintf(stderr,"missing/invalid kernel timestamp\n");return 1;}
  uint32_t rh[]={(uint32_t)sec,(uint32_t)(nsec/1000),(uint32_t)n,(uint32_t)n};
  if(fwrite(rh,1,16,f)!=16||fwrite(buf,1,n,f)!=(size_t)n)return 1;
  count++;
 }
 struct tpacket_stats st={0};socklen_t len=sizeof(st);getsockopt(fd,SOL_PACKET,PACKET_STATISTICS,&st,&len);
 fprintf(stderr,"captured=%u socket_packets=%u socket_drops=%u\n",count,st.tp_packets,st.tp_drops);
 int err=fclose(f);close(fd);return err?1:0;
}
