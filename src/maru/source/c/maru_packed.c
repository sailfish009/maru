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
