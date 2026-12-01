
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <sys/socket.h>
#include <unistd.h>
#include <linux/netlink.h>
#include <linux/genetlink.h>

#define A_IFINDEX 3
#define A_FREQS 44
#define A_SSIDS 45
#define A_BSS 47

static int fd, fam = -1, seq = 4000;

static void attr(struct nlmsghdr *nh, int t, const void *d, int l){
    struct nlattr *a=(struct nlattr*)((char*)nh+NLMSG_ALIGN(nh->nlmsg_len));
    a->nla_type=(unsigned short)t; a->nla_len=(unsigned short)(NLA_HDRLEN+l);
    if(l) memcpy((char*)a+NLA_HDRLEN,d,(size_t)l);
    nh->nlmsg_len=NLMSG_ALIGN(nh->nlmsg_len)+NLA_ALIGN(a->nla_len);
}

/* CTRL_CMD_GETFAMILY by name; also returns the "scan" mcast group id */
static int lookup_family(const char *name, int *scan_group){
    char buf[512]; memset(buf,0,sizeof buf);
    struct nlmsghdr *nh=(struct nlmsghdr*)buf;
    nh->nlmsg_len=NLMSG_LENGTH(GENL_HDRLEN);
    nh->nlmsg_type=GENL_ID_CTRL; nh->nlmsg_flags=NLM_F_REQUEST; nh->nlmsg_seq=seq++;
    struct genlmsghdr *gh=(struct genlmsghdr*)NLMSG_DATA(nh);
    gh->cmd=CTRL_CMD_GETFAMILY; gh->version=1;
    attr(nh, CTRL_ATTR_FAMILY_NAME, name, (int)strlen(name)+1);
    if (send(fd,nh,nh->nlmsg_len,0)<0) return -1;
    char rb[8192]; int n=(int)recv(fd,rb,sizeof rb,0);
    if(n<=0) return -1;
    struct nlmsghdr *r=(struct nlmsghdr*)rb;
    if(r->nlmsg_type==NLMSG_ERROR){ printf("GETFAMILY err\n"); return -1; }
    struct genlmsghdr *g=(struct genlmsghdr*)NLMSG_DATA(r);
    struct nlattr *a=(struct nlattr*)((char*)g+GENL_HDRLEN);
    int rem=(int)r->nlmsg_len-NLMSG_LENGTH(GENL_HDRLEN), id=-1;
    while(rem>0 && a->nla_len>=4){
        int t=a->nla_type&0x3fff;
        if(t==CTRL_ATTR_FAMILY_ID) id=*(unsigned short*)((char*)a+4);
        else if(t==CTRL_ATTR_MCAST_GROUPS){
            unsigned char *p=(unsigned char*)a+4; int r2=a->nla_len-4;
            struct nlattr *grp=(struct nlattr*)p;
            while(r2>=4 && grp->nla_len>=4 && grp->nla_len<=r2){
                unsigned char *q=(unsigned char*)grp+4; int r3=grp->nla_len-4;
                struct nlattr *f=(struct nlattr*)q; int gid=-1; char gname[64]="";
                while(r3>=4 && f->nla_len>=4 && f->nla_len<=r3){
                    int ft=f->nla_type&0x3fff;
                    if(ft==CTRL_ATTR_MCAST_GRP_ID) gid=*(unsigned*)((char*)f+4);
                    else if(ft==CTRL_ATTR_MCAST_GRP_NAME){ int l=f->nla_len-4; if(l>63)l=63; memcpy(gname,(char*)f+4,(size_t)l); gname[l]=0; }
                    r3-=NLA_ALIGN(f->nla_len); f=(struct nlattr*)((char*)f+NLA_ALIGN(f->nla_len));
                }
                if(!strcmp(gname,"scan")){ *scan_group=gid; printf("scan group id=%d\n",gid); }
                r2-=NLA_ALIGN(grp->nla_len); grp=(struct nlattr*)((char*)grp+NLA_ALIGN(grp->nla_len));
            }
        }
        rem-=NLA_ALIGN(a->nla_len); a=(struct nlattr*)((char*)a+NLA_ALIGN(a->nla_len));
    }
    return id;
}

int main(void){
    fd=socket(AF_NETLINK,SOCK_RAW,NETLINK_GENERIC);
    if(fd<0){perror("socket");return 1;}
    struct sockaddr_nl sa; memset(&sa,0,sizeof sa); sa.nl_family=AF_NETLINK;
    bind(fd,(struct sockaddr*)&sa,sizeof sa);
    int scan_grp=-1;
    fam=lookup_family("nl80211",&scan_grp);
    printf("nl80211 family id=%d\n",fam);
    if(fam<0) return 1;
    if(scan_grp>0){ if(setsockopt(fd,SOL_NETLINK,NETLINK_ADD_MEMBERSHIP,&scan_grp,sizeof scan_grp)<0) perror("join"); else printf("joined scan group\n"); }

    int ifi=2; FILE*f=fopen("/sys/class/net/wlan0/ifindex","r");
    if(f){if(fscanf(f,"%d",&ifi)!=1)ifi=2;fclose(f);}

    char buf[1024]; memset(buf,0,sizeof buf);
    struct nlmsghdr *nh=(struct nlmsghdr*)buf;
    nh->nlmsg_len=NLMSG_LENGTH(GENL_HDRLEN); nh->nlmsg_type=(unsigned short)fam;
    nh->nlmsg_flags=NLM_F_REQUEST|NLM_F_ACK; nh->nlmsg_seq=seq++;
    struct genlmsghdr *gh=(struct genlmsghdr*)NLMSG_DATA(nh); gh->cmd=33; gh->version=1;
    attr(nh,A_IFINDEX,&ifi,4);
    { struct nlattr *nest=(struct nlattr*)((char*)nh+NLMSG_ALIGN(nh->nlmsg_len)); int st=nh->nlmsg_len;
      nh->nlmsg_len=NLMSG_ALIGN(nh->nlmsg_len)+NLA_HDRLEN;
      struct nlattr *in=(struct nlattr*)((char*)nh+NLMSG_ALIGN(nh->nlmsg_len));
      in->nla_type=1; in->nla_len=NLA_HDRLEN; nh->nlmsg_len=NLMSG_ALIGN(nh->nlmsg_len)+NLA_ALIGN(in->nla_len);
      nest->nla_type=(unsigned short)(A_SSIDS|(1<<15)); nest->nla_len=(unsigned short)(nh->nlmsg_len-st); }
    printf("trigger send=%d\n",(int)send(fd,nh,nh->nlmsg_len,0));

    int ev=0;
    for(int i=0;i<160;i++){
        char rb[65536]; int len=(int)recv(fd,rb,sizeof rb,MSG_DONTWAIT);
        if(len>0){
            struct nlmsghdr *r=(struct nlmsghdr*)rb;
            if(r->nlmsg_type==NLMSG_ERROR){ struct nlmsgerr *e=(struct nlmsgerr*)NLMSG_DATA(r);
                printf("ACK seq=%u err=%d\n",r->nlmsg_seq,e->error); }
            else { struct genlmsghdr *g=(struct genlmsghdr*)NLMSG_DATA(r);
                const char *nm = g->cmd==33?"TRIGGER_SCAN":g->cmd==34?"NEW_SCAN_RESULTS":g->cmd==35?"SCAN_ABORTED":g->cmd==32?"GET_SCAN":"?";
                printf("EVT %s cmd=%d seq=%u len=%u\n",nm,g->cmd,r->nlmsg_seq,r->nlmsg_len); ev++; }
        }
        usleep(250000);
    }
    printf("total events=%d\n",ev);
    return 0;
}
