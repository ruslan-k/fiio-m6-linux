/* Hosted M6 GUI only: private PID/mount/UTS namespaces and no capabilities. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/capability.h>
#include <limits.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#define ROOT "/data/local/br"
static volatile sig_atomic_t child_pid;
static void forward(int sig) { if(child_pid>0)kill(child_pid,sig); }
static void fail(const char *s) { perror(s);_exit(1); }
static void directory(const char *s) {if(mkdir(s,0755)<0 && errno!=EEXIST)fail(s);}
static void join(char out[512],const char *s) {if(snprintf(out,512,ROOT"/%s",s)>=512)fail("path length");}

static int open_boot_accept(void) {
    int fd=open("/etc/m6-boot-accepted",O_RDWR|O_NOFOLLOW|O_CLOEXEC);
    if(fd<0) {if(errno==ENOENT)return -1;fail("boot acceptance file");}
    struct stat st;char state;
    if(fstat(fd,&st)||!S_ISREG(st.st_mode)||st.st_uid!=0||(st.st_mode&077)||st.st_size!=1||
       pread(fd,&state,1,0)!=1||(state!='0'&&state!='1')) {
        errno=EPERM;fail("boot acceptance file");
    }
    return fd;
}

static int sandbox_ready(pid_t pid,const struct stat *expected) {
    char path[64],line[256];struct stat actual;
    snprintf(path,sizeof path,"/proc/%ld/exe",(long)pid);
    if(stat(path,&actual)||actual.st_dev!=expected->st_dev||actual.st_ino!=expected->st_ino)return 0;
    snprintf(path,sizeof path,"/proc/%ld/status",(long)pid);
    FILE *f=fopen(path,"r");if(!f)return 0;
    /* M6 omits NoNewPrivs in proc; our child must pass SET_NO_NEW_PRIVS before exec. */
    unsigned masks=0,nnp=1;unsigned long long bits;
    while(fgets(line,sizeof line,f)) {
        if(sscanf(line,"CapInh: %llx",&bits)==1||sscanf(line,"CapPrm: %llx",&bits)==1||
           sscanf(line,"CapEff: %llx",&bits)==1||sscanf(line,"CapBnd: %llx",&bits)==1) {
            if(bits){fclose(f);return 0;}masks++;
        }
        sscanf(line,"NoNewPrivs: %u",&nnp);
    }
    fclose(f);return masks==4&&nnp==1;
}

int main(int argc,char **argv) {
    int test=argc==2 && !strcmp(argv[1],"--self-test");
    if(argc>1 && !test)return 2;
    setvbuf(stdout,NULL,_IONBF,0);setvbuf(stderr,NULL,_IONBF,0);
    int accepted=test ? -1 : open_boot_accept();struct stat expected;
    if(accepted>=0&&stat(ROOT"/opt/compas/compas_player_target_fiio_m6",&expected))fail("expected player");
    if(unshare(CLONE_NEWNS|CLONE_NEWPID|CLONE_NEWUTS)<0)fail("unshare");
    if(mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)<0)fail("mount private");
    pid_t p=fork();if(p<0)fail("fork");
    if(p>0) {
        child_pid=p;
        signal(SIGTERM,forward);signal(SIGINT,forward);signal(SIGHUP,forward);
        fprintf(stderr,"M6_SANDBOX_CHILD=%ld\n",(long)p);
        int status;pid_t waited=0;
        if(accepted>=0) {
            /* shortcut: startup liveness only; add frame/runtime health checks for late recovery. */
            unsigned stable=0;
            while(stable<10) {
                sleep(1);waited=waitpid(p,&status,WNOHANG);
                if(waited==p)break;
                if(waited<0){if(errno==EINTR)continue;fail("waitpid");}
                stable=sandbox_ready(p,&expected)?stable+1:0;
            }
            if(waited!=p) {
                if(pwrite(accepted,"1",1,0)!=1)fail("accept boot");
                fputs("M6_BOOT_READY player=stable caps=0 no_new_privs=1\n",stderr);
            }
            if(close(accepted))fail("close boot acceptance");
        }
        if(waited!=p)while(waitpid(p,&status,0)<0)if(errno!=EINTR)fail("waitpid");
        return WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
    }
    if(accepted>=0)close(accepted);
    if(prctl(PR_SET_PDEATHSIG,SIGKILL)<0)fail("PDEATHSIG");
    char path[512];
    join(path,"dev");if(mount("tmpfs",path,"tmpfs",MS_NOSUID,"size=1m,mode=755")<0)fail("private dev");
    const char *dirs[]={"dev/graphics","dev/input","dev/snd"};
    for(unsigned i=0;i<sizeof dirs/sizeof *dirs;i++){join(path,dirs[i]);directory(path);}
    const char *nodes[]={"null","zero","random","urandom","ion","graphics/fb0","input/event0","input/event1","input/event2","snd/controlC0","snd/pcmC0D0p","snd/timer"};
    for(unsigned i=0;i<sizeof nodes/sizeof *nodes;i++) {
        char source[128];snprintf(source,sizeof source,"/dev/%s",nodes[i]);
        struct stat st;if(stat(source,&st)<0)fail(source);
        if(!S_ISCHR(st.st_mode)){errno=ENODEV;fail("non-character node");}
        char relative[160];snprintf(relative,sizeof relative,"dev/%s",nodes[i]);join(path,relative);
        if(mknod(path,S_IFCHR|0600,st.st_rdev)<0)fail(path);
    }
    join(path,"proc");if(mount("proc",path,"proc",MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL)<0)fail("private proc");
    join(path,"sys");if(mount("/sys",path,NULL,MS_BIND,NULL)<0)fail("bind sys");
    if(mount(NULL,path,NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL)<0)fail("readonly sys");
    /* Permit only the M6 backlight; the rest of sysfs stays read-only. */
    char brightness[PATH_MAX];
    if(!realpath("/sys/class/backlight/pwm_backlight/brightness",brightness) || strncmp(brightness,"/sys/",5))fail("backlight path");
    join(path,brightness+1);
    if(mount(brightness,path,NULL,MS_BIND,NULL)<0)fail("bind brightness");
    if(chroot(ROOT)<0 || chdir("/")<0)fail("chroot");
    for(int cap=0;cap<64;cap++)if(prctl(PR_CAPBSET_DROP,cap)<0 && errno!=EINVAL)fail("drop bounding capability");
    struct __user_cap_header_struct h={.version=_LINUX_CAPABILITY_VERSION_3,.pid=0};
    struct __user_cap_data_struct caps[2]={{0},{0}};
    if(syscall(SYS_capset,&h,caps)<0)fail("capset");
    if(prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)<0)fail("NO_NEW_PRIVS");
    setenv("HOME","/usr/data",1);setenv("TMPDIR","/usr/data/tmp",1);
    setenv("PATH","/bin:/sbin:/usr/bin:/usr/sbin",1);
    if(test) {
        FILE *f=fopen("/proc/self/status","r");if(!f)fail("status");
        char line[256];int checked=0;unsigned long long bits;
        while(fgets(line,sizeof line,f)) {
            if(sscanf(line,"CapEff: %llx",&bits)==1 || sscanf(line,"CapBnd: %llx",&bits)==1) {
                fputs(line,stdout);if(bits!=0)fail("capabilities retained");checked++;
            }
        }
        fclose(f);
        if(checked!=2 || getpid()!=1 || getppid()!=0 || prctl(PR_GET_NO_NEW_PRIVS,0,0,0,0)!=1)fail("namespace/capability check");
        struct stat st;struct statvfs fs;
        if(stat("/dev/mem",&st)==0 || stat("/dev/mmcblk0",&st)==0)fail("raw device exposed");
        if(statvfs("/sys",&fs)<0 || !(fs.f_flag&ST_RDONLY))fail("sys not readonly");
        if(statvfs("/proc",&fs)<0 || !(fs.f_flag&ST_RDONLY))fail("proc not readonly");
        if(statvfs(brightness,&fs)<0 || (fs.f_flag&ST_RDONLY))fail("brightness not writable");
        if(statvfs("/sys/class/graphics/fb0/blank",&fs)<0 || !(fs.f_flag&ST_RDONLY))fail("blank sysfs writable");
        puts("M6_SANDBOX_SELF_TEST_OK pid=1 ppid=0 caps=0 no_new_privs=1 sys=ro proc=ro raw_devices=absent brightness=file-rw");
        return 0;
    } else {
        execl("/opt/compas/compas_player_target_fiio_m6","compas_player_target_fiio_m6",(char *)NULL);
    }
    fail("exec");return 1;
}
