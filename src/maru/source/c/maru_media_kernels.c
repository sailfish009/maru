/* Freestanding media kernels for Maru LLVM IR link test.
 * No libc, malloc, stdio, or FFmpeg dependency. Pointer arguments are
 * passed as long addresses through Maru's C FFI.
 */
typedef unsigned char u8;
typedef unsigned long u64;

long maru_media_probe(long x) { return x + 42; }

long maru_media_k_gray(long rgb_addr, long n, long out_addr) {
    const u8 *rgb = (const u8 *)(unsigned long)rgb_addr;
    u8 *out = (u8 *)(unsigned long)out_addr;
    long i;
    if (!rgb || !out || n <= 0) return -1;
    for (i = 0; i < n; i++) {
        long r = rgb[3*i], g = rgb[3*i+1], b = rgb[3*i+2];
        out[i] = (u8)((77*r + 150*g + 29*b) >> 8);
    }
    return n;
}

long maru_media_k_resize_nn(long in_addr, long iw, long ih, long out_addr,
                            long ow, long oh, long channels) {
    const u8 *in = (const u8 *)(unsigned long)in_addr;
    u8 *out = (u8 *)(unsigned long)out_addr;
    long y, x, c;
    if (!in || !out || iw <= 0 || ih <= 0 || ow <= 0 || oh <= 0) return -1;
    if (channels != 1 && channels != 3) return -2;
    for (y = 0; y < oh; y++) {
        long sy = (y * ih) / oh;
        for (x = 0; x < ow; x++) {
            long sx = (x * iw) / ow;
            for (c = 0; c < channels; c++) {
                out[(y * ow + x) * channels + c] = in[(sy * iw + sx) * channels + c];
            }
        }
    }
    return ow * oh * channels;
}

long maru_media_k_frame_diff(long a_addr, long b_addr, long n, long out_addr) {
    const u8 *a = (const u8 *)(unsigned long)a_addr;
    const u8 *b = (const u8 *)(unsigned long)b_addr;
    u8 *out = (u8 *)(unsigned long)out_addr;
    long i, sum = 0;
    if (!a || !b || !out || n <= 0) return -1;
    for (i = 0; i < n; i++) {
        long d = (long)a[i] - (long)b[i];
        if (d < 0) d = -d;
        if (d > 255) d = 255;
        out[i] = (u8)d;
        sum += d;
    }
    return sum;
}

long maru_media_k_block_motion(long prev_addr, long cur_addr, long w, long h,
                               long block, long radius) {
    const u8 *prev = (const u8 *)(unsigned long)prev_addr;
    const u8 *cur = (const u8 *)(unsigned long)cur_addr;
    long bx = (w - block) / 2, by = (h - block) / 2;
    long best_dx = 0, best_dy = 0, best_sad = 0x7fffffffffffffffL;
    long dx, dy, x, y;
    if (!prev || !cur || w <= 0 || h <= 0 || block <= 0 || block > w || block > h) return -1;
    for (dy = -radius; dy <= radius; dy++) {
        for (dx = -radius; dx <= radius; dx++) {
            long sad = 0;
            long cx = bx + dx, cy = by + dy;
            if (cx < 0 || cy < 0 || cx + block > w || cy + block > h) continue;
            for (y = 0; y < block; y++) {
                for (x = 0; x < block; x++) {
                    long d = (long)prev[(by + y) * w + (bx + x)] -
                             (long)cur[(cy + y) * w + (cx + x)];
                    if (d < 0) d = -d;
                    sad += d;
                }
            }
            if (sad < best_sad) { best_sad = sad; best_dx = dx; best_dy = dy; }
        }
    }
    return ((best_dx + 512) << 20) | ((best_dy + 512) << 8) | (best_sad & 255);
}

long maru_media_k_checksum(long addr, long n) {
    const u8 *p = (const u8 *)(unsigned long)addr;
    u64 h = 1469598103934665603UL;
    long i;
    if (!p || n < 0) return -1;
    for (i = 0; i < n; i++) { h ^= (u64)p[i]; h *= 1099511628211UL; }
    return (long)h;
}

/* Offset-aware variants for processing contiguous multi-frame buffers. */
long maru_media_k_gray_at(long base, long off, long n, long out, long outoff) {
    const u8 *rgb = (const u8 *)(unsigned long)base + off;
    u8 *dst = (u8 *)(unsigned long)out + outoff;
    long i;
    if (!base || !out || off < 0 || outoff < 0 || n <= 0) return -1;
    for (i = 0; i < n; i++) {
        long r = rgb[3*i], g = rgb[3*i+1], b = rgb[3*i+2];
        dst[i] = (u8)((77*r + 150*g + 29*b) >> 8);
    }
    return n;
}

long maru_media_k_resize_nn_at(long in_addr, long inoff, long iw, long ih,
                               long out_addr, long outoff, long ow, long oh, long channels) {
    const u8 *in = (const u8 *)(unsigned long)in_addr + inoff;
    u8 *out = (u8 *)(unsigned long)out_addr + outoff;
    long y, x, c;
    if (!in_addr || !out_addr || iw <= 0 || ih <= 0 || ow <= 0 || oh <= 0) return -1;
    if (channels != 1 && channels != 3) return -2;
    for (y = 0; y < oh; y++) {
        long sy = (y * ih) / oh;
        for (x = 0; x < ow; x++) {
            long sx = (x * iw) / ow;
            for (c = 0; c < channels; c++)
                out[(y * ow + x) * channels + c] = in[(sy * iw + sx) * channels + c];
        }
    }
    return ow * oh * channels;
}

long maru_media_k_frame_diff_at(long a_addr, long aoff, long b_addr, long boff,
                                long n, long out_addr, long outoff) {
    const u8 *a = (const u8 *)(unsigned long)a_addr + aoff;
    const u8 *b = (const u8 *)(unsigned long)b_addr + boff;
    u8 *out = (u8 *)(unsigned long)out_addr + outoff;
    long i, sum = 0;
    if (!a_addr || !b_addr || !out_addr || n <= 0) return -1;
    for (i = 0; i < n; i++) {
        long d = (long)a[i] - (long)b[i];
        if (d < 0) d = -d;
        if (d > 255) d = 255;
        out[i] = (u8)d;
        sum += d;
    }
    return sum;
}

long maru_media_k_block_motion_at(long prev_addr, long poff, long cur_addr, long coff,
                                  long w, long h, long block, long radius) {
    const u8 *prev = (const u8 *)(unsigned long)prev_addr + poff;
    const u8 *cur = (const u8 *)(unsigned long)cur_addr + coff;
    long bx = (w - block) / 2, by = (h - block) / 2;
    long best_dx = 0, best_dy = 0, best_sad = 0x7fffffffffffffffL;
    long dx, dy, x, y;
    if (!prev_addr || !cur_addr || w <= 0 || h <= 0 || block <= 0 || block > w || block > h) return -1;
    for (dy = -radius; dy <= radius; dy++) {
        for (dx = -radius; dx <= radius; dx++) {
            long sad = 0;
            long cx = bx + dx, cy = by + dy;
            if (cx < 0 || cy < 0 || cx + block > w || cy + block > h) continue;
            for (y = 0; y < block; y++) for (x = 0; x < block; x++) {
                long d = (long)prev[(by + y) * w + (bx + x)] -
                         (long)cur[(cy + y) * w + (cx + x)];
                if (d < 0) d = -d;
                sad += d;
            }
            if (sad < best_sad) { best_sad = sad; best_dx = dx; best_dy = dy; }
        }
    }
    return ((best_dx + 512) << 20) | ((best_dy + 512) << 8) | (best_sad & 255);
}

long maru_media_k_checksum_at(long base, long off, long n) {
    const u8 *p = (const u8 *)(unsigned long)base + off;
    u64 h = 1469598103934665603UL;
    long i;
    if (!base || n < 0) return -1;
    for (i = 0; i < n; i++) { h ^= (u64)p[i]; h *= 1099511628211UL; }
    return (long)h;
}
