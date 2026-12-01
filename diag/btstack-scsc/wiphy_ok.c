
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#include <linux/netlink.h>
#include <linux/genetlink.h>
int fd,seq=1800;
int main(void){
 fd=socket(AF_NETLINK,SOCK_RAW,NETLINK_GENERIC);
 struct sockaddr_nl sa;memset(&sa,0,sizeof sa);sa.nl_family=AF_NETLINK;bind(fd,(struct sockaddr*)&sa,sizeof sa);
 char buf[256];memset(buf,0,sizeof buf);
 struct nlmsghdr*nh=(struct nlmsghdr*)buf;
 nh->nlmsg_len=NLMSG_LENGTH(GENL_HDRLEN);nh->nlmsg_type=19;nh->nlmsg_flags=NLM_F_REQUEST|NLM_F_DUMP;nh->nlmsg_seq=seq++;
 struct genlmsghdr*gh=(struct genlmsghdr*)NLMSG_DATA(nh);gh->cmd=1;gh->version=1;
 send(fd,nh,nh->nlmsg_len,0);
 char rbuf[32768];recv(fd,rbuf,sizeof rbuf,0);
 struct nlmsghdr*r=(struct nlmsghdr*)rbuf;
 struct genlmsghdr*g=(struct genlmsghdr*)NLMSG_DATA(r);
 int rem=(int)r->nlmsg_len-NLMSG_LENGTH(GENL_HDRLEN);
 unsigned char*base=(unsigned char*)g+GENL_HDRLEN;
 struct nlattr*a=(struct nlattr*)base;
 int total=0,dis=0;
 while(rem>0&&a->nla_len>=4){
  if((a->nla_type&0x3fff)==22){
    /* payload: band entries; each entry is nla{len,type=0..1} whose payload = freq entries */
    unsigned char*p=(unsigned char*)a+4;int r2=a->nla_len-4;
    struct nlattr*b=(struct nlattr*)p;
    while(r2>=4&&b->nla_len>=4&&b->nla_len<=r2){
      unsigned char*q=(unsigned char*)b+4;int r3=b->nla_len-4;
      struct nlattr*c=(struct nlattr*)q;
      while(r3>=4&&c->nla_len>=4&&c->nla_len<=r3){
        if((c->nla_type&0x3fff)<=1){
          /* c payload = list of nla{len=0x14,type=0} each holding FREQ + MAXPOWER */
          unsigned char*f=(unsigned char*)c+4;int r4=c->nla_len-4;
          struct nlattr*fa=(struct nlattr*)f;
          while(r4>=4&&fa->nla_len>=4&&fa->nla_len<=r4){
            unsigned char*h=(unsigned char*)fa+4;int r5=fa->nla_len-4;
            struct nlattr*ha=(struct nlattr*)h;
            unsigned mhz=0,fw=0,mp=0;int have=0;
            while(r5>=4&&ha->nla_len>=4&&ha->nla_len<=r5){
              int ht=ha->nla_type&0x3fff;unsigned v=*(unsigned*)((char*)ha+4);
              if(ht==1){mhz=v;have=1;} else if(ht==2) fw=v; else if(ht==6||ht==5) mp=v;
              r5-=NLA_ALIGN(ha->nla_len);ha=(struct nlattr*)((char*)ha+NLA_ALIGN(ha->nla_len));
            }
            if(have){total++; if(fw&1)dis++; printf("  %4u MHz flags=0x%x maxpwr=%u\n",mhz,fw,mp);}
            r4-=NLA_ALIGN(fa->nla_len);fa=(struct nlattr*)((char*)fa+NLA_ALIGN(fa->nla_len));
          }
        }
        r3-=NLA_ALIGN(c->nla_len);c=(struct nlattr*)((char*)c+NLA_ALIGN(c->nla_len));
      }
      r2-=NLA_ALIGN(b->nla_len);b=(struct nlattr*)((char*)b+NLA_ALIGN(b->nla_len));
    }
    break;
  }
  rem-=NLA_ALIGN(a->nla_len);a=(struct nlattr*)((char*)a+NLA_ALIGN(a->nla_len));
 }
 printf("TOTAL=%d DISABLED=%d\n",total,dis);
 return 0;
}
