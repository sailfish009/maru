/* maru_dns.c — dlm 0.0526: syscall 전용 DNS A-레코드 리졸버 (libc 없음).
 * /etc/resolv.conf 의 nameserver 를 읽어 UDP 53 으로 A 질의를 보내고
 * 응답의 A 레코드(압축 포인터·CNAME 체인 처리)를 IPv4(long, 상위 바이트가 첫 옥텟)로 반환.
 * 반환 <0 은 오류 코드: -2 socket, -3 send, -4 timeout/recv, -5 parse/A 없음, -6 host 길이,
 * -9 NXDOMAIN, -7 라벨 오류, -1 resolv.conf nameserver 없음.
 * 테스트용으로 서버/포트를 덮어쓸 수 있다(maru_dns_server). */
#include <stdint.h>
#include <stddef.h>

static long sy1(long n, long a){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a):"rcx","r11","memory"); return r; }
static long sy3(long n, long a, long b, long c){ long r; __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c):"rcx","r11","memory"); return r; }
static long sy5(long n,long a,long b,long c,long d,long e){
  long r; register long r10 __asm__("r10")=d; register long r8 __asm__("r8")=e;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8):"rcx","r11","memory"); return r; }
static long sy6(long n,long a,long b,long c,long d,long e,long f){
  long r; register long r10 __asm__("r10")=d; register long r8 __asm__("r8")=e; register long r9 __asm__("r9")=f;
  __asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8),"r"(r9):"rcx","r11","memory"); return r; }

static long dns_srv = 0;       /* host-order IPv4, 0 이면 resolv.conf 사용 */
static long dns_port = 53;
long maru_dns_server(long ip, long port){
  dns_srv = ip;
  if (port) dns_port = port;
  return dns_srv;
}
long maru_dns_port(long a, long b){ (void)a;(void)b; return dns_port; }

static long read_file(const char *path, char *buf, long cap){
  long fd = sy6(257 /*openat*/, -100 /*AT_FDCWD*/, (long)path, 0 /*O_RDONLY*/, 0, 0, 0);
  if (fd < 0) return -1;
  long n = 0;
  long r = sy3(0 /*read*/, fd, (long)buf, cap - 1);
  if (r > 0) n = r;
  sy1(3 /*close*/, fd);
  buf[n] = 0;
  return n;
}

static int parse_nameserver(const char *buf, long n, long *out){
  long i = 0;
  while (i < n) {
    long j = i;
    while (j < n && (buf[j] == ' ' || buf[j] == '\t')) j++;
    const char *kw = "nameserver";
    int k = 0;
    while (kw[k] && j < n && buf[j] == kw[k]) { j++; k++; }
    if (k == 10 && j < n && (buf[j] == ' ' || buf[j] == '\t')) {
      while (j < n && (buf[j] == ' ' || buf[j] == '\t')) j++;
      long a = 0, b = 0, c = 0, d = 0;
      int part = 0;
      while (j < n && buf[j] != '\n' && buf[j] != '\r' && buf[j] != ' ' && buf[j] != '\t') {
        char ch = buf[j];
        if (ch >= '0' && ch <= '9') {
          if (part == 0) a = a * 10 + (ch - '0');
          else if (part == 1) b = b * 10 + (ch - '0');
          else if (part == 2) c = c * 10 + (ch - '0');
          else if (part == 3) d = d * 10 + (ch - '0');
        } else if (ch == '.') {
          part++;
        }
        j++;
      }
      if (part == 3 && a < 256 && b < 256 && c < 256 && d < 256) {
        *out = (a << 24) | (b << 16) | (c << 8) | d;
        return 1;
      }
    }
    while (i < n && buf[i] != '\n') i++;
    i++;
  }
  return 0;
}

/* DNS 이름 건너뛰기(압축 포인터 포함); 실패 시 -1 */
static long skip_name(const unsigned char *r, long rn, long p){
  int guard = 0;
  while (p < rn && guard < 128) {
    unsigned char c = r[p];
    if ((c & 0xC0) == 0xC0) { return (p + 2 <= rn) ? p + 2 : -1; }
    if (c == 0) return p + 1;
    p += 1 + (long)c;
    guard++;
  }
  return -1;
}

long maru_dns_resolve(long hptr, long hlen){
  const char *host = (const char *)(uintptr_t)hptr;
  if (hlen <= 0 || hlen > 253) return -6;
  if (dns_srv == 0) {
    char rb[512];
    long n = read_file("/etc/resolv.conf", rb, (long)sizeof rb);
    if (n <= 0) return -1;
    long srv = 0;
    if (!parse_nameserver(rb, n, &srv)) return -1;
    dns_srv = srv;
  }
  unsigned char q[512];
  long qn = 0;
  long id = (((long)(uintptr_t)&q) >> 4) ^ (hlen << 8) ^ 0x5A5A;
  id &= 0xFFFF;
  q[qn++] = (unsigned char)((id >> 8) & 0xFF);
  q[qn++] = (unsigned char)(id & 0xFF);
  q[qn++] = 0x01; q[qn++] = 0x00;   /* RD */
  q[qn++] = 0x00; q[qn++] = 0x01;   /* QDCOUNT=1 */
  q[qn++] = 0; q[qn++] = 0; q[qn++] = 0; q[qn++] = 0;
  q[qn++] = 0; q[qn++] = 0;
  long i = 0;
  while (i < hlen) {
    long j = i;
    while (j < hlen && host[j] != '.') j++;
    long ll = j - i;
    if (ll <= 0 || ll > 63) return -7;
    if (qn + 1 + ll + 5 > (long)sizeof q) return -6;
    q[qn++] = (unsigned char)ll;
    for (long k = i; k < j; k++) q[qn++] = (unsigned char)host[k];
    i = j + 1;
  }
  q[qn++] = 0;
  q[qn++] = 0x00; q[qn++] = 0x01;   /* QTYPE A */
  q[qn++] = 0x00; q[qn++] = 0x01;   /* QCLASS IN */

  long fd = sy3(41 /*socket*/, 2 /*AF_INET*/, 2 /*SOCK_DGRAM*/, 0);
  if (fd < 0) return -2;
  long tv[2]; tv[0] = 3; tv[1] = 0;
  sy5(54 /*setsockopt*/, fd, 1 /*SOL_SOCKET*/, 20 /*SO_RCVTIMEO*/, (long)tv, 16);
  unsigned char sa[16];
  for (int k = 0; k < 16; k++) sa[k] = 0;
  sa[0] = 2; sa[1] = 0;
  long p = dns_port;
  sa[2] = (unsigned char)((p >> 8) & 0xFF); sa[3] = (unsigned char)(p & 0xFF);
  sa[4] = (unsigned char)((dns_srv >> 24) & 0xFF);
  sa[5] = (unsigned char)((dns_srv >> 16) & 0xFF);
  sa[6] = (unsigned char)((dns_srv >> 8) & 0xFF);
  sa[7] = (unsigned char)(dns_srv & 0xFF);
  if (sy6(44 /*sendto*/, fd, (long)q, qn, 0, (long)sa, 16) < 0) { sy1(3, fd); return -3; }
  unsigned char r[512];
  long rn = sy6(45 /*recvfrom*/, fd, (long)r, (long)sizeof r, 0, 0, 0);
  sy1(3, fd);
  if (rn < 12) return -4;
  if ((((long)r[0] << 8) | r[1]) != id) return -5;
  if ((r[2] & 0x80) == 0) return -5;            /* QR */
  int rcode = r[3] & 0x0F;
  if (rcode == 3) return -9;
  if (rcode != 0) return -5;
  int qd = ((int)r[4] << 8) | r[5];
  int an = ((int)r[6] << 8) | r[7];
  long pos = 12;
  for (int k = 0; k < qd; k++) {
    pos = skip_name(r, rn, pos);
    if (pos < 0 || pos + 4 > rn) return -5;
    pos += 4;
  }
  for (int k = 0; k < an; k++) {
    pos = skip_name(r, rn, pos);
    if (pos < 0 || pos + 10 > rn) return -5;
    int type = ((int)r[pos] << 8) | r[pos + 1];
    int cls = ((int)r[pos + 2] << 8) | r[pos + 3];
    int rdlen = ((int)r[pos + 8] << 8) | r[pos + 9];
    pos += 10;
    if (pos + rdlen > rn) return -5;
    if (type == 1 && cls == 1 && rdlen == 4) {
      return ((long)r[pos] << 24) | ((long)r[pos + 1] << 16) | ((long)r[pos + 2] << 8) | (long)r[pos + 3];
    }
    pos += rdlen;
  }
  return -5;
}
