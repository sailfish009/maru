/* maru_crypto_shim.c — freestanding Maru 이미지에 C 암호 라이브러리를 붙이기 위한 최소 libc 셔틀.
 * 암호 로직은 포함하지 않는다(실제 해시는 mbedtls 의 mbedtls_sha256).
 * 제공: memcpy/memset, bump 할당자(malloc/free/calloc/realloc), 시간 스텁, stack-chk 스텁. */
#include <stddef.h>
#include <stdint.h>


#ifndef MARU_LIBC_HOSTED
void *memcpy(void *d, const void *s, size_t n){
  unsigned char *dd = (unsigned char *)d; const unsigned char *ss = (const unsigned char *)s;
  for (size_t i = 0; i < n; i++) dd[i] = ss[i];
  return d;
}
void *memset(void *d, int c, size_t n){
  unsigned char *dd = (unsigned char *)d;
  for (size_t i = 0; i < n; i++) dd[i] = (unsigned char)c;
  return d;
}
void *memmove(void *d, const void *s, size_t n){
  unsigned char *dd = (unsigned char *)d; const unsigned char *ss = (const unsigned char *)s;
  if (dd <= ss) { for (size_t i = 0; i < n; i++) dd[i] = ss[i]; }
  else { for (size_t i = n; i > 0; i--) dd[i-1] = ss[i-1]; }
  return d;
}
int memcmp(const void *a, const void *b, size_t n){
  const unsigned char *x = a, *y = b;
  for (size_t i = 0; i < n; i++) if (x[i] != y[i]) return x[i] < y[i] ? -1 : 1;
  return 0;
}

/* bump 할당자: 1 MiB 정적 아레나. free 는 no-op (해시 경로는 할당하지 않는다). */
static unsigned char maru_arena[1u << 20];
static size_t maru_arena_off = 0;
void *malloc(size_t n){
  size_t aligned = (n + 15u) & ~(size_t)15u;
  if (maru_arena_off + aligned > sizeof maru_arena) return NULL;
  void *p = maru_arena + maru_arena_off;
  maru_arena_off += aligned;
  return p;
}
void free(void *p){ (void)p; }
void *calloc(size_t n, size_t m){ size_t t = n * m; void *p = malloc(t); if (p) memset(p, 0, t); return p; }
void *realloc(void *p, size_t n){ (void)p; return malloc(n); }

/* 시간 스텁: mbedtls 가 참조하지만이 경로(SHA-256)에서는 호출되지 않는다. */
typedef long time_t;
struct timespec_stub { long tv_sec; long tv_nsec; };
struct tm { int tm_sec, tm_min, tm_hour, tm_mday, tm_mon, tm_year, tm_wday, tm_yday, tm_isdst; };
time_t time(time_t *t){ if (t) *t = 0; return 0; }
struct tm *gmtime_r(const time_t *t, struct tm *out){ (void)t; if (out) memset(out, 0, sizeof *out); return out; }
int clock_gettime(int clk, struct timespec_stub *ts){ (void)clk; if (ts) memset(ts, 0, sizeof *ts); return 0; }
void __stack_chk_fail(void){ for (;;) { } }
/* mbedtls 자체 진단 경로가 참조하는 출력 함수: 출력 없이 0 을 돌려준다. */
int printf(const char *f, ...){ (void)f; return 0; }
int __printf_chk(int flag, const char *f, ...){ (void)flag; (void)f; return 0; }
int puts(const char *s){ (void)s; return 0; }
int snprintf(char *b, size_t n, const char *f, ...){ (void)b; (void)n; (void)f; return 0; }
int __snprintf_chk(char *b, size_t n, int flag, size_t sl, const char *f, ...){
  (void)b; (void)n; (void)flag; (void)sl; (void)f; return 0;
}
void __explicit_bzero_chk(void *d, size_t n, size_t len){
  volatile unsigned char *p = (volatile unsigned char *)d;
  for (size_t i = 0; i < n; i++) p[i] = 0;
  (void)len;
}
void explicit_bzero(void *d, size_t n){ __explicit_bzero_chk(d, n, n); }
void abort(void){ for (;;) { } }

#endif

/* ABI 진단용 프로브 (게이트에서 사용 후 유지: 링크/호출 규약 회귀 감지). */
long maru_probe(void){ return 42; }

/* ---- SHA-256 (자체 구현, 발판 전용) ----
 * distro libmbedcrypto.a 의 오브젝트가 스택 보호(%fs:0x28 = TLS) 를 참조하는데
 * Maru freestanding 이미지에는 TCB 가 없어 호출 즉시 fault 한다. 따라서 TLS·libc 에
 * 의존하지 않는 최소 구현을 쓴다. **TLS/서명 검증용으로 쓰지 말 것**: 상수시간 보장 없음. */
static const unsigned int K256[64] = {
  0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
  0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
  0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
  0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
  0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
  0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
  0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
  0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u };
#define ROR(x,n) (((x) >> (n)) | ((x) << (32 - (n))))
static void sha256_core(const unsigned char *msg, unsigned long len, unsigned char out[32]){
  unsigned int h[8] = {0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,
                       0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u};
  unsigned long total = len;
  unsigned char block[64]; unsigned long off = 0;
  while (len >= 64) {
    unsigned int w[64];
    for (int i = 0; i < 16; i++)
      w[i] = ((unsigned int)msg[off+i*4] << 24) | ((unsigned int)msg[off+i*4+1] << 16) |
             ((unsigned int)msg[off+i*4+2] << 8) | (unsigned int)msg[off+i*4+3];
    for (int i = 16; i < 64; i++) {
      unsigned int s0 = ROR(w[i-15],7) ^ ROR(w[i-15],18) ^ (w[i-15] >> 3);
      unsigned int s1 = ROR(w[i-2],17) ^ ROR(w[i-2],19) ^ (w[i-2] >> 10);
      w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    unsigned int a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
    for (int i = 0; i < 64; i++) {
      unsigned int S1 = ROR(e,6) ^ ROR(e,11) ^ ROR(e,25);
      unsigned int ch = (e & f) ^ ((~e) & g);
      unsigned int t1 = hh + S1 + ch + K256[i] + w[i];
      unsigned int S0 = ROR(a,2) ^ ROR(a,13) ^ ROR(a,22);
      unsigned int mj = (a & b) ^ (a & c) ^ (b & c);
      unsigned int t2 = S0 + mj;
      hh=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2;
    }
    h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;
    len -= 64; off += 64;
  }
  unsigned long rem = total % 64, n = 0;
  for (unsigned long i = 0; i < rem; i++) block[n++] = msg[off+i];
  block[n++] = 0x80;
  if (n > 56) { while (n < 64) block[n++] = 0; sha256_block_only: (void)0;
    { unsigned int w[64];
      for (int i = 0; i < 16; i++)
        w[i] = ((unsigned int)block[i*4] << 24) | ((unsigned int)block[i*4+1] << 16) |
               ((unsigned int)block[i*4+2] << 8) | (unsigned int)block[i*4+3];
      for (int i = 16; i < 64; i++) {
        unsigned int s0 = ROR(w[i-15],7) ^ ROR(w[i-15],18) ^ (w[i-15] >> 3);
        unsigned int s1 = ROR(w[i-2],17) ^ ROR(w[i-2],19) ^ (w[i-2] >> 10);
        w[i] = w[i-16] + s0 + w[i-7] + s1;
      }
      unsigned int a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
      for (int i = 0; i < 64; i++) {
        unsigned int S1 = ROR(e,6) ^ ROR(e,11) ^ ROR(e,25);
        unsigned int ch = (e & f) ^ ((~e) & g);
        unsigned int t1 = hh + S1 + ch + K256[i] + w[i];
        unsigned int S0 = ROR(a,2) ^ ROR(a,13) ^ ROR(a,22);
        unsigned int mj = (a & b) ^ (a & c) ^ (b & c);
        unsigned int t2 = S0 + mj;
        hh=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2;
      }
      h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh; }
    n = 0; }
  while (n < 56) block[n++] = 0;
  unsigned long bits = total * 8u;
  for (int i = 7; i >= 0; i--) block[56 + (7 - i)] = (unsigned char)((bits >> (i * 8)) & 0xFF);
  { unsigned int w[64];
    for (int i = 0; i < 16; i++)
      w[i] = ((unsigned int)block[i*4] << 24) | ((unsigned int)block[i*4+1] << 16) |
             ((unsigned int)block[i*4+2] << 8) | (unsigned int)block[i*4+3];
    for (int i = 16; i < 64; i++) {
      unsigned int s0 = ROR(w[i-15],7) ^ ROR(w[i-15],18) ^ (w[i-15] >> 3);
      unsigned int s1 = ROR(w[i-2],17) ^ ROR(w[i-2],19) ^ (w[i-2] >> 10);
      w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    unsigned int a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
    for (int i = 0; i < 64; i++) {
      unsigned int S1 = ROR(e,6) ^ ROR(e,11) ^ ROR(e,25);
      unsigned int ch = (e & f) ^ ((~e) & g);
      unsigned int t1 = hh + S1 + ch + K256[i] + w[i];
      unsigned int S0 = ROR(a,2) ^ ROR(a,13) ^ ROR(a,22);
      unsigned int mj = (a & b) ^ (a & c) ^ (b & c);
      unsigned int t2 = S0 + mj;
      hh=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2;
    }
    h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh; }
  for (int i = 0; i < 8; i++) {
    out[i*4]   = (unsigned char)(h[i] >> 24);
    out[i*4+1] = (unsigned char)(h[i] >> 16);
    out[i*4+2] = (unsigned char)(h[i] >> 8);
    out[i*4+3] = (unsigned char)h[i];
  }
}

long maru_probe3(long a, long b){ return a + b + 100; }
long maru_probe4(long a, long b, long c){ return a + b + c + 200; }
long maru_peek(long p, long i){ return (long)((const unsigned char *)(uintptr_t)p)[i]; }

/* Maru 가 호출하는 래퍼. 반환 0 = 성공. */
/* Maru 의 <data> 는 vm-function 인자로 **복사** 전달되므로 C 가 출력 버퍼에 써도
 * Maru 쪽에 반영되지 않는다. 따라서 해시 결과는 바이트 단위 반환값으로 꺼낸다.
 * 입력은 복사본이지만 내용이 동일하므로 해시 입력으로는 유효하다(게이트로 확인). */
long maru_sha256_byte(long in, long n, long i){
  unsigned char d[32];
  if (i < 0 || i >= 32) return -1;
  sha256_core((const unsigned char *)(uintptr_t)in, (unsigned long)n, d);
  return (long)d[i];
}
