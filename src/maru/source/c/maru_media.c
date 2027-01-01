/* maru_media.c - minimal C ABI media shim over FFmpeg 9.1 static libs.
 * Decodes video frames to fixed-size gray8 or rgb24 fields and exposes
 * long handles plus byte/copy getters suitable for Maru C FFI.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>

#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libavutil/imgutils.h>
#include <libavutil/frame.h>
#include <libswscale/swscale.h>

#define MM_MAX_HANDLES 32
#define MM_MAX_FRAMES 512

typedef struct {
    int used;
    int width;
    int height;
    int channels;
    int frame_count;
    uint8_t *frames;
} MaruMediaHandle;

static MaruMediaHandle g_handles[MM_MAX_HANDLES];

void maru_media_init(void) {
    memset(g_handles, 0, sizeof(g_handles));
}

static MaruMediaHandle *mm_get(long h) {
    if (h <= 0 || h > MM_MAX_HANDLES) return NULL;
    MaruMediaHandle *mh = &g_handles[h - 1];
    return mh->used ? mh : NULL;
}

static void mm_free_handle(MaruMediaHandle *mh) {
    if (!mh) return;
    free(mh->frames);
    memset(mh, 0, sizeof(*mh));
}

long maru_media_open(const char *path, long width, long height, long gray) {
    if (!path || width <= 0 || height <= 0 || width > 4096 || height > 4096) return -1;
    AVFormatContext *fmt = NULL;
    if (avformat_open_input(&fmt, path, NULL, NULL) < 0) return -2;
    if (avformat_find_stream_info(fmt, NULL) < 0) { avformat_close_input(&fmt); return -3; }
    int vs = av_find_best_stream(fmt, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0);
    if (vs < 0) { avformat_close_input(&fmt); return -4; }
    AVStream *st = fmt->streams[vs];
    const AVCodec *dec = avcodec_find_decoder(st->codecpar->codec_id);
    if (!dec) { avformat_close_input(&fmt); return -5; }
    AVCodecContext *ctx = avcodec_alloc_context3(dec);
    if (!ctx) { avformat_close_input(&fmt); return -6; }
    if (avcodec_parameters_to_context(ctx, st->codecpar) < 0) {
        avcodec_free_context(&ctx); avformat_close_input(&fmt); return -7;
    }
    if (avcodec_open2(ctx, dec, NULL) < 0) {
        avcodec_free_context(&ctx); avformat_close_input(&fmt); return -8;
    }
    int channels = gray ? 1 : 3;
    enum AVPixelFormat dst_fmt = gray ? AV_PIX_FMT_GRAY8 : AV_PIX_FMT_RGB24;
    struct SwsContext *sws = sws_getContext(ctx->width, ctx->height, ctx->pix_fmt,
                                             (int)width, (int)height, dst_fmt,
                                             SWS_BILINEAR, NULL, NULL, NULL);
    if (!sws) { avcodec_free_context(&ctx); avformat_close_input(&fmt); return -9; }
    AVFrame *frame = av_frame_alloc();
    AVFrame *out = av_frame_alloc();
    if (!frame || !out) {
        if (frame) av_frame_free(&frame);
        if (out) av_frame_free(&out);
        sws_freeContext(sws); avcodec_free_context(&ctx); avformat_close_input(&fmt);
        return -10;
    }
    out->width = (int)width;
    out->height = (int)height;
    out->format = dst_fmt;
    if (av_frame_get_buffer(out, 1) < 0) {
        av_frame_free(&frame); av_frame_free(&out); sws_freeContext(sws);
        avcodec_free_context(&ctx); avformat_close_input(&fmt); return -11;
    }
    size_t frame_bytes = (size_t)width * (size_t)height * (size_t)channels;
    uint8_t *frames = (uint8_t *)malloc(frame_bytes * MM_MAX_FRAMES);
    if (!frames) {
        av_frame_free(&frame); av_frame_free(&out); sws_freeContext(sws);
        avcodec_free_context(&ctx); avformat_close_input(&fmt); return -12;
    }
    int count = 0;
    AVPacket *pkt = av_packet_alloc();
    if (!pkt) { free(frames); av_frame_free(&frame); av_frame_free(&out);
        sws_freeContext(sws); avcodec_free_context(&ctx); avformat_close_input(&fmt); return -13; }
    int flushing = 0;
    int sent_flush = 0;
    while (count < MM_MAX_FRAMES) {
        if (!flushing) {
            int rr = av_read_frame(fmt, pkt);
            if (rr < 0) {
                flushing = 1;
            } else {
                int isv = (pkt->stream_index == vs);
                if (isv) {
                    if (avcodec_send_packet(ctx, pkt) < 0) {
                        av_packet_unref(pkt);
                        continue;
                    }
                }
                av_packet_unref(pkt);
                if (!isv) continue;
            }
        }
        if (flushing && !sent_flush) {
            avcodec_send_packet(ctx, NULL);
            sent_flush = 1;
        }
        int got = 0;
        while (count < MM_MAX_FRAMES) {
            int r = avcodec_receive_frame(ctx, frame);
            if (r == AVERROR(EAGAIN) || r == AVERROR_EOF) break;
            if (r < 0) break;
            sws_scale(sws, (const uint8_t * const *)frame->data, frame->linesize,
                      0, frame->height, out->data, out->linesize);
            uint8_t *dst = frames + (size_t)count * frame_bytes;
            for (int y = 0; y < height; y++) {
                memcpy(dst + (size_t)y * width * channels,
                       out->data[0] + (size_t)y * out->linesize[0],
                       (size_t)width * channels);
            }
            count++;
            got = 1;
            av_frame_unref(frame);
        }
        if (flushing && !got) break;
    }
    av_packet_free(&pkt);
    av_frame_free(&frame);
    av_frame_free(&out);
    sws_freeContext(sws);
    avcodec_free_context(&ctx);
    avformat_close_input(&fmt);

    int slot = -1;
    for (int i = 0; i < MM_MAX_HANDLES; i++) {
        if (!g_handles[i].used) { slot = i; break; }
    }
    if (slot < 0) { free(frames); return -14; }
    MaruMediaHandle *mh = &g_handles[slot];
    mh->used = 1;
    mh->width = (int)width;
    mh->height = (int)height;
    mh->channels = channels;
    mh->frame_count = count;
    mh->frames = frames;
    return slot + 1;
}

long maru_media_frames(long h) { MaruMediaHandle *m = mm_get(h); return m ? m->frame_count : -1; }
long maru_media_width(long h) { MaruMediaHandle *m = mm_get(h); return m ? m->width : -1; }
long maru_media_height(long h) { MaruMediaHandle *m = mm_get(h); return m ? m->height : -1; }
long maru_media_channels(long h) { MaruMediaHandle *m = mm_get(h); return m ? m->channels : -1; }

long maru_media_byte(long h, long frame, long index) {
    MaruMediaHandle *m = mm_get(h);
    if (!m || frame < 0 || frame >= m->frame_count) return -1;
    long n = (long)m->width * m->height * m->channels;
    if (index < 0 || index >= n) return -1;
    return (long)m->frames[(size_t)frame * n + index];
}

long maru_media_copy(long h, long frame, void *dst, long capacity) {
    MaruMediaHandle *m = mm_get(h);
    if (!m || !dst || frame < 0 || frame >= m->frame_count) return -1;
    long n = (long)m->width * m->height * m->channels;
    if (capacity < n) return -2;
    memcpy(dst, m->frames + (size_t)frame * n, (size_t)n);
    return n;
}

long maru_media_checksum(long h) {
    MaruMediaHandle *m = mm_get(h);
    if (!m) return -1;
    uint64_t fnv = 1469598103934665603ULL;
    size_t n = (size_t)m->width * m->height * m->channels * (size_t)m->frame_count;
    for (size_t i = 0; i < n; i++) {
        fnv ^= (uint64_t)m->frames[i];
        fnv *= 1099511628211ULL;
    }
    return (long)fnv;
}

long maru_media_close(long h) {
    MaruMediaHandle *m = mm_get(h);
    if (!m) return -1;
    mm_free_handle(m);
    return 0;
}

long maru_media_frame_checksum(long h, long frame) {
    MaruMediaHandle *m = mm_get(h);
    if (!m || frame < 0 || frame >= m->frame_count) return -1;
    size_t n = (size_t)m->width * m->height * m->channels;
    uint64_t fnv = 1469598103934665603ULL;
    const uint8_t *p = m->frames + (size_t)frame * n;
    for (size_t i = 0; i < n; i++) { fnv ^= (uint64_t)p[i]; fnv *= 1099511628211ULL; }
    return (long)fnv;
}

long maru_media_write_raw(long h, const char *path) {
    MaruMediaHandle *m = mm_get(h);
    if (!m || !path) return -1;
    FILE *fp = fopen(path, "wb");
    if (!fp) return -2;
    size_t n = (size_t)m->width * m->height * m->channels * (size_t)m->frame_count;
    size_t w = fwrite(m->frames, 1, n, fp);
    fclose(fp);
    return w == n ? (long)n : -3;
}
