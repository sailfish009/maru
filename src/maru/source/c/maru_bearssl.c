#include <stdint.h>
#include <stddef.h>
#include "bearssl.h"
extern const unsigned char br_aes_S[256];
void br_aes_keysched(unsigned char *skey, const void *key, size_t len);

static br_hmac_key_context hk;
static br_hmac_context hc;
static unsigned char hout[32];
static br_aes_ct_ctr_keys aks;
static unsigned char ivs[16];
static uint32_t ccs;
static size_t aout_n;

long maru_hmac_init(long key, long klen){
  br_hmac_key_init(&hk, &br_sha256_vtable, (const void *)(uintptr_t)key, (size_t)klen);
  br_hmac_init(&hc, &hk, 0);
  return 0;
}
long maru_hmac_update(long p, long n){ br_hmac_update(&hc, (const void *)(uintptr_t)p, (size_t)n); return n; }
long maru_hmac_finish(long a, long b){ (void)a;(void)b; br_hmac_out(&hc, hout); return 32; }
long maru_hmac_byte(long i, long a){ (void)a; return (long)hout[i]; }

long maru_aes_init(long key, long klen){
  br_aes_ct_ctr_init(&aks, (const void *)(uintptr_t)key, (size_t)klen);
  return 0;
}
long maru_aes_setup(long iv, long cc){
  memcpy(ivs, (const void *)(uintptr_t)iv, 16); ccs = (uint32_t)cc; return 0;
}
static unsigned char abuf[256];
long maru_aes_run(long in, long n){
  if (n < 0 || n > (long)sizeof abuf) return -1;
  memcpy(abuf, (const void *)(uintptr_t)in, (size_t)n);
  br_aes_ct_ctr_run(&aks, ivs, ccs, abuf, (size_t)n);
  aout_n = (size_t)n;
  return n;
}
long maru_aes_byte(long i, long a){ (void)a; return (i >= 0 && (size_t)i < aout_n) ? (long)abuf[i] : -1; }

/* 진단: Maru 블록 전달과 BearSSL 호출을 분리한다. */
long maru_aes_probe(long mode, long x){
  static const unsigned char k16[16] = {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15};
  static const unsigned char n12[12] = {0xa0,0xa1,0xa2,0xa3,0xa4,0xa5,0xa6,0xa7,0xa8,0xa9,0xaa,0xab};
  if (mode == 0) return (long)sizeof(br_aes_ct_ctr_keys);
  if (mode == 1) { br_aes_ct_ctr_init(&aks, k16, 16); return 0; }
  if (mode == 5) { static unsigned char sk[240]; extern const unsigned char br_aes_S[]; br_aes_keysched(sk, k16, 16); return (long)sk[0]; }
  if (mode == 6) { extern const unsigned char br_aes_S[]; return (long)br_aes_S[0]; }
  if (mode == 7) { static unsigned char sk[240]; br_aes_keysched(sk, k16, 16); return (long)sk[1]; }
  if (mode == 3) { static br_aes_big_ctr_keys bk; br_aes_big_ctr_init(&bk, k16, 16);
                   unsigned char b[16]; for (int i=0;i<16;i++) b[i]=(unsigned char)i;
                   br_aes_big_ctr_run(&bk, n12, 1, b, 16); return (long)b[0]; }
  if (mode == 4) { static br_aes_ct64_ctr_keys ck; br_aes_ct64_ctr_init(&ck, k16, 16);
                   unsigned char b[16]; for (int i=0;i<16;i++) b[i]=(unsigned char)i;
                   br_aes_ct64_ctr_run(&ck, n12, 1, b, 16); return (long)b[0]; }
  if (mode == 2) { br_aes_ct_ctr_init(&aks, k16, 16);
                   unsigned char b[16]; for (int i=0;i<16;i++) b[i]=(unsigned char)i;
                   br_aes_ct_ctr_run(&aks, n12, 1, b, 16); return (long)b[0]; }
  (void)x; return -1;
}

/* BearSSL SHA-256 (0455 자체 구현과 교차 확인용). */
long maru_bsha_byte(long in, long n, long i){
  unsigned char d[32];
  br_sha256_context c;
  if (i < 0 || i >= 32) return -1;
  br_sha256_init(&c);
  br_sha256_update(&c, (const void *)(uintptr_t)in, (size_t)n);
  br_sha256_out(&c, d);
  return (long)d[i];
}

/* ---- BearSSL HMAC-DRBG (0457) ----
 * 시드는 Maru 가 /dev/urandom 에서 읽어 값으로 전달한다. 상태는 여기(정적) 유지. */
static br_hmac_drbg_context drbg;
static unsigned char rngout[64];
static size_t rngout_n;

long maru_rng_seed(long seedptr, long n){
  const unsigned char *p = (const unsigned char *)(uintptr_t)seedptr;
  br_hmac_drbg_init(&drbg, &br_sha256_vtable, p, (size_t)n);
  rngout_n = 0;
  return 0;
}
long maru_rng_generate(long n, long unused){
  (void)unused;
  if (n < 0 || n > (long)sizeof rngout) return -1;
  br_hmac_drbg_generate(&drbg, rngout, (size_t)n);
  rngout_n = (size_t)n;
  return n;
}
long maru_rng_byte(long i, long unused){
  (void)unused;
  if (i < 0 || (size_t)i >= rngout_n) return -1;
  return (long)rngout[i];
}

/* 0458: sysrng.c 제외로 사라진 시스템 시더 심볼. Maru 는 자체 시드 경로를 쓰므로 null 시더. */
br_prng_seeder br_prng_seeder_system(const char **name){
  if (name) *name = 0;
  return (br_prng_seeder)0;
}
