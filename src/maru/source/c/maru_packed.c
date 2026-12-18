/* maru_packed.c — maru v0.0002 native packed-arena primitives (freestanding, no libc).
 * Little-endian typed loads/stores (i8/i16/i32/i64, q16 as signed 32-bit raw), Q16 math,
 * open-addressing 64-bit integer hash, bitset ops, packed grid kernels, FNV-1a checksum,
 * and atomic binary checkpoint file I/O via raw Linux x86-64 syscalls. */
#include <stdint.h>
#include <stddef.h>

static long sy1(long n, long a){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a):"rcx","r11","memory"); return r; }
static long sy2(long n, long a, long b){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b):"rcx","r11","memory"); return r; }
static long sy3(long n, long a, long b, long c){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c):"rcx","r11","memory"); return r; }
static long sy4(long n,long a,long b,long c,long d){
  long r; register long r10 __asm__("r10")=d;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10):"rcx","r11","memory"); return r; }
static long sy5(long n,long a,long b,long c,long d,long e){
  long r; register long r10 __asm__("r10")=d; register long r8 __asm__("r8")=e;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8):"rcx","r11","memory"); return r; }
static long sy6(long n,long a,long b,long c,long d,long e,long f){
  long r; register long r10 __asm__("r10")=d; register long r8 __asm__("r8")=e; register long r9 __asm__("r9")=f;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8),"r"(r9):"rcx","r11","memory"); return r; }

static unsigned char *p8(long ptr){ return (unsigned char *)(uintptr_t)ptr; }

long maru_mb_load(long ptr, long off, long width){
  const unsigned char *p = p8(ptr) + off;
  uint64_t v = 0;
  if (width == 1) return (long)(int8_t)p[0];
  if (width == 2) { v = (uint64_t)p[0] | ((uint64_t)p[1] << 8); return (long)(int16_t)v; }
  if (width == 4) { v = (uint64_t)p[0] | ((uint64_t)p[1] << 8) | ((uint64_t)p[2] << 16) | ((uint64_t)p[3] << 24); return (long)(int32_t)v; }
  if (width == 8) {
    v = (uint64_t)p[0] | ((uint64_t)p[1] << 8) | ((uint64_t)p[2] << 16) | ((uint64_t)p[3] << 24) |
        ((uint64_t)p[4] << 32) | ((uint64_t)p[5] << 40) | ((uint64_t)p[6] << 48) | ((uint64_t)p[7] << 56);
    return (long)v;
  }
  return 0;
}

long maru_mb_store(long ptr, long off, long width, long val){
  unsigned char *p = p8(ptr) + off;
  uint64_t v = (uint64_t)val;
  if (width == 1) { p[0] = (unsigned char)v; }
  else if (width == 2) { p[0] = (unsigned char)v; p[1] = (unsigned char)(v >> 8); }
  else if (width == 4) { p[0]=(unsigned char)v; p[1]=(unsigned char)(v>>8); p[2]=(unsigned char)(v>>16); p[3]=(unsigned char)(v>>24); }
  else if (width == 8) {
    for (int i = 0; i < 8; i++) p[i] = (unsigned char)(v >> (8 * i));
  }
  return val;
}

long maru_mb_copy(long dst, long dst_off, long src, long src_off, long n){
  unsigned char *d = p8(dst) + dst_off;
  const unsigned char *s = p8(src) + src_off;
  for (long i = 0; i < n; i++) d[i] = s[i];
  return n;
}

long maru_mb_zero(long ptr, long off, long n){
  unsigned char *p = p8(ptr) + off;
  for (long i = 0; i < n; i++) p[i] = 0;
  return n;
}

long maru_q16_mul(long a, long b){
  return (long)(((int64_t)a * (int64_t)b) >> 16);
}
long maru_q16_div(long a, long b){
  if (b == 0) return 0;
  return (long)(((int64_t)a << 16) / (int64_t)b);
}

/* --- packed grid Q16 kernels --- */
long maru_grid_dot_q16(long ptr, long n, long stride, long off_a, long off_b, long base){
  int64_t acc = 0;
  for (long i = 0; i < n; i++) {
    long o = base + i * stride;
    int64_t a = (int32_t)maru_mb_load(ptr, o + off_a, 4);
    int64_t b = (int32_t)maru_mb_load(ptr, o + off_b, 4);
    acc += (a * b) >> 16;
  }
  return (long)acc;
}
long maru_grid_add_q16(long ptr, long n, long stride, long off, long delta, long base){
  for (long i = 0; i < n; i++) {
    long o = base + i * stride + off;
    int32_t old = (int32_t)maru_mb_load(ptr, o, 4);
    int32_t v = (int32_t)((int64_t)old + (int64_t)delta);
    maru_mb_store(ptr, o, 4, (long)v);
  }
  return n;
}
long maru_grid_fill32(long ptr, long n, long stride, long off, long val, long base){
  for (long i = 0; i < n; i++) maru_mb_store(ptr, base + i * stride + off, 4, val);
  return n;
}
long maru_grid_sum_q16(long ptr, long n, long stride, long off, long base){
  int64_t acc = 0;
  for (long i = 0; i < n; i++) acc += (int32_t)maru_mb_load(ptr, base + i * stride + off, 4);
  return (long)acc;
}

/* --- open-addressing 64-bit integer hash ---
 * Layout per entry (24 bytes): state u64 (0 empty, 1 used, 2 tomb), key i64, val i64. */
static uint64_t mix64(uint64_t x){
  x ^= x >> 33; x *= 0xff51afd7ed558ccdULL;
  x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL;
  x ^= x >> 33; return x;
}
static long h_slot(long ptr, long cap, long key){
  uint64_t mask = (uint64_t)(cap - 1);
  uint64_t h = mix64((uint64_t)key);
  for (long probe = 0; probe < cap; probe++) {
    long idx = (long)((h + (uint64_t)probe) & mask);
    long o = idx * 24;
    long st = maru_mb_load(ptr, o, 8);
    long k = maru_mb_load(ptr, o + 8, 8);
    if (st == 0) return -(idx + 1);          /* missing, empty slot encoded negative */
    if (st == 1 && k == key) return idx + 1; /* found positive */
  }
  return 0;
}
long maru_hash_init(long ptr, long cap){ return maru_mb_zero(ptr, 0, cap * 24); }
long maru_hash_find(long ptr, long cap, long key){
  long r = h_slot(ptr, cap, key);
  return r > 0 ? r : 0;
}
long maru_hash_put(long ptr, long cap, long key, long val){
  uint64_t mask = (uint64_t)(cap - 1);
  uint64_t h = mix64((uint64_t)key);
  long first_tomb = -1;
  for (long probe = 0; probe < cap; probe++) {
    long idx = (long)((h + (uint64_t)probe) & mask);
    long o = idx * 24;
    long st = maru_mb_load(ptr, o, 8);
    long k = maru_mb_load(ptr, o + 8, 8);
    if (st == 0) {
      long use = (first_tomb >= 0) ? first_tomb : idx;
      long uo = use * 24;
      maru_mb_store(ptr, uo, 8, 1);
      maru_mb_store(ptr, uo + 8, 8, key);
      maru_mb_store(ptr, uo + 16, 8, val);
      return use + 1;
    }
    if (st == 1 && k == key) {
      maru_mb_store(ptr, o + 16, 8, val);
      return idx + 1;
    }
    if (st == 2 && first_tomb < 0) first_tomb = idx;
  }
  if (first_tomb >= 0) {
    long o = first_tomb * 24;
    maru_mb_store(ptr, o, 8, 1);
    maru_mb_store(ptr, o + 8, 8, key);
    maru_mb_store(ptr, o + 16, 8, val);
    return first_tomb + 1;
  }
  return 0;
}
long maru_hash_del(long ptr, long cap, long key){
  long r = h_slot(ptr, cap, key);
  if (r <= 0) return 0;
  maru_mb_store(ptr, (r - 1) * 24, 8, 2);
  return 1;
}
long maru_hash_count(long ptr, long cap){
  long n = 0;
  for (long i = 0; i < cap; i++) if (maru_mb_load(ptr, i * 24, 8) == 1) n++;
  return n;
}

/* --- bitset --- */
static long bs_load(const unsigned char *b, long i){
  long byte = i >> 3, bit = i & 7;
  return (int)((b[byte] >> bit) & 1);
}
long maru_bitset_set(long ptr, long i){
  unsigned char *b = p8(ptr); long byte = i >> 3, bit = i & 7;
  unsigned char old = b[byte]; b[byte] |= (unsigned char)(1u << bit);
  return (old & (1u << bit)) ? 0 : 1;
}
long maru_bitset_clear(long ptr, long i){
  unsigned char *b = p8(ptr); long byte = i >> 3, bit = i & 7;
  unsigned char old = b[byte]; b[byte] &= (unsigned char)~(1u << bit);
  return (old & (1u << bit)) ? 1 : 0;
}
long maru_bitset_test(long ptr, long i){ return bs_load(p8(ptr), i); }
long maru_bitset_count(long ptr, long nbits){
  const unsigned char *b = p8(ptr); long nbytes = (nbits + 7) >> 3; long n = 0;
  for (long i = 0; i < nbytes; i++) {
    unsigned char v = b[i];
    if (i == nbytes - 1 && (nbits & 7)) v &= (unsigned char)((1u << (nbits & 7)) - 1);
    while (v) { n += (v & 1); v >>= 1; }
  }
  return n;
}
long maru_bitset_first(long ptr, long nbits){
  const unsigned char *b = p8(ptr); long nbytes = (nbits + 7) >> 3;
  for (long i = 0; i < nbytes; i++) {
    unsigned char v = b[i];
    if (i == nbytes - 1 && (nbits & 7)) v &= (unsigned char)((1u << (nbits & 7)) - 1);
    if (v) { for (int bit = 0; bit < 8; bit++) if (v & (1u << bit)) return i * 8 + bit; }
  }
  return -1;
}

long maru_bitset_next(long ptr, long nbits, long start){
  const unsigned char *b = p8(ptr);
  if (start < 0) start = 0;
  for (long i = start; i < nbits; i++) if (bs_load(b, i)) return i;
  return -1;
}
long maru_grid_collect_active(long ptr, long n, long stride, long off, long base,
                              long bitset_ptr){
  unsigned char *b = p8(bitset_ptr);
  long cnt = 0;
  for (long i = 0; i < n; i++) {
    if ((int32_t)maru_mb_load(ptr, base + i * stride + off, 4) != 0) {
      b[i >> 3] |= (unsigned char)(1u << (i & 7));
      cnt++;
    }
  }
  return cnt;
}
long maru_fnv1a(long ptr, long off, long n){
  const unsigned char *p = p8(ptr) + off;
  uint64_t h = 1469598103934665603ULL;
  for (long i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
  return (long)h;
}

/* --- atomic checkpoint file ops (syscall only) --- */
long maru_file_size(long path){
  long fd = sy4(257 /*openat*/, -100, path, 0 /*O_RDONLY*/, 0);
  if (fd < 0) return fd;
  long sz = sy3(8 /*lseek*/, fd, 0, 2 /*SEEK_END*/);
  sy1(3, fd);
  return sz;
}
long maru_file_write_all(long path, long tmp, long ptr, long off, long n){
  long fd = sy4(257, -100, tmp, 0x241 /*WRONLY|CREAT|TRUNC*/, 0644);
  if (fd < 0) return -1;
  const unsigned char *p = p8(ptr) + off;
  long done = 0;
  while (done < n) {
    long rc = sy3(1 /*write*/, fd, (long)(p + done), n - done);
    if (rc <= 0) { sy1(3, fd); sy1(87 /*unlink*/, tmp); return -2; }
    done += rc;
  }
  sy1(74 /*fsync*/, fd);
  sy1(3, fd);
  if (sy2(82 /*rename*/, tmp, path) != 0) { sy1(87, tmp); return -3; }
  return 1;
}
long maru_file_read_all(long path, long ptr, long off, long cap){
  long fd = sy4(257, -100, path, 0, 0);
  if (fd < 0) return -1;
  unsigned char *p = p8(ptr) + off;
  long done = 0;
  while (done < cap) {
    long rc = sy3(0 /*read*/, fd, (long)(p + done), cap - done);
    if (rc == 0) break;
    if (rc < 0) { sy1(3, fd); return -2; }
    done += rc;
  }
  sy1(3, fd);
  return done;
}
long maru_file_unlink(long path){ return sy1(87, path) == 0 ? 1 : 0; }

/* --- maru v0.0003: Q16 tensor kernels over opaque <memory-block> i64 elements --- */
static int64_t mbt_get64(long ptr, long elem){ return (int64_t)maru_mb_load(ptr, elem * 8, 8); }
static void mbt_put64(long ptr, long elem, int64_t v){ maru_mb_store(ptr, elem * 8, 8, (long)v); }
static int64_t q16_mul_c(int64_t a, int64_t b){ return (int64_t)(((int64_t)a * (int64_t)b) >> 16); }
static int64_t q16_div_c(int64_t a, int64_t b){ if (b == 0) return 0; return (int64_t)(((int64_t)a << 16) / (int64_t)b); }
static int64_t q16_sqrt_c(int64_t x){
  if (x <= 0) return 0;
  int64_t g = 65536;
  for (int i = 0; i < 12; i++) g = (g + q16_div_c(x, g)) / 2;
  return g;
}
static int64_t q16_exp_c(int64_t x){
  if (x < -524288) x = -524288;
  if (x > 524288) x = 524288;
  int64_t tt = x / 8;
  int64_t sum = 65536, term = 65536;
  for (int k = 1; k <= 10; k++) {
    term = q16_mul_c(term, tt);
    term = term / k;
    sum += term;
  }
  sum = q16_mul_c(sum, sum);
  sum = q16_mul_c(sum, sum);
  sum = q16_mul_c(sum, sum);
  return sum;
}

long maru_q16_matvec(long out_ptr, long ooff, long w_ptr, long woff,
                     long x_ptr, long xoff, long rows, long cols,
                     long bias_ptr, long boff){
  for (long r = 0; r < rows; r++) {
    int64_t acc = 0;
    long wbase = woff + r * cols;
    for (long c = 0; c < cols; c++)
      acc += q16_mul_c(mbt_get64(w_ptr, wbase + c), mbt_get64(x_ptr, xoff + c));
    if (boff >= 0) acc += mbt_get64(bias_ptr, boff + r);
    mbt_put64(out_ptr, ooff + r, acc);
  }
  return rows;
}

long maru_q16_linear_bwd(long w_ptr, long woff, long x_ptr, long xoff,
                         long dout_ptr, long doff, long rows, long cols,
                         long dw_ptr, long dwoff, long dx_ptr, long dxoff){
  for (long r = 0; r < rows; r++) {
    int64_t g = mbt_get64(dout_ptr, doff + r);
    long base = r * cols;
    for (long c = 0; c < cols; c++) {
      int64_t xv = mbt_get64(x_ptr, xoff + c);
      int64_t wi = mbt_get64(w_ptr, woff + base + c);
      mbt_put64(dw_ptr, dwoff + base + c, mbt_get64(dw_ptr, dwoff + base + c) + q16_mul_c(g, xv));
      mbt_put64(dx_ptr, dxoff + c, mbt_get64(dx_ptr, dxoff + c) + q16_mul_c(wi, g));
    }
  }
  return rows;
}

long maru_q16_topk(long scores_ptr, long soff, long n, long k, long out_ptr, long ooff){
  long cnt = k < n ? k : n;
  if (cnt < 0) cnt = 0;
  int64_t prev_v = 0, prev_i = -1;
  int have_prev = 0;
  for (long i = 0; i < cnt; i++) {
    int64_t bv = 0;
    long bi = -1;
    for (long j = 0; j < n; j++) {
      int64_t v = mbt_get64(scores_ptr, soff + j);
      if (have_prev && (v > prev_v || (v == prev_v && j <= prev_i))) continue;
      if (bi < 0 || v > bv || (v == bv && j < bi)) { bv = v; bi = j; }
    }
    if (bi < 0) return i;
    mbt_put64(out_ptr, ooff + 2 * i, bi);
    mbt_put64(out_ptr, ooff + 2 * i + 1, bv);
    prev_v = bv; prev_i = bi; have_prev = 1;
  }
  return cnt;
}

long maru_q16_softmax(long out_ptr, long ooff, long scores_ptr, long soff, long n){
  if (n <= 0) return 0;
  int64_t mx = mbt_get64(scores_ptr, soff);
  for (long i = 1; i < n; i++) {
    int64_t v = mbt_get64(scores_ptr, soff + i);
    if (v > mx) mx = v;
  }
  int64_t sum = 0;
  for (long i = 0; i < n; i++) {
    int64_t e = q16_exp_c(mbt_get64(scores_ptr, soff + i) - mx);
    mbt_put64(out_ptr, ooff + i, e);
    sum += e;
  }
  if (sum == 0) {
    for (long i = 0; i < n; i++) mbt_put64(out_ptr, ooff + i, 0);
  } else {
    for (long i = 0; i < n; i++)
      mbt_put64(out_ptr, ooff + i, q16_div_c(mbt_get64(out_ptr, ooff + i), sum));
  }
  return sum;
}

long maru_q16_layernorm(long out_ptr, long ooff, long x_ptr, long xoff,
                        long gamma_ptr, long goff, long beta_ptr, long boff, long n){
  if (n <= 0) return 0;
  int64_t sum = 0;
  for (long i = 0; i < n; i++) sum += mbt_get64(x_ptr, xoff + i);
  int64_t mean = sum / n;
  int64_t var = 0;
  for (long i = 0; i < n; i++) {
    int64_t d = mbt_get64(x_ptr, xoff + i) - mean;
    var += q16_mul_c(d, d);
  }
  int64_t den = q16_sqrt_c(var / n + 64);
  if (den == 0) den = 1;
  for (long i = 0; i < n; i++) {
    int64_t d = mbt_get64(x_ptr, xoff + i) - mean;
    int64_t norm = q16_div_c(d, den);
    int64_t val = q16_mul_c(norm, mbt_get64(gamma_ptr, goff + i)) + mbt_get64(beta_ptr, boff + i);
    mbt_put64(out_ptr, ooff + i, val);
  }
  return den;
}

long maru_q16_adam_step(long w_ptr, long woff, long m_ptr, long moff,
                        long v_ptr, long voff, long g_ptr, long goff,
                        long n, long lr, long bc1, long bc2){
  for (long i = 0; i < n; i++) {
    int64_t gs = mbt_get64(g_ptr, goff + i) * 256;
    int64_t mm = q16_mul_c(58982, mbt_get64(m_ptr, moff + i)) + q16_mul_c(6554, gs);
    int64_t vv = q16_mul_c(65470, mbt_get64(v_ptr, voff + i)) + q16_mul_c(66, q16_mul_c(gs, gs));
    mbt_put64(m_ptr, moff + i, mm);
    mbt_put64(v_ptr, voff + i, vv);
    int64_t mh = q16_div_c(mm, bc1);
    int64_t vh = q16_div_c(vv, bc2);
    int64_t sd = q16_sqrt_c(vh);
    if (sd > 0) {
      int64_t rt = q16_div_c(mh, sd);
      if (rt > 262144) rt = 262144;
      if (rt < -262144) rt = -262144;
      int64_t w = mbt_get64(w_ptr, woff + i) - q16_mul_c(lr, rt);
      mbt_put64(w_ptr, woff + i, w);
    }
  }
  return n;
}

long maru_q16_sign_step(long w_ptr, long woff, long g_ptr, long goff,
                        long n, long lr, long threshold){
  long changed = 0;
  for (long i = 0; i < n; i++) {
    int64_t g = mbt_get64(g_ptr, goff + i);
    int64_t w = mbt_get64(w_ptr, woff + i);
    /* loss-gradient descent convention, matching maru_q16_adam_step: w -= lr*sign(g) */
    if (g > threshold) { w -= lr; changed++; }
    else if (g < -threshold) { w += lr; changed++; }
    mbt_put64(w_ptr, woff + i, w);
  }
  return changed;
}

/* --- maru v0.0004: Q16 attention forward/backward + LayerNorm backward kernels --- */
long maru_q16_ln_bwd(long x_ptr, long xoff, long n,
                     long gamma_ptr, long goff, long dout_ptr, long doff,
                     long dgamma_ptr, long dgoff, long dbeta_ptr, long boff,
                     long dx_ptr, long dxoff){
  if (n <= 0) return 0;
  int64_t sum = 0;
  for (long i = 0; i < n; i++) sum += mbt_get64(x_ptr, xoff + i);
  int64_t mean = sum / n;
  int64_t var = 0;
  for (long i = 0; i < n; i++) {
    int64_t d = mbt_get64(x_ptr, xoff + i) - mean;
    var += q16_mul_c(d, d);
  }
  int64_t den = q16_sqrt_c(var / n + 64);
  int64_t inv = (den == 0) ? 65536 : q16_div_c(65536, den);
  int64_t invn = 65536 / n;
  int64_t sum_dxh = 0, sum_dxh_xh = 0;
  for (long i = 0; i < n; i++) {
    int64_t xhat = q16_mul_c(mbt_get64(x_ptr, xoff + i) - mean, inv);
    int64_t g = mbt_get64(dout_ptr, doff + i);
    mbt_put64(dgamma_ptr, dgoff + i,
              mbt_get64(dgamma_ptr, dgoff + i) + q16_mul_c(g, xhat));
    mbt_put64(dbeta_ptr, boff + i, mbt_get64(dbeta_ptr, boff + i) + g);
    int64_t dxh = q16_mul_c(g, mbt_get64(gamma_ptr, goff + i));
    sum_dxh += dxh;
    sum_dxh_xh += q16_mul_c(dxh, xhat);
  }
  int64_t fac = q16_mul_c(inv, invn);
  for (long i = 0; i < n; i++) {
    int64_t xhat = q16_mul_c(mbt_get64(x_ptr, xoff + i) - mean, inv);
    int64_t dxh = q16_mul_c(mbt_get64(dout_ptr, doff + i),
                            mbt_get64(gamma_ptr, goff + i));
    int64_t term = (int64_t)n * dxh - sum_dxh - q16_mul_c(xhat, sum_dxh_xh);
    mbt_put64(dx_ptr, dxoff + i,
              mbt_get64(dx_ptr, dxoff + i) + q16_mul_c(fac, term));
  }
  return n;
}

long maru_q16_attn_fwd(long q_ptr, long qoff, long k_ptr, long koff,
                       long v_ptr, long voff, long seq, long D, long DH,
                       long head_off, long causal, long inv,
                       long probs_ptr, long poff, long out_ptr, long ooff){
  if (seq <= 0 || DH <= 0) return 0;
  for (long tq = 0; tq < seq; tq++) {
    long lim = causal ? tq : (seq - 1);
    if (lim >= seq) lim = seq - 1;
    if (lim < 0) lim = 0;
    int64_t mx = 0;
    for (long s = 0; s <= lim; s++) {
      int64_t dot = 0;
      for (long i = 0; i < DH; i++) {
        dot += q16_mul_c(mbt_get64(q_ptr, qoff + tq * D + head_off + i),
                         mbt_get64(k_ptr, koff + s * D + head_off + i));
      }
      int64_t sc = q16_mul_c(dot, inv);
      mbt_put64(probs_ptr, poff + tq * seq + s, sc);
      if (s == 0 || sc > mx) mx = sc;
    }
    int64_t sum = 0;
    for (long s = 0; s <= lim; s++) {
      int64_t e = q16_exp_c(mbt_get64(probs_ptr, poff + tq * seq + s) - mx);
      mbt_put64(probs_ptr, poff + tq * seq + s, e);
      sum += e;
    }
    if (sum == 0) {
      for (long s = 0; s <= lim; s++) mbt_put64(probs_ptr, poff + tq * seq + s, 0);
    } else {
      for (long s = 0; s <= lim; s++) {
        int64_t e = mbt_get64(probs_ptr, poff + tq * seq + s);
        mbt_put64(probs_ptr, poff + tq * seq + s, q16_div_c(e, sum));
      }
    }
    for (long s = lim + 1; s < seq; s++) mbt_put64(probs_ptr, poff + tq * seq + s, 0);
    for (long i = 0; i < DH; i++) {
      int64_t acc = 0;
      for (long s = 0; s <= lim; s++) {
        acc += q16_mul_c(mbt_get64(probs_ptr, poff + tq * seq + s),
                         mbt_get64(v_ptr, voff + s * D + head_off + i));
      }
      mbt_put64(out_ptr, ooff + tq * D + head_off + i, acc);
    }
  }
  return seq;
}

long maru_q16_attn_bwd(long q_ptr, long qoff, long k_ptr, long koff,
                       long v_ptr, long voff, long probs_ptr, long poff,
                       long do_ptr, long doff, long dq_ptr, long dqoff,
                       long dk_ptr, long dkoff, long dv_ptr, long dvoff,
                       long seq, long D, long DH, long head_off, long causal, long inv){
  if (seq <= 0 || DH <= 0) return 0;
  if (seq > 512) return -1;
  int64_t dp[512];
  for (long tq = 0; tq < seq; tq++) {
    long lim = causal ? tq : (seq - 1);
    if (lim >= seq) lim = seq - 1;
    if (lim < 0) lim = 0;
    int64_t dot = 0;
    for (long s = 0; s <= lim; s++) {
      int64_t dps = 0;
      int64_t hard = mbt_get64(probs_ptr, poff + tq * seq + s);
      for (long i = 0; i < DH; i++) {
        int64_t da = mbt_get64(do_ptr, doff + tq * D + head_off + i);
        int64_t vs = mbt_get64(v_ptr, voff + s * D + head_off + i);
        dps += q16_mul_c(da, vs);
        long dvo = dvoff + s * D + head_off + i;
        mbt_put64(dv_ptr, dvo, mbt_get64(dv_ptr, dvo) + q16_mul_c(hard, da));
      }
      dp[s] = dps;
      int64_t prob = mbt_get64(probs_ptr, poff + tq * seq + s);
      dot += q16_mul_c(prob, dps);
    }
    for (long s = 0; s <= lim; s++) {
      int64_t prob = mbt_get64(probs_ptr, poff + tq * seq + s);
      int64_t ds = q16_mul_c(prob, dp[s] - dot);
      int64_t ddot = q16_mul_c(ds, inv);
      for (long i = 0; i < DH; i++) {
        int64_t qv = mbt_get64(q_ptr, qoff + tq * D + head_off + i);
        int64_t kv = mbt_get64(k_ptr, koff + s * D + head_off + i);
        long dqo = dqoff + tq * D + head_off + i;
        long dko = dkoff + s * D + head_off + i;
        mbt_put64(dq_ptr, dqo, mbt_get64(dq_ptr, dqo) + q16_mul_c(ddot, kv));
        mbt_put64(dk_ptr, dko, mbt_get64(dk_ptr, dko) + q16_mul_c(ddot, qv));
      }
    }
  }
  return seq;
}

/* --- maru v0.0004: batch row primitives (seq rows) to cut FFI/Lisp loop overhead --- */
long maru_q16_matvec_rows(long out_ptr, long ooff, long w_ptr, long woff,
                          long x_ptr, long xoff, long rows, long cols,
                          long seq, long bias_ptr, long boff){
  for (long t = 0; t < seq; t++) {
    for (long r = 0; r < rows; r++) {
      int64_t acc = 0;
      long wbase = woff + r * cols;
      long xbase = xoff + t * cols;
      for (long c = 0; c < cols; c++)
        acc += q16_mul_c(mbt_get64(w_ptr, wbase + c), mbt_get64(x_ptr, xbase + c));
      if (boff >= 0) acc += mbt_get64(bias_ptr, boff + r);
      mbt_put64(out_ptr, ooff + t * rows + r, acc);
    }
  }
  return rows;
}

long maru_q16_linear_bwd_rows(long w_ptr, long woff, long x_ptr, long xoff,
                              long dout_ptr, long doff, long rows, long cols,
                              long seq, long dw_ptr, long dwoff,
                              long dx_ptr, long dxoff){
  for (long t = 0; t < seq; t++) {
    long xbase = xoff + t * cols;
    long dbase = doff + t * rows;
    long dxbase = dxoff + t * cols;
    for (long r = 0; r < rows; r++) {
      int64_t g = mbt_get64(dout_ptr, dbase + r);
      long base = r * cols;
      for (long c = 0; c < cols; c++) {
        int64_t xv = mbt_get64(x_ptr, xbase + c);
        int64_t wi = mbt_get64(w_ptr, woff + base + c);
        long dwo = dwoff + base + c;
        mbt_put64(dw_ptr, dwo, mbt_get64(dw_ptr, dwo) + q16_mul_c(g, xv));
        long dxo = dxbase + c;
        mbt_put64(dx_ptr, dxo, mbt_get64(dx_ptr, dxo) + q16_mul_c(wi, g));
      }
    }
  }
  return rows;
}

long maru_q16_layernorm_rows(long out_ptr, long ooff, long x_ptr, long xoff,
                             long gamma_ptr, long goff, long beta_ptr, long boff,
                             long seq, long n){
  if (n <= 0) return 0;
  for (long t = 0; t < seq; t++) {
    long xo = xoff + t * n;
    long oo = ooff + t * n;
    int64_t sum = 0;
    for (long i = 0; i < n; i++) sum += mbt_get64(x_ptr, xo + i);
    int64_t mean = sum / n;
    int64_t var = 0;
    for (long i = 0; i < n; i++) {
      int64_t d = mbt_get64(x_ptr, xo + i) - mean;
      var += q16_mul_c(d, d);
    }
    int64_t den = q16_sqrt_c(var / n + 64);
    if (den == 0) den = 1;
    for (long i = 0; i < n; i++) {
      int64_t d = mbt_get64(x_ptr, xo + i) - mean;
      int64_t norm = q16_div_c(d, den);
      int64_t val = q16_mul_c(norm, mbt_get64(gamma_ptr, goff + i)) + mbt_get64(beta_ptr, boff + i);
      mbt_put64(out_ptr, oo + i, val);
    }
  }
  return seq;
}

long maru_q16_ln_bwd_rows(long x_ptr, long xoff, long n,
                          long gamma_ptr, long goff, long dout_ptr, long doff,
                          long dgamma_ptr, long dgoff, long dbeta_ptr, long boff,
                          long dx_ptr, long dxoff, long seq){
  if (n <= 0) return 0;
  for (long t = 0; t < seq; t++) {
    long xo = xoff + t * n;
    long do_ = doff + t * n;
    long dxo = dxoff + t * n;
    int64_t sum = 0;
    for (long i = 0; i < n; i++) sum += mbt_get64(x_ptr, xo + i);
    int64_t mean = sum / n;
    int64_t var = 0;
    for (long i = 0; i < n; i++) {
      int64_t d = mbt_get64(x_ptr, xo + i) - mean;
      var += q16_mul_c(d, d);
    }
    int64_t den = q16_sqrt_c(var / n + 64);
    int64_t inv = (den == 0) ? 65536 : q16_div_c(65536, den);
    int64_t invn = 65536 / n;
    int64_t sum_dxh = 0, sum_dxh_xh = 0;
    for (long i = 0; i < n; i++) {
      int64_t xhat = q16_mul_c(mbt_get64(x_ptr, xo + i) - mean, inv);
      int64_t g = mbt_get64(dout_ptr, do_ + i);
      mbt_put64(dgamma_ptr, dgoff + i,
                mbt_get64(dgamma_ptr, dgoff + i) + q16_mul_c(g, xhat));
      mbt_put64(dbeta_ptr, boff + i, mbt_get64(dbeta_ptr, boff + i) + g);
      int64_t dxh = q16_mul_c(g, mbt_get64(gamma_ptr, goff + i));
      sum_dxh += dxh;
      sum_dxh_xh += q16_mul_c(dxh, xhat);
    }
    int64_t fac = q16_mul_c(inv, invn);
    for (long i = 0; i < n; i++) {
      int64_t xhat = q16_mul_c(mbt_get64(x_ptr, xo + i) - mean, inv);
      int64_t dxh = q16_mul_c(mbt_get64(dout_ptr, do_ + i),
                              mbt_get64(gamma_ptr, goff + i));
      int64_t term = (int64_t)n * dxh - sum_dxh - q16_mul_c(xhat, sum_dxh_xh);
      mbt_put64(dx_ptr, dxo + i,
                mbt_get64(dx_ptr, dxo + i) + q16_mul_c(fac, term));
    }
  }
  return seq;
}

long maru_q16_relu_rows(long out_ptr, long ooff, long in_ptr, long ioff, long n){
  for (long i = 0; i < n; i++) {
    int64_t v = mbt_get64(in_ptr, ioff + i);
    mbt_put64(out_ptr, ooff + i, v < 0 ? 0 : v);
  }
  return n;
}

long maru_q16_relu_bwd_rows(long out_ptr, long ooff, long pre_ptr, long poff,
                            long din_ptr, long dioff, long n){
  for (long i = 0; i < n; i++) {
    int64_t pv = mbt_get64(pre_ptr, poff + i);
    mbt_put64(out_ptr, ooff + i, pv > 0 ? mbt_get64(din_ptr, dioff + i) : 0);
  }
  return n;
}

long maru_q16_add_rows(long out_ptr, long ooff, long a_ptr, long aoff,
                       long b_ptr, long boff, long n){
  for (long i = 0; i < n; i++)
    mbt_put64(out_ptr, ooff + i,
              mbt_get64(a_ptr, aoff + i) + mbt_get64(b_ptr, boff + i));
  return n;
}

long maru_q16_sum_rows(long out_ptr, long ooff, long in_ptr, long ioff,
                       long seq, long n){
  for (long i = 0; i < n; i++) {
    int64_t acc = 0;
    for (long t = 0; t < seq; t++) acc += mbt_get64(in_ptr, ioff + t * n + i);
    mbt_put64(out_ptr, ooff + i, acc);
  }
  return seq;
}

/* --- maru v0.0005: scale-invariant adaptive Q16 Adam kernel ---
 * Per-array power-of-two gradient normalization (target max ~2^24) with
 * rescaled moments (m/v) and exponent stored in a 1-word scale block.
 * Uses int64/128-free products only (target gs <= 2^24 keeps squares safe). */
static int64_t q16_sqrt_scaled2(int64_t x){
  if (x <= 0) return 0;
  int sh = 0;
  while (x > 100000000000000LL) { x >>= 2; sh++; }
  int msb = 0;
  int64_t t = x;
  while (t > 1) { t >>= 1; msb++; }
  int64_t g = 1LL << ((msb + 17) / 2);
  if (g < 65536) g = 65536;
  for (int i = 0; i < 11; i++) g = (g + q16_div_c(x, g)) / 2;
  return g << sh;
}
long maru_q16_adam_step_hi(long w_ptr, long woff, long m_ptr, long moff,
                           long v_ptr, long voff, long g_ptr, long goff,
                           long sc_ptr, long scoff, long n, long lr,
                           long bc1, long bc2, long gmax, long wd){
  if (n <= 0) return 0;
  if (bc1 == 0) bc1 = 1;
  if (bc2 == 0) bc2 = 1;
  long gcap = gmax > 0 ? gmax : 2500000;
  int64_t mg = 0;
  for (long i = 0; i < n; i++) {
    int64_t a = mbt_get64(g_ptr, goff + i);
    if (a < 0) a = -a;
    if (a > mg) mg = a;
  }
  if (mg > gcap) mg = gcap;
  int e = 0;
  if (mg > 0) {
    int64_t tt = mg;
    while (tt < (1LL << 23)) { tt <<= 1; e++; }
    while (tt >= (1LL << 24)) { tt >>= 1; e--; }
  }
  if (e > 30) e = 30;
  if (e < -20) e = -20;
  int64_t stored = mbt_get64(sc_ptr, scoff);
  int eold = stored == 0 ? 0 : (int)(stored - 1000);
  long d = (long)(e - eold);
  if (d != 0) {
    for (long i = 0; i < n; i++) {
      int64_t mm = mbt_get64(m_ptr, moff + i);
      int64_t vv = mbt_get64(v_ptr, voff + i);
      if (d > 0) {
        long d1 = d > 16 ? 16 : d;
        long d2 = 2 * d1;
        if (d2 > 36) d2 = 36;
        mm = (mm > (4000000000000000000LL >> d1)) ? 4000000000000000000LL :
             (mm < -(4000000000000000000LL >> d1) ? -(4000000000000000000LL >> d1) : (mm << d1));
        vv = (vv > (4000000000000000000LL >> d2)) ? 4000000000000000000LL : (vv << d2);
      } else {
        long d1 = -d > 60 ? 60 : -d;
        long d2 = 2 * d1;
        if (d2 > 60) d2 = 60;
        mm = mm >> d1;
        vv = vv >> d2;
      }
      mbt_put64(m_ptr, moff + i, mm);
      mbt_put64(v_ptr, voff + i, vv);
    }
    mbt_put64(sc_ptr, scoff, (int64_t)e + 1000);
  } else if (stored == 0) {
    mbt_put64(sc_ptr, scoff, (int64_t)e + 1000);
  }
  for (long i = 0; i < n; i++) {
    int64_t gv = mbt_get64(g_ptr, goff + i);
    if (gv > gcap) gv = gcap;
    if (gv < -gcap) gv = -gcap;
    int64_t gs = (e >= 0) ? (gv << e) : (gv >> (-e));
    if (gs > (1LL << 24)) gs = (1LL << 24);
    if (gs < -(1LL << 24)) gs = -(1LL << 24);
    int64_t m = mbt_get64(m_ptr, moff + i);
    int64_t v = mbt_get64(v_ptr, voff + i);
    int64_t mm = q16_mul_c(58982, m) + q16_mul_c(6554, gs);
    int64_t sq = q16_mul_c(gs, gs);
    int64_t vv = q16_mul_c(65470, v) + q16_mul_c(66, sq);
    mbt_put64(m_ptr, moff + i, mm);
    mbt_put64(v_ptr, voff + i, vv);
    int64_t mh = (mm << 16) / bc1;
    int64_t vh = (vv << 16) / bc2;
    int64_t sd = q16_sqrt_scaled2(vh);
    int64_t wv = mbt_get64(w_ptr, woff + i);
    if (wd > 0 && lr > 0) {
      int64_t dec = q16_mul_c(lr, wd);
      wv -= q16_mul_c(wv, dec);
    }
    if (sd > 0) {
      int64_t rt = (mh << 16) / sd;
      if (rt > 262144) rt = 262144;
      if (rt < -262144) rt = -262144;
      wv -= q16_mul_c(lr, rt);
    }
    mbt_put64(w_ptr, woff + i, wv);
  }
  return n;
}
