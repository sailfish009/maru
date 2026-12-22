#include <linux/time.h>
#include <asm/unistd_64.h>
#define SA_SIGINFO 4
#define REG_RIP 16
typedef struct {
  unsigned long uc_flags;
  void *uc_link;
  void *ss_sp;
  int ss_flags;
  unsigned long ss_size;
  unsigned long gregs[23];
} my_ucontext_t;
#define SA_RESTORER 0x04000000
#define SIGPROF 27
#define ITIMER_PROF 2
#define KERNEL_SIGSET_SIZE 8
#define MAXS (4*1024*1024)
static unsigned long long samples[MAXS];
static volatile int nsamples = 0;
static inline long sc1(long n,long a1){long r;__asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a1):"rcx","r11","memory");return r;}
static inline long sc3(long n,long a1,long a2,long a3){long r;__asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a1),"S"(a2),"d"(a3):"rcx","r11","memory");return r;}
static inline long sc4(long n,long a1,long a2,long a3,long a4){long r;__asm__ volatile("movq %5, %%r10\n\t""syscall":"=a"(r):"a"(n),"D"(a1),"S"(a2),"d"(a3),"r"(a4):"rcx","r11","r10","memory");return r;}
struct k_sigaction {
    void (*k_sa_handler)(int);
    unsigned long sa_flags;
    void (*sa_restorer)(void);
    unsigned long sa_mask;
};
__asm__(
 ".text\n"
 ".globl __restore_rt\n"
 ".type __restore_rt, @function\n"
 "__restore_rt:\n"
 "    mov $15, %rax\n"
 "    syscall\n"
);
extern void __restore_rt(void);
static void handler(int sig, void *info, void *uc){
    (void)sig;(void)info;
    my_ucontext_t *u=(my_ucontext_t*)uc;
    unsigned long long rip=(unsigned long long)u->gregs[REG_RIP];
    int n=nsamples;
    if(n<MAXS){ samples[n]=rip; nsamples=n+1; }
}
extern void install_profiler_handler(void (*xh)(int)){
    (void)xh;
    struct k_sigaction kact;
    kact.k_sa_handler=(void(*)(int))handler;
    kact.sa_flags=SA_RESTORER|SA_SIGINFO;
    kact.sa_restorer=__restore_rt;
    kact.sa_mask=0UL;
    sc4(__NR_rt_sigaction, SIGPROF, (long)&kact, 0, (long)KERNEL_SIGSET_SIZE);
}
static int g_fd=-1;
extern void set_profiler_interval(int usec){
    struct itimerval kv;
    if(usec==0){
        kv.it_interval.tv_sec=0; kv.it_interval.tv_usec=0;
        kv.it_value.tv_sec=0; kv.it_value.tv_usec=0;
        if(g_fd<0) g_fd=sc4(__NR_openat, -100, (long)"/tmp/native_samples.bin", 577|64|512, 0644);
        if(g_fd>=0){
            long writesz=(long)nsamples*8; long off=0;
            while(off<writesz){
                long w=sc3(__NR_write, g_fd, (long)((char*)samples+off), writesz-off);
                if(w<=0) break;
                off+=w;
            }
            sc1(__NR_close, g_fd); g_fd=-2;
        }
    } else {
        kv.it_interval.tv_sec=usec/1000000; kv.it_interval.tv_usec=usec%1000000;
        kv.it_value=kv.it_interval;
    }
    sc3(__NR_setitimer, ITIMER_PROF, (long)&kv, 0);
}
