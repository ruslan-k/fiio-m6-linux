
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#include <linux/netlink.h>
#include <linux/genetlink.h>
int fd,seq=5000;
int main(void){
    fd=socket(AF_NETLINK,SOCK_RAW,NETLINK_GENERIC);
    struct sockaddr_nl sa; memset(&sa,0,sizeof sa); sa.nl_family=AF_NETLINK;
    bind(fd,(struct sockaddr*)&sa,sizeof sa);
    int ifi=2; FILE*f=fopen("/sys/class/net/wlan0/ifindex","r");
    if(f){if(fscanf(f,"%d",&ifi)!=1)ifi=2;fclose(f);}
    char buf[256]; memset(buf,0,sizeof buf);
    struct nlmsghdr*nh=(struct nlmsghdr*)buf;
    nh->nlmsg_len=NLMSG_LENGTH(GENL_HDRLEN); nh->nlmsg_type=19;
    nh->nlmsg_flags=NLM_F_REQUEST|NLM_F_DUMP; nh->nlmsg_seq=seq++;
    struct genlmsghdr*gh=(struct genlmsghdr*)NLMSG_DATA(nh); gh->cmd=32; gh->version=1;
    { struct nlattr*a=(struct nlattr*)((char*)nh+NLMSG_ALIGN(nh->nlmsg_len));
      a->nla_type=3; a->nla_len=NLA_HDRLEN+4; memcpy((char*)a+NLA_HDRLEN,&ifi,4);
      nh->nlmsg_len=NLMSG_ALIGN(nh->nlmsg_len)+NLA_ALIGN(a->nla_len); }
    send(fd,nh,nh->nlmsg_len,0);
    int bss=0,msgs=0;
    for(int i=0;i<40;i++){
        char rb[32768]; int n=(int)recv(fd,rb,sizeof rb,MSG_DONTWAIT);
        if(n>0){
            struct nlmsghdr*r=(struct nlmsghdr*)rb;
            if(r->nlmsg_type==NLMSG_DONE){ printf("DONE after %d msgs, bss=%d\n",msgs,bss); break; }
            if(r->nlmsg_type==NLMSG_ERROR){ printf("ERR\n"); break; }
            struct genlmsghdr*g=(struct genlmsghdr*)NLMSG_DATA(r);
            int rem=(int)r->nlmsg_len-NLMSG_LENGTH(GENL_HDRLEN);
            struct nlattr*a=(struct nlattr*)((char*)g+GENL_HDRLEN);
            while(rem>0&&a->nla_len>=4){ if((a->nla_type&0x3fff)==47) bss++; rem-=NLA_ALIGN(a->nla_len); a=(struct nlattr*)((char*)a+NLA_ALIGN(a->nla_len)); }
            msgs++;
        } else usleep(200000);
    }
    printf("TOTAL bss=%d msgs=%d\n",bss,msgs);
    return 0;
}
