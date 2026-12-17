/* maru_tls.c — dlm 0.0458: BearSSL TLS 클라이언트 (syscall 전용, libc 없음).
 * 두 팔: mode 0 = ISRG Root X1 신뢰 앵커로 검증, mode 1 = 앵커 없음(검증 불가 -> 실패해야 함). */
#include <stdint.h>
#include <stddef.h>
#include "bearssl.h"

extern const br_x509_trust_anchor *maru_ta_list;
extern const size_t maru_ta_num;

static long sy1(long n, long a){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a):"rcx","r11","memory"); return r; }
static long sy2(long n, long a, long b){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b):"rcx","r11","memory"); return r; }
static long sy3(long n, long a, long b, long c){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c):"rcx","r11","memory"); return r; }
static long sy6(long n,long a,long b,long c,long d,long e,long f){
  long r; register long r10 __asm__("r10")=d; register long r8 __asm__("r8")=e; register long r9 __asm__("r9")=f;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8),"r"(r9):"rcx","r11","memory"); return r; }

static long sy5(long n,long a,long b,long c,long d,long e){
  long r; register long r10 __asm__("r10")=d; register long r8 __asm__("r8")=e;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8):"rcx","r11","memory"); return r; }

/* poll(fd, POLLIN, timeout_ms) — 1=읽기가능, 0=타임아웃, <0=오류 */
static long sy_poll(long fd, long events, long ms){
  struct { int fd; short ev; short rev; } pf;
  pf.fd = (int)fd; pf.ev = (short)events; pf.rev = 0;
  return sy3(7, (long)&pf, 1, ms);
}

static size_t slen(const char *s){ size_t n=0; while (s[n]) n++; return n; }

static br_ssl_client_context tcc;
static br_x509_minimal_context txc;
static unsigned char iobuf[32768];
static unsigned char resp[32768];
static size_t resp_n;
static long sent_n, recv_n, appsent, flushes, maxsendlen;
long maru_tls_stat(long which, long a){ (void)a; if (which==1) return sent_n; if (which==2) return recv_n; if (which==3) return (long)resp_n; if (which==4) return appsent; if (which==5) return flushes; if (which==6) return maxsendlen; return 0; }

long maru_tls_status(long a, long b){ (void)a;(void)b; return (long)resp_n; }
long maru_tls_byte(long i, long a){ (void)a; return (i>=0 && (size_t)i<resp_n) ? (long)resp[i] : -1; }
long maru_tls_error(long a, long b){ (void)a;(void)b; return (long)br_ssl_engine_last_error(&tcc.eng); }
/* 엔진 PRNG 시드: Maru 가 /dev/urandom 에서 읽은 바이트를 값으로 전달한다. */
static volatile long tstep;
long maru_tls_step(long a, long b){ (void)a;(void)b; return tstep; }
static long tls_time;
long maru_epoch(long a, long b){ (void)b; long ts[2] = {0,0}; sy2(228, a, (long)ts); return ts[0]; }
long maru_tls_time(long secs, long unused){ (void)unused; tls_time = secs; return secs; }
static char tls_path[192];
static size_t tls_pathlen;
long maru_tls_path(long ptr, long n){
  if (n > (long)sizeof tls_path - 1) n = (long)sizeof tls_path - 1;
  for (long i = 0; i < n; i++) tls_path[i] = ((const char *)(uintptr_t)ptr)[i];
  tls_path[n] = 0; tls_pathlen = (size_t)n; return (long)tls_pathlen;
}
static char tls_host[128];
static size_t tls_hostlen;
long maru_tls_host(long ptr, long n){
  if (n > (long)sizeof tls_host - 1) n = (long)sizeof tls_host - 1;
  for (long i = 0; i < n; i++) tls_host[i] = ((const char *)(uintptr_t)ptr)[i];
  tls_host[n] = 0; tls_hostlen = (size_t)n; return (long)tls_hostlen;
}
long maru_tls_x509(long a, long b){ (void)a;(void)b; return (long)txc.err; }
static unsigned char seedbuf[64];
static size_t seedlen;
long maru_tls_seed(long ptr, long n){
  if (n > (long)sizeof seedbuf) n = (long)sizeof seedbuf;
  for (long i = 0; i < n; i++) seedbuf[i] = ((const unsigned char *)(uintptr_t)ptr)[i];
  seedlen = (size_t)n;
  return (long)seedlen;
}
long maru_tls_state(long a, long b){ (void)a;(void)b; return (long)br_ssl_engine_current_state(&tcc.eng); }

long maru_tls_fetch(long ip, long port){
  /* mode 는 별도 캐리어로: 마지막 인자 */
  long mode = (long)((port >> 24) & 0xFF);
  long p = port & 0xFFFFFF;
  resp_n = 0; sent_n = 0; recv_n = 0; flushes = 0; maxsendlen = 0;
  tstep = 51;
  long fd = sy3(41, 2, 1, 0);            /* socket(AF_INET, SOCK_STREAM, 0) */
  if (fd < 0) return -100;
  unsigned char sa[16];
  for (int i=0;i<16;i++) sa[i]=0;
  sa[0]=2; sa[1]=0;
  sa[2]=(unsigned char)((p>>8)&0xFF); sa[3]=(unsigned char)(p&0xFF);
  sa[4]=(unsigned char)((ip>>24)&0xFF); sa[5]=(unsigned char)((ip>>16)&0xFF);
  sa[6]=(unsigned char)((ip>>8)&0xFF);  sa[7]=(unsigned char)(ip&0xFF);
  tstep = 52;
  if (sy3(42, fd, (long)sa, 16) != 0) { sy1(3, fd); return -101; }
  tstep = 53;
  { long tv[2]; tv[0] = 5; tv[1] = 0;   /* SO_RCVTIMEO 5s */
    sy5(54, fd, 1, 20, (long)tv, 16); }
  tstep = 54;
  sy3(72, fd, 4, 0x800);
  tstep = 55;               /* O_NONBLOCK (실패해도 아래 시간 상한이 보장) */
  long t0 = maru_epoch(0, 0);

  tstep = 1;
  if (mode == 0) br_ssl_client_init_full(&tcc, &txc, maru_ta_list, maru_ta_num);
  else           br_ssl_client_init_full(&tcc, &txc, (const br_x509_trust_anchor *)0, 0);
  /* BearSSL 의 days 는 서기 0년 1월 1일 기산이다(Unix epoch = 719528). */
  if (tls_time > 0) br_x509_minimal_set_time(&txc,
      (uint32_t)(tls_time / 86400) + 719528u, (uint32_t)(tls_time % 86400));
  br_ssl_engine_set_buffer(&tcc.eng, iobuf, sizeof iobuf, 1);
  tstep = 2;
  if (seedlen > 0) br_ssl_engine_inject_entropy(&tcc.eng, seedbuf, seedlen);
  tstep = 3;
  const char *sni = (tls_hostlen > 0) ? tls_host : "maru-test";
  if (!br_ssl_client_reset(&tcc, sni, 0)) { sy1(3, fd); return -102; }

  static char req[320];
  { size_t k = 0; const char *a = "GET "; const char *b = " HTTP/1.0\r\nUser-Agent: maru-dlm/0.0527\r\nHost: ";
    const char *c = "\r\n\r\n";
    while (*a) req[k++] = *a++;
    for (size_t i = 0; i < tls_pathlen && k < sizeof req - 80; i++) req[k++] = tls_path[i];
    while (*b) req[k++] = *b++;
    for (size_t i = 0; i < tls_hostlen && k < sizeof req - 8; i++) req[k++] = tls_host[i];
    while (*c) req[k++] = *c++;
    req[k] = 0; }
  size_t reqoff = 0; int sent = 0;
  int eagain = 0, eof = 0;
  for (int rounds = 0; rounds < 50000; rounds++) {
    if ((rounds & 7) == 0 && (maru_epoch(0, 0) - t0) > 8) break;   /* 총 5초 상한 */
    unsigned st = br_ssl_engine_current_state(&tcc.eng);
    tstep = 100 + (int)(st & 0xFF);
    if (st & BR_SSL_CLOSED) break;
    int progress = 0;
    if (st & BR_SSL_SENDREC) {
      size_t len; unsigned char *buf = br_ssl_engine_sendrec_buf(&tcc.eng, &len);
      if ((long)len > maxsendlen) maxsendlen = (long)len;
      long w = sy3(1, fd, (long)buf, (long)len);
      if (w <= 0) break;
      sent_n += (long)len;
      br_ssl_engine_sendrec_ack(&tcc.eng, (size_t)w);
      progress = 1;
    }
    if ((st & BR_SSL_RECVREC) && !eof) {
      long pr = sy_poll(fd, 1 /*POLLIN*/, 200);
      if (pr > 0) {
        size_t len; unsigned char *buf = br_ssl_engine_recvrec_buf(&tcc.eng, &len);
        long n = sy3(0, fd, (long)buf, (long)len);
        if (n > 0) { recv_n += n; br_ssl_engine_recvrec_ack(&tcc.eng, (size_t)n); progress = 1; }
        else if (n == 0) { eof = 1; }
      } else if (pr == 0) { eagain++; }
    }
    if ((st & BR_SSL_SENDAPP) && !eof) {
      size_t len; unsigned char *buf = br_ssl_engine_sendapp_buf(&tcc.eng, &len);
      size_t total = slen(req), rl = total - reqoff;
      if (rl > len) rl = len;
      if (rl > 0) {
        for (size_t i = 0; i < rl; i++) buf[i] = (unsigned char)req[reqoff + i];
        reqoff += rl;
        appsent += (long)rl;
        br_ssl_engine_sendapp_ack(&tcc.eng, rl);
        br_ssl_engine_flush(&tcc.eng, 0);   /* 지연 flush 방지 */
        flushes++;
        progress = 1;
      }
    }
    if (st & BR_SSL_RECVAPP) {
      size_t len; unsigned char *buf = br_ssl_engine_recvapp_buf(&tcc.eng, &len);
      for (size_t i = 0; i < len && resp_n < sizeof resp; i++) resp[resp_n++] = buf[i];
      br_ssl_engine_recvapp_ack(&tcc.eng, len);
      progress = 1;
      if (resp_n > 16000) break;
    }
    if (!progress && eof) break;
  }
  /* 마무리 배수: 루프가 상한/조건으로 끝난 뒤에도 엔진 버퍼에 남은 앱 데이터를 회수한다. */
  for (int k = 0; k < 64; k++) {
    unsigned st2 = br_ssl_engine_current_state(&tcc.eng);
    if (!(st2 & BR_SSL_RECVAPP)) break;
    size_t len; unsigned char *buf = br_ssl_engine_recvapp_buf(&tcc.eng, &len);
    if (len == 0) break;
    for (size_t i = 0; i < len && resp_n < sizeof resp; i++) resp[resp_n++] = buf[i];
    br_ssl_engine_recvapp_ack(&tcc.eng, len);
  }
  sy1(3, fd);
  (void)sent;
  tstep = 900;
  if (br_ssl_engine_last_error(&tcc.eng) != 0) return -(long)br_ssl_engine_last_error(&tcc.eng);
  return (long)resp_n;
}
