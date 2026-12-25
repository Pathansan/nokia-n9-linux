// SPDX-License-Identifier: GPL-2.0-only
/*
 * n9-cam: the Nokia N9's rear camera (IMX125 behind the OMAP3 ISP) for the
 * Cheip shell. The ISP does colour, scaling and the like; this program wires
 * it up and runs exposure, white balance and focus.
 *
 *   n9-cam preview ROT        frames on stdout until it is closed
 *   n9-cam still ROT WIDE [FILE]   one full-size picture: as a JPEG in FILE and
 *                             a small copy on stdout, or raw on stdout
 *   n9-cam -f ...            the front camera: its preview is a mirror image
 *   n9-cam show FILE MAX      a JPEG scaled down, not below MAX
 *
 * A frame is "N9CM", width, height, bytes per pixel (u32), then the pixels
 * (4: RGBA, 3: RGB), turned ROT degrees clockwise. A line "focus" on stdin
 * focuses again. Exposure, colour and focus are left in /run/n9-cam.state,
 * so that the picture looks like the preview before it.
 */
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>
#include <linux/media.h>
#include <linux/videodev2.h>
#include <linux/v4l2-subdev.h>
#include <linux/v4l2-controls.h>
#ifndef V4L2_CID_CCS_ANALOGUE_GAIN_M0	/* linux/ccs.h */
#define V4L2_CID_CCS_ANALOGUE_GAIN_M0 (V4L2_CID_USER_CCS_BASE + 1)
#define V4L2_CID_CCS_ANALOGUE_GAIN_C0 (V4L2_CID_USER_CCS_BASE + 2)
#define V4L2_CID_CCS_ANALOGUE_GAIN_M1 (V4L2_CID_USER_CCS_BASE + 3)
#define V4L2_CID_CCS_ANALOGUE_GAIN_C1 (V4L2_CID_USER_CCS_BASE + 4)
#endif
#include <jpeglib.h>
#include "omap3isp.h"

#define STATE (front ? "/run/n9-cam-front.state" : "/run/n9-cam.state")
#define die(...) do { fprintf(stderr, "n9-cam: " __VA_ARGS__); fprintf(stderr, "\n"); cleanup(); exit(1); } while (0)

enum { PIX, BIN, SCA, CSI, CCDC, PREV, RSZ, OUT, NENT };
static const char *names[NENT] = {
	"imx125 pixel_array", "imx125 binner", "imx125 scaler", "OMAP3 ISP CSI2a",
	"OMAP3 ISP CCDC", "OMAP3 ISP preview", "OMAP3 ISP resizer", "OMAP3 ISP resizer output",
};
/* the one over the screen: 648x488, fixed focus, on the older CCP2 link */
static const char *front_names[NENT] = {
	"tcm8500md pixel_array", "tcm8500md binner", 0, "OMAP3 ISP CCP2",
	"OMAP3 ISP CCDC", "OMAP3 ISP preview", "OMAP3 ISP resizer", "OMAP3 ISP resizer output",
};
static int front, mirror;
static struct { __u32 id; int fd; } ent[NENT];
static int streaming, nbuf;
static volatile sig_atomic_t quit;
static struct { void *p; size_t len; } buf[4];
static char lens_path[128];

static struct state { double us, gain, r, b; int lens; } st = { 20000, 2, 1.6, 1.5, -1 };

static void cleanup(void)
{
	int t = V4L2_BUF_TYPE_VIDEO_CAPTURE;
	if (streaming)
		ioctl(ent[OUT].fd, VIDIOC_STREAMOFF, &t);
	streaming = 0;
}
static void on_sig(int s) { (void)s; quit = 1; }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }

/* ---- wiring ---- */

static int dev_open(unsigned maj, unsigned min)
{
	char l[64], t[256], p[300];
	snprintf(l, sizeof l, "/sys/dev/char/%u:%u", maj, min);
	ssize_t n = readlink(l, t, sizeof t - 1);
	if (n < 0) return -1;
	t[n] = 0;
	snprintf(p, sizeof p, "/dev/%s", strrchr(t, '/') + 1);
	return open(p, O_RDWR | O_CLOEXEC);
}

static void find(int md)
{
	struct media_entity_desc d = { .id = MEDIA_ENT_ID_FLAG_NEXT };
	while (!ioctl(md, MEDIA_IOC_ENUM_ENTITIES, &d)) {
		for (int i = 0; i < NENT; i++) {
			if (!names[i]) continue;
			size_t n = strlen(names[i]);
			/* the sensor's names end in its address */
			if (!strncmp(d.name, names[i], n) && (!d.name[n] || (i <= SCA && d.name[n] == ' '))) {
				ent[i].id = d.id;
				ent[i].fd = dev_open(d.dev.major, d.dev.minor);
				if (ent[i].fd < 0) die("%s: %s", d.name, strerror(errno));
			}
		}
		d.id |= MEDIA_ENT_ID_FLAG_NEXT;
	}
	for (int i = 0; i < NENT; i++)
		if (names[i] && !ent[i].id) die("%s not found", names[i]);
}

static void unlink_all(int md)
{
	struct media_entity_desc d = { .id = MEDIA_ENT_ID_FLAG_NEXT };
	while (!ioctl(md, MEDIA_IOC_ENUM_ENTITIES, &d)) {
		struct media_pad_desc pads[16];
		struct media_link_desc links[32];
		struct media_links_enum e = { .entity = d.id, .pads = pads, .links = links };
		if (d.pads <= 16 && d.links <= 32 && !ioctl(md, MEDIA_IOC_ENUM_LINKS, &e))
			for (int i = 0; i < d.links; i++)
				if ((links[i].flags & MEDIA_LNK_FL_ENABLED) && !(links[i].flags & MEDIA_LNK_FL_IMMUTABLE)) {
					links[i].flags = 0;
					ioctl(md, MEDIA_IOC_SETUP_LINK, &links[i]);
				}
		d.id |= MEDIA_ENT_ID_FLAG_NEXT;
	}
}

static void lnk(int md, int a, int pa, int b, int pb)
{
	struct media_link_desc l = {
		.source = { .entity = ent[a].id, .index = pa, .flags = MEDIA_PAD_FL_SOURCE },
		.sink = { .entity = ent[b].id, .index = pb, .flags = MEDIA_PAD_FL_SINK },
		.flags = MEDIA_LNK_FL_ENABLED,
	};
	if (ioctl(md, MEDIA_IOC_SETUP_LINK, &l)) die("link %s: %s", names[a], strerror(errno));
}

static struct v4l2_mbus_framefmt fmt(int e, int pad, __u32 code, int w, int h)
{
	struct v4l2_subdev_format f = { .which = V4L2_SUBDEV_FORMAT_ACTIVE, .pad = pad,
		.format = { .width = w, .height = h, .code = code, .field = V4L2_FIELD_NONE } };
	if (ioctl(ent[e].fd, VIDIOC_SUBDEV_S_FMT, &f)) die("format %s:%d: %s", names[e], pad, strerror(errno));
	return f.format;
}

static struct v4l2_rect sel(int e, int pad, __u32 target, int x, int y, int w, int h)
{
	struct v4l2_subdev_selection s = { .which = V4L2_SUBDEV_FORMAT_ACTIVE, .pad = pad, .target = target, .r = { x, y, w, h } };
	if (ioctl(ent[e].fd, VIDIOC_SUBDEV_S_SELECTION, &s)) die("area %s:%d: %s", names[e], pad, strerror(errno));
	return s.r;
}

static long ctrl_get(__u32 id)
{
	struct v4l2_ext_control c = { .id = id };
	struct v4l2_ext_controls cs = { .which = V4L2_CTRL_WHICH_CUR_VAL, .count = 1, .controls = &c };
	return ioctl(ent[PIX].fd, VIDIOC_G_EXT_CTRLS, &cs) ? -1 : (id == V4L2_CID_PIXEL_RATE ? (long)c.value64 : c.value);
}
static void ctrl_set(__u32 id, int v)
{
	struct v4l2_control c = { .id = id, .value = v };
	if (ioctl(ent[PIX].fd, VIDIOC_S_CTRL, &c)) fprintf(stderr, "n9-cam: control %x=%d: %s\n", id, v, strerror(errno));
}
static long ctrl_max(__u32 id)
{
	struct v4l2_queryctrl q = { .id = id };
	return ioctl(ent[PIX].fd, VIDIOC_QUERYCTRL, &q) ? -1 : q.maximum;
}

static double line_us;
/* the sensor to a w x h picture on the resizer's output */
static void setup(int full, int w, int h)
{
	const __u32 raw = front ? MEDIA_BUS_FMT_SGRBG10_1X10 : MEDIA_BUS_FMT_SRGGB10_1X10;
	int sw = full ? 3568 : 1784, sh = full ? 2464 : 1232;
	struct v4l2_mbus_framefmt f;
	if (front) {
		full = 0; sw = 648; sh = 488;
		sel(PIX, 0, V4L2_SEL_TGT_CROP, 0, 0, sw, sh);
		fmt(BIN, 0, raw, sw, sh);
		sel(BIN, 0, V4L2_SEL_TGT_COMPOSE, 0, 0, sw, sh);
		f = fmt(BIN, 1, raw, sw, sh);
		goto isp;
	}
	/* widths divisible by 4 or the bus slips: 3568, not 3572 */
	sel(PIX, 0, V4L2_SEL_TGT_CROP, 2, 0, 3568, 2464);
	fmt(BIN, 0, raw, 3568, 2464);
	sel(BIN, 0, V4L2_SEL_TGT_COMPOSE, 0, 0, sw, sh);
	fmt(SCA, 0, raw, sw, sh);
	sel(SCA, 0, V4L2_SEL_TGT_COMPOSE, 0, 0, sw, sh);
	f = fmt(SCA, 1, raw, sw, sh);
isp:
	fmt(CSI, 0, f.code, f.width, f.height);
	f = fmt(CSI, 1, f.code, f.width, f.height);
	fmt(CCDC, 0, f.code, f.width, f.height);
	f = fmt(CCDC, 2, f.code, f.width, f.height);	/* one line less */
	fmt(PREV, 0, f.code, f.width, f.height);
	f = fmt(PREV, 1, MEDIA_BUS_FMT_UYVY8_1X16, f.width, f.height);
	fmt(RSZ, 0, f.code, f.width, f.height);
	/* the middle, in the shape asked for */
	int cw = f.width & ~15, ch = cw * h / w;
	if (ch > (int)f.height) { ch = f.height & ~1; cw = ch * w / h; }
	if (full) { cw = w; ch = h; }	/* pixel for pixel */
	sel(RSZ, 0, V4L2_SEL_TGT_CROP, ((int)(f.width - cw) / 2) & ~1, ((int)f.height - ch) / 2 & ~1, cw, ch);
	f = fmt(RSZ, 1, f.code, w, h);
	if ((int)f.width != w || (int)f.height != h) die("size %dx%d, not %dx%d", f.width, f.height, w, h);
	if (getenv("N9CAM_LOG"))
		for (int e = 0; e < OUT; e++)
			for (int pad = 0; names[e] && pad < 3; pad++) {
				struct v4l2_subdev_format g = { .which = V4L2_SUBDEV_FORMAT_ACTIVE, .pad = pad };
				if (!ioctl(ent[e].fd, VIDIOC_SUBDEV_G_FMT, &g))
					fprintf(stderr, "n9-cam: %s:%d %dx%d %04x\n", names[e], pad, g.format.width, g.format.height, g.format.code);
			}
	/* 34 frames a second are twice what there is time for: half, and more light */
	if (front) ctrl_set(V4L2_CID_VBLANK, 555);
	double rate = ctrl_get(V4L2_CID_PIXEL_RATE);
	line_us = rate > 0 ? (sw + ctrl_get(V4L2_CID_HBLANK)) / rate * 1e6 : 24;
	fprintf(stderr, "n9-cam: %dx%d, line %.2f us, exposure up to %ld lines, frame blank %ld\n", w, h, line_us, ctrl_max(V4L2_CID_EXPOSURE), ctrl_get(V4L2_CID_VBLANK));
}

/* ---- the picture's look ---- */

static void colour(void)
{
	/* the sensor's black is 64 of 1023 */
	struct omap3isp_ccdc_bclamp bc = { .dcsubval = 64 };
	struct omap3isp_ccdc_update_config cc = { .update = OMAP3ISP_CCDC_BLCLAMP, .flag = 0, .bclamp = &bc };
	if (ioctl(ent[CCDC].fd, VIDIOC_OMAP3ISP_CCDC_CFG, &cc)) fprintf(stderr, "n9-cam: black level: %s\n", strerror(errno));
	int r = lrint(st.r * 32), b = lrint(st.b * 32);
	r = r > 255 ? 255 : r; b = b > 255 ? 255 : b;
	struct omap3isp_prev_wbal wb = { .dgain = 0x100, .coef0 = r, .coef1 = 32, .coef2 = 32, .coef3 = b };
	if (front) { wb.coef0 = wb.coef3 = 32; wb.coef1 = r; wb.coef2 = b; }	/* its first pixel is a green one */
	const char *t = getenv("N9CAM_WB");	/* c0,c1,c2,c3 to find out which is which */
	if (t) { int c[4]; if (sscanf(t, "%d,%d,%d,%d", c, c + 1, c + 2, c + 3) == 4) { wb.coef0 = c[0]; wb.coef1 = c[1]; wb.coef2 = c[2]; wb.coef3 = c[3]; } }
	/* the driver starts with a black offset of its own, for another sensor */
	struct omap3isp_prev_blkadj ba = { 0, 0, 0 };
	struct omap3isp_prev_update_config pc = { .update = OMAP3ISP_PREV_WB | OMAP3ISP_PREV_BLKADJ, .flag = OMAP3ISP_PREV_WB | OMAP3ISP_PREV_BLKADJ, .wbal = &wb, .blkadj = &ba };
	if (ioctl(ent[PREV].fd, VIDIOC_OMAP3ISP_PRV_CFG, &pc)) fprintf(stderr, "n9-cam: colour: %s\n", strerror(errno));
}

/* the gain register for a gain: (m0 x + c0) / (m1 x + c1) = g */
static int gain_code(double g)
{
	if (!front) return lrint(256 - 256 / g);
	static double m0, c0, m1, c1; static int have;
	if (!have++) {
		m0 = (int16_t)ctrl_get(V4L2_CID_CCS_ANALOGUE_GAIN_M0); c0 = (int16_t)ctrl_get(V4L2_CID_CCS_ANALOGUE_GAIN_C0);
		m1 = (int16_t)ctrl_get(V4L2_CID_CCS_ANALOGUE_GAIN_M1); c1 = (int16_t)ctrl_get(V4L2_CID_CCS_ANALOGUE_GAIN_C1);
		fprintf(stderr, "n9-cam: gain (%g x + %g) / (%g x + %g), up to %ld\n", m0, c0, m1, c1, ctrl_max(V4L2_CID_ANALOGUE_GAIN));
	}
	double d = g * m1 - m0, x = d ? (c0 - g * c1) / d : 0;
	return lrint(fmin(fmax(x, 0), ctrl_max(V4L2_CID_ANALOGUE_GAIN)));
}

static void exposure(void)
{
	long max = ctrl_max(V4L2_CID_EXPOSURE), l = lrint(st.us / line_us);
	double g = st.gain;
	if (l > max) { g *= (double)l / max; l = max; }	/* the rest as gain */
	if (l < 1) l = 1;
	if (g < 1) g = 1;
	if (g > 8) g = 8;
	ctrl_set(V4L2_CID_EXPOSURE, l);
	ctrl_set(V4L2_CID_ANALOGUE_GAIN, gain_code(g));
}

static void lens(int pos)
{
	if (front) return;
	char s[8];
	int fd = open(lens_path, O_WRONLY | O_CLOEXEC);
	if (fd < 0) return;
	int n = snprintf(s, sizeof s, "%d", pos);
	if (write(fd, s, n) < 0) { static int once; if (!once++) fprintf(stderr, "n9-cam: lens: %s\n", strerror(errno)); }
	close(fd);
}

/* ---- frames ---- */

static size_t stride, imgsize;
static void start(int w, int h, int n)
{
	int fd = ent[OUT].fd, t = V4L2_BUF_TYPE_VIDEO_CAPTURE;
	struct v4l2_format f = { .type = t, .fmt.pix = { .width = w, .height = h, .pixelformat = V4L2_PIX_FMT_UYVY, .field = V4L2_FIELD_NONE } };
	if (ioctl(fd, VIDIOC_S_FMT, &f)) die("output format: %s", strerror(errno));
	stride = f.fmt.pix.bytesperline;
	imgsize = f.fmt.pix.sizeimage;
	struct v4l2_requestbuffers rb = { .count = n, .type = t, .memory = V4L2_MEMORY_MMAP };
	if (ioctl(fd, VIDIOC_REQBUFS, &rb) || rb.count < 2) die("buffers: %s", strerror(errno));
	nbuf = rb.count > 4 ? 4 : rb.count;
	for (int i = 0; i < nbuf; i++) {
		struct v4l2_buffer b = { .index = i, .type = t, .memory = V4L2_MEMORY_MMAP };
		if (ioctl(fd, VIDIOC_QUERYBUF, &b)) die("buffer: %s", strerror(errno));
		buf[i].len = b.length;
		buf[i].p = mmap(0, b.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd, b.m.offset);
		if (buf[i].p == MAP_FAILED || ioctl(fd, VIDIOC_QBUF, &b)) die("buffer: %s", strerror(errno));
	}
	if (ioctl(fd, VIDIOC_STREAMON, &t)) die("start: %s", strerror(errno));
	streaming = 1;
}
static int take(void)
{
	struct pollfd p = { .fd = ent[OUT].fd, .events = POLLIN };
	int r = poll(&p, 1, getenv("N9CAM_WAIT") ? atoi(getenv("N9CAM_WAIT")) * 1000 : 4000);
	if (r < 0 && errno == EINTR) return -1;
	if (r <= 0) die("no picture from the sensor");
	struct v4l2_buffer b = { .type = V4L2_BUF_TYPE_VIDEO_CAPTURE, .memory = V4L2_MEMORY_MMAP };
	if (ioctl(ent[OUT].fd, VIDIOC_DQBUF, &b)) die("frame: %s", strerror(errno));
	return b.index;
}
/* the camera's buffers are uncached: read once, in large pieces */
static uint8_t *cached;
static uint8_t *copy(int i)
{
	size_t n = imgsize;
	if (!cached && posix_memalign((void **)&cached, 64, n + 64)) die("memory");
	uint8_t *d = cached; const uint8_t *s = buf[i].p;
#ifdef __ARM_NEON
	for (; n >= 64; n -= 64)
		__asm__ volatile("vldm %1!, {d0-d7}\n\tvst1.8 {d0-d3}, [%0 :256]!\n\tvst1.8 {d4-d7}, [%0 :256]!" : "+r"(d), "+r"(s) : : "d0","d1","d2","d3","d4","d5","d6","d7","memory");
#endif
	memcpy(d, s, n);
	return cached;
}
static void give(int i)
{
	struct v4l2_buffer b = { .index = i, .type = V4L2_BUF_TYPE_VIDEO_CAPTURE, .memory = V4L2_MEMORY_MMAP };
	ioctl(ent[OUT].fd, VIDIOC_QBUF, &b);
}

static void put(const void *p, size_t n)
{
	const char *c = p;
	while (n) {
		ssize_t w = write(1, c, n);
		if (w < 0 && errno == EINTR && !quit) continue;
		if (w <= 0) { quit = 1; return; }
		c += w; n -= w;
	}
}

static inline uint8_t cl(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }
/* one pixel, BT.601 limited range */
static inline void rgb(const uint8_t *row, int x, uint8_t *o)
{
	const uint8_t *q = row + (x & ~1) * 2;
	int u = q[0] - 128, v = q[2] - 128, y = 298 * (row[x * 2 + 1] - 16) + 128;
	o[0] = cl((y + 409 * v) >> 8);
	o[1] = cl((y - 100 * u - 208 * v) >> 8);
	o[2] = cl((y + 516 * u) >> 8);
}

/* turned `rot` clockwise, written out in strips of whole output rows */
/* part of the picture, turned, in strips: `sink` gets n rows at a time */
#define STRIP 16
static void turn(const uint8_t *src, int x0, int y0, int cw, int ch, int rot, int bpp, void (*sink)(uint8_t *, int, int))
{
	int ow = rot % 180 ? ch : cw, oh = rot % 180 ? cw : ch;
	uint8_t *o = malloc((size_t)ow * STRIP * bpp);
	if (!o) die("memory");
	if (bpp == 4) memset(o, 255, (size_t)ow * STRIP * bpp);
	for (int y = 0; y < oh && !quit; y += STRIP) {
		int n = oh - y < STRIP ? oh - y : STRIP;
		if (rot % 180 == 0) {
			for (int j = 0; j < n; j++)
				for (int x = 0; x < ow; x++) {
					int sx = !!rot != mirror ? cw - 1 - x : x, sy = rot ? ch - 1 - (y + j) : y + j;
					rgb(src + (y0 + sy) * stride, x0 + sx, o + ((size_t)j * ow + x) * bpp);
				}
		} else {
			/* along the source's rows: they are what is next in memory */
			for (int x = 0; x < ow; x++) {
				int sy = (rot == 90) != mirror ? ch - 1 - x : x;
				const uint8_t *row = src + (y0 + sy) * stride;
				for (int j = 0; j < n; j++) {
					int sx = rot == 90 ? y + j : cw - 1 - (y + j);
					rgb(row, x0 + sx, o + ((size_t)j * ow + x) * bpp);
				}
			}
		}
		sink(o, n, ow * bpp);
	}
	free(o);
}

static void to_pipe(uint8_t *o, int n, int row) { put(o, (size_t)n * row); }

static void head(int w, int h, int bpp)
{
	__u32 hd[4] = { 0, w, h, bpp };
	memcpy(hd, "N9CM", 4);
	put(hd, sizeof hd);
}

static void emit(const uint8_t *src, int x0, int y0, int cw, int ch, int rot, int bpp)
{
	head(rot % 180 ? ch : cw, rot % 180 ? cw : ch, bpp);
	turn(src, x0, y0, cw, ch, rot, bpp, to_pipe);
}

/* ---- the photo as a JPEG file, and a small copy of it for the pipe ---- */

static struct { struct jpeg_compress_struct c; uint8_t *small; int k, sw, sh, y; } jp;

static void to_jpeg(uint8_t *o, int n, int row)
{
	JSAMPROW r[STRIP];
	for (int j = 0; j < n; j++) {
		r[j] = o + j * row;
		if ((jp.y + j) % jp.k == 0 && (jp.y + j) / jp.k < jp.sh)
			for (int x = 0; x < jp.sw; x++) {
				uint8_t *d = jp.small + (((size_t)(jp.y + j) / jp.k) * jp.sw + x) * 4;
				memcpy(d, r[j] + x * jp.k * 3, 3);
				d[3] = 255;
			}
	}
	for (int j = 0; j < n; ) j += jpeg_write_scanlines(&jp.c, r + j, n - j);
	jp.y += n;
}

static void photo(const char *path, const uint8_t *src, int x0, int y0, int cw, int ch, int rot)
{
	int ow = rot % 180 ? ch : cw, oh = rot % 180 ? cw : ch;
	char tmp[512];
	if (snprintf(tmp, sizeof tmp, "%s.part", path) >= (int)sizeof tmp) die("name too long");
	FILE *f = fopen(tmp, "wb");
	if (!f) die("%s: %s", tmp, strerror(errno));
	struct jpeg_error_mgr er;
	jp.c.err = jpeg_std_error(&er);
	jpeg_create_compress(&jp.c);
	jpeg_stdio_dest(&jp.c, f);
	jp.c.image_width = ow; jp.c.image_height = oh;
	jp.c.input_components = 3; jp.c.in_color_space = JCS_RGB;
	jpeg_set_defaults(&jp.c);
	jpeg_set_quality(&jp.c, 92, TRUE);
	jp.k = (ow > oh ? ow : oh) / 160;
	jp.sw = ow / jp.k; jp.sh = oh / jp.k;
	if (!(jp.small = calloc((size_t)jp.sw * jp.sh, 4))) die("memory");
	jpeg_start_compress(&jp.c, TRUE);
	turn(src, x0, y0, cw, ch, rot, 3, to_jpeg);
	if (quit) { fclose(f); unlink(tmp); return; }
	jpeg_finish_compress(&jp.c);
	/* on the disk before it gets its name: the battery may be pulled flat */
	int bad = fflush(f) || ferror(f) || fsync(fileno(f));
	if (fclose(f) || bad || rename(tmp, path)) { int e = errno; unlink(tmp); die("not saved: %s", strerror(e)); }
	head(jp.sw, jp.sh, 4);
	put(jp.small, (size_t)jp.sw * jp.sh * 4);
}

/* a photo from the disk, small enough for the screen: the decoder leaves out
 * what is not needed, which takes a tenth of the time */
static int show(const char *path, int max)
{
	struct jpeg_decompress_struct d;
	struct jpeg_error_mgr er;
	FILE *f = fopen(path, "rb");
	if (!f) die("%s: %s", path, strerror(errno));
	d.err = jpeg_std_error(&er);
	jpeg_create_decompress(&d);
	jpeg_stdio_src(&d, f);
	jpeg_read_header(&d, TRUE);
	d.out_color_space = JCS_EXT_RGBA;
	d.scale_num = 1;
	int big = d.image_width > d.image_height ? d.image_width : d.image_height;
	for (d.scale_denom = 1; d.scale_denom < 8 && big / (int)(d.scale_denom * 2) >= max; ) d.scale_denom *= 2;
	jpeg_start_decompress(&d);
	int row = d.output_width * 4;
	uint8_t *o = malloc(row);
	if (!o) die("memory");
	head(d.output_width, d.output_height, 4);
	while (d.output_scanline < d.output_height) {
		JSAMPROW r = o;
		jpeg_read_scanlines(&d, &r, 1);
		put(o, row);
	}
	return 0;
}

/* ---- exposure, white balance, focus ---- */

static double lin(double y) { y = (y - 16) / 219; return y <= 0 ? 0 : pow(y, 2.2); }

/* what a frame says: mean light, light of the brightest part, colour */
struct look { double luma, hot, r, g, b; int n; };
static struct look measure(const uint8_t *p, int w, int h)
{
	struct look l = { 0 };
	double sum = 0, wt = 0;
	long n = 0, hot = 0;
	int sp = w > 1000 ? 48 : 12;
	for (int y = 4; y < h - 4; y += sp)
		for (int x = 4; x < w - 4; x += sp) {
			const uint8_t *q = p + y * stride + (x & ~1) * 2;
			int Y = q[1], u = q[0] - 128, v = q[2] - 128;
			/* the middle counts double */
			int m = (abs(x - w / 2) < w / 4 && abs(y - h / 2) < h / 4) ? 2 : 1;
			sum += lin(Y) * m; wt += m; n++;
			if (Y > 225) hot++;
			if (Y > 40 && Y < 215) {
				double yy = Y - 16;
				double r = 1.164 * yy + 1.596 * v, g = 1.164 * yy - .392 * u - .813 * v, b = 1.164 * yy + 2.017 * u;
				/* strong colours say nothing about the light */
				double hi = fmax(r, fmax(g, b)), lo = fmin(r, fmin(g, b));
				if (lo > 4 && hi < 250 && (hi - lo) / hi < .55) {
					l.r += pow(r / 255, 2.2); l.g += pow(g / 255, 2.2); l.b += pow(b / 255, 2.2); l.n++;
				}
			}
		}
	l.luma = sum / wt;
	l.hot = (double)hot / n;
	return l;
}

static int settled, tuned;
static int adapt(const struct look *l)
{
	/* exposure: a middle grey, less when much of the picture is burnt */
	double want = l->hot > .08 ? .12 : .17;
	double f = want / fmax(l->luma, .002);
	f = f > 4 ? 4 : f < .25 ? .25 : f;
	int still = f > .85 && f < 1.18, did = 0;
	if (!still) {
		double tot = st.us * st.gain * pow(f, .7);
		/* up to 1/30 s first, then gain to 4, then slower, then the rest */
		double us = fmin(tot, 33000), g = tot / us;
		if (g > 4) { us = fmin(tot / 4, ctrl_max(V4L2_CID_EXPOSURE) * line_us); g = fmin(tot / us, 8); }
		us = fmax(us, line_us * 2);
		st.us = us; st.gain = g < 1 ? 1 : g;
		exposure();
		did = 1;
	} else if (l->n > 60) {
		/* colour only from a well lit picture */
		double kr = l->g / fmax(l->r, 1e-3), kb = l->g / fmax(l->b, 1e-3);
		/* quickly while the camera starts, then slowly, and not for a trifle */
		double e = tuned < 4 ? .45 : .2, dead = tuned < 4 ? .03 : .1;
		if (tuned < 4) tuned++;
		if (fabs(kr - 1) > dead || fabs(kb - 1) > dead) {
			kr = pow(fmin(fmax(kr, .5), 2), e); kb = pow(fmin(fmax(kb, .5), 2), e);
			st.r = fmin(fmax(st.r * kr, .8), 4);
			st.b = fmin(fmax(st.b * kb, .8), 4);
			colour();
			did = 1;
		}
	}
	settled = still ? settled + 1 : 0;
	return did;
}

/* detail in the middle of the picture, whatever its light */
static double sharp(const uint8_t *p, int w, int h)
{
	double s = 0, m = 0;
	for (int y = h * 3 / 10; y < h * 7 / 10; y += 3) {
		const uint8_t *q = p + y * stride + 1;
		int a = 0, b = 0;
		for (int x = w * 3 / 10; x < w * 7 / 10; x++) {
			int d = q[x * 2] - q[x * 2 + 4];
			a += d * d; b += q[x * 2];
		}
		s += a; m += b;
	}
	return s / (m * m + 1) * 1e6;
}

/* the lens: all the way through in steps, then finer around the best */
static struct { int on, wait, fine, from, to, step, pos, best; double top; } af;
static void focus_start(void)
{
	memset(&af, 0, sizeof af);
	af.on = 1; af.from = af.pos = 0; af.to = 960; af.step = 80; af.wait = 4;
	lens(af.pos);
}
static void focus_step(double s)
{
	if (!af.on || --af.wait > 0) return;
	if (getenv("N9CAM_LOG")) fprintf(stderr, "n9-cam: lens %d detail %.3f\n", af.pos, s);
	if (s > af.top) { af.top = s; af.best = af.pos; }
	af.pos += af.step;
	if (af.pos > af.to || (s < af.top * .5 && af.pos > af.best + 3 * af.step)) {
		if (!af.fine) {
			af.fine = 1; af.step = 20;
			af.from = af.pos = af.best > 60 ? af.best - 60 : 0;
			af.to = af.best + 60 > 1023 ? 1023 : af.best + 60;
			af.top = 0; af.wait = 4;
			lens(af.pos);
			return;
		}
		af.on = 0;
		st.lens = af.best;
		/* always from the same side: the coil has play */
		lens(af.best > 40 ? af.best - 40 : 0); usleep(20000); lens(af.best);
		fprintf(stderr, "n9-cam: focus at %d (%.3f)\n", af.best, af.top);
		return;
	}
	lens(af.pos);
	af.wait = 3;
}

static void load(void)
{
	FILE *f = fopen(STATE, "r");
	struct state s;
	if (f && fscanf(f, "%lf %lf %lf %lf %d", &s.us, &s.gain, &s.r, &s.b, &s.lens) == 5 &&
	    s.us > 10 && s.us < 500000 && s.gain >= 1 && s.gain <= 8 && s.r >= .5 && s.r <= 8 && s.b >= .5 && s.b <= 8)
		st = s;
	if (f) fclose(f);
}
static void save(void)
{
	FILE *f = fopen("/run/n9-cam.new", "w");
	if (!f) return;
	fprintf(f, "%f %f %f %f %d\n", st.us, st.gain, st.r, st.b, st.lens);
	fclose(f);
	rename("/run/n9-cam.new", STATE);
}

static void put_file(const char *p, const char *t)
{
	int fd = open(p, O_WRONLY | O_CLOEXEC);
	if (fd < 0) return;
	if (write(fd, t, strlen(t)) < 0) fprintf(stderr, "n9-cam: %s: %s\n", p, strerror(errno));
	close(fd);
}

/* both sensors have one address on the bus: the other must be off. It would
 * stay on for a second after its last use: not while this one waits */
static void wait_other_off(void)
{
	static const char *delay[2] = { "/sys/bus/i2c/devices/1-0010/power/autosuspend_delay_ms", "/sys/bus/i2c/devices/1-1010/power/autosuspend_delay_ms" };
	put_file(delay[!front], "0");
	put_file(delay[front], "1000");
	const char *p = front ? "/sys/bus/i2c/devices/1-0010/power/runtime_status" : "/sys/bus/i2c/devices/1-1010/power/runtime_status";
	for (int i = 0; i < 150 && !quit; i++) {
		char t[16] = "";
		int fd = open(p, O_RDONLY | O_CLOEXEC);
		if (fd < 0) return;
		ssize_t n = read(fd, t, sizeof t - 1);
		close(fd);
		if (n > 0 && !strncmp(t, "suspended", 9)) return;
		usleep(20000);
	}
	if (!quit) die("the other camera stays on");
}

int main(int argc, char **argv)
{
	if (argc > 1 && !strcmp(argv[1], "-f")) {
		front = 1;
		memcpy(names, front_names, sizeof names);
		argv++; argc--;
	}
	if (argc < 3) { fprintf(stderr, "n9-cam preview ROT | still ROT WIDE [FILE] | show FILE MAX\n"); return 2; }
	if (!strcmp(argv[1], "show")) return show(argv[2], argc > 3 ? atoi(argv[3]) : 800);
	int full = !strcmp(argv[1], "still"), rot = atoi(argv[2]) % 360, wide = argc > 3 && atoi(argv[3]);
	struct sigaction sa = { .sa_handler = on_sig };	/* no restart: it ends the wait */
	sigaction(SIGTERM, &sa, 0); sigaction(SIGINT, &sa, 0); sigaction(SIGHUP, &sa, 0);
	signal(SIGPIPE, SIG_IGN);
	snprintf(lens_path, sizeof lens_path, "/sys/bus/i2c/devices/1-000e/position");
	/* one at a time: the next waits until this one let go of the sensor */
	int lk = open("/run/n9-cam.lock", O_RDWR | O_CREAT | O_CLOEXEC, 0600);
	while (lk >= 0 && flock(lk, LOCK_EX) && errno == EINTR)
		if (quit) return 0;
	wait_other_off();
	if (quit) return 0;	/* switched again meanwhile */
	int md = open("/dev/media0", O_RDWR | O_CLOEXEC);
	if (md < 0) die("no camera: %s", strerror(errno));
	find(md);
	unlink_all(md);
	if (front) lnk(md, BIN, 1, CSI, 0);
	lnk(md, CSI, 1, CCDC, 0); lnk(md, CCDC, 2, PREV, 0); lnk(md, PREV, 1, RSZ, 0); lnk(md, RSZ, 1, OUT, 0);
	load();
	int w = full && !front ? 3264 : 640, h = full && !front ? 2448 : 480;
	mirror = front && !full;	/* like a mirror, but the photo as others see it */
	setup(full, w, h);
	exposure();
	colour();
	start(w, h, full ? 2 : 4);
	double t0 = now();
	int n = 0;
	if (full) {
		/*
		 * The sensor at full size sees less light than binned for the
		 * preview: one look at a frame, the exposure set right, and the
		 * picture is the first one taken with it.
		 */
		int at = -1;
		for (;; n++) {
			int i = take();
			if (quit || i < 0) break;
			if (n == 0 && st.lens >= 0) lens(st.lens);
			if (at < 0 && n >= 2) {
				struct look l = measure(buf[i].p, w, h);
				double f = (l.hot > .08 ? .12 : .17) / fmax(l.luma, .004);
				f = pow(fmin(fmax(f, .3), 6), .9);
				fprintf(stderr, "n9-cam: light %.3f, exposure x%.2f\n", l.luma, f);
				at = n;
				if (f > 1.12 || f < .89) {
					double tot = st.us * st.gain * f;
					/* a hand holds still for 1/20 s; then gain; then longer */
					double us = fmin(tot / st.gain, fmax(st.us, 50000)), g = tot / us;
					if (g > 4) { us = fmin(tot / 4, ctrl_max(V4L2_CID_EXPOSURE) * line_us); g = fmin(tot / us, 8); }
					st.us = us; st.gain = fmax(g, 1);
					exposure();
					at = n + 3;
				}
			}
			if (at < 0 || n < at) { give(i); continue; }
			fprintf(stderr, "n9-cam: picture after %.1f s, %.0f us x%.1f\n", now() - t0, st.us, st.gain);
			int ch = wide ? (w * 9 / 16) & ~1 : h;
			if (argc > 4) photo(argv[4], copy(i), 0, (h - ch) / 2, w, ch, rot);
			else emit(copy(i), 0, (h - ch) / 2, w, ch, rot, 3);
			fprintf(stderr, "n9-cam: done after %.1f s\n", now() - t0);
			break;
		}
		cleanup();
		return quit;
	}
	fcntl(0, F_SETFL, O_NONBLOCK);
	int changed = 0, want_focus = !front, moved = 0, in = 1;
	double detail = 0, last = 0, tc = 0, tw = 0;
	while (!quit) {
		int i = take();
		if (i < 0) break;
		double t1 = now();
		uint8_t *p = copy(i);
		give(i);
		double t2 = now();
		n++;
		if (n == 1) lens(st.lens >= 0 ? st.lens : 300);
		char c[64];
		ssize_t r = in ? read(0, c, sizeof c - 1) : -1;
		if (r > 0) { c[r] = 0; if (strstr(c, "focus")) want_focus = !front; }
		else if (r == 0) in = 0;
		if (n > 2) emit(p, 0, 0, w, h, rot, 4);
		/* a change shows four or five frames later: wait for it */
		if (n - changed > 5 && n % 2 == 0 && !af.on) {
			struct look l = measure(p, w, h);
			if (adapt(&l)) changed = n;
			if (getenv("N9CAM_LOG"))
				fprintf(stderr, "n9-cam: %d light %.3f hot %.2f, %.0f us x%.1f, r %.2f b %.2f (seen %.2f %.2f, %d)\n", n, l.luma, l.hot, st.us, st.gain, st.r, st.b, l.r / l.g, l.b / l.g, l.n);
		}
		double s = sharp(p, w, h);
		if (af.on) {
			focus_step(s);
			if (!af.on) { detail = 0; last = now(); }
		} else if (want_focus && (settled > 1 || n > 40)) {
			want_focus = 0;
			focus_start();
		} else if (!want_focus && now() - last > 1.5) {
			/* another subject: the detail changed and stays changed */
			if (detail == 0) detail = s;
			moved = (s < detail * .55 || s > detail * 1.8) ? moved + 1 : 0;
			if (moved > 12) { moved = 0; want_focus = !front; }
		}
		tc += t2 - t1; tw += now() - t2;
		if (n % 30 == 0) save();
	}
	fprintf(stderr, "n9-cam: %d frames, %.1f a second, copy %.1f ms, work %.1f ms\n", n, n / (now() - t0), tc / n * 1e3, tw / n * 1e3);
	save();
	cleanup();
	return 0;
}
