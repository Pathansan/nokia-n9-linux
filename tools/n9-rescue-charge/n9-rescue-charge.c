/* n9-rescue-charge: charge an empty N9 from the rescue shell (no perl, no
 * gauge driver). Same register writes as leste-overlay/usr/local/sbin/n9-charged:
 * kicks the TWL5031 BCC watchdog and sets the bq24156 to 500 mA in, 650 mA
 * charge, 4.20 V, every 2 s. Reads the bq27521 gauge directly (0x55).
 * Stops charging above 45.0 C, below 0 C or above 4.30 V.
 *   n9-rescue-charge [regs]      (regs: print registers once) */
#include <fcntl.h>
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static int bus[2] = {-1, -1};
static volatile int run = 1;
static void stop(int s) { (void)s; run = 0; }

static int xfer(int b, struct i2c_msg *m, int n) {
	struct i2c_rdwr_ioctl_data d = { m, n };
	return ioctl(bus[b], I2C_RDWR, &d) == n ? 0 : -1;
}
static int rd(int b, int a, int r) {
	unsigned char o = r, i = 0;
	struct i2c_msg m[2] = { { a, 0, 1, &o }, { a, I2C_M_RD, 1, &i } };
	return xfer(b, m, 2) ? -1 : i;
}
static int rdw(int b, int a, int r) {
	unsigned char o = r, i[2] = {0, 0};
	struct i2c_msg m[2] = { { a, 0, 1, &o }, { a, I2C_M_RD, 2, i } };
	return xfer(b, m, 2) ? -1 : i[0] | i[1] << 8;
}
static int wr(int b, int a, int r, int v) {
	unsigned char o[2] = { r, v };
	struct i2c_msg m[1] = { { a, 0, 2, o } };
	return xfer(b, m, 1);
}
#define BCC 0, 0x4a
#define CHG 1, 0x6b
#define GAUGE 1, 0x55

int main(int argc, char **argv) {
	setvbuf(stdout, NULL, _IOLBF, 0);
	/* started from the initramfs: the I2C buses may not be there yet */
	for (int b = 0; b < 2; b++) {
		char p[16]; snprintf(p, sizeof p, "/dev/i2c-%d", b);
		for (int i = 0; (bus[b] = open(p, O_RDWR)) < 0; i++) {
			if (i == 60) { perror(p); return 1; }
			usleep(250000);
		}
	}
	if (argc > 1 && !strcmp(argv[1], "regs")) {
		printf("bcc aa=%02x ab=%02x ac=%02x\n", rd(BCC, 0xaa) & 0xff, rd(BCC, 0xab) & 0xff, rd(BCC, 0xac) & 0xff);
		for (int r = 0; r <= 6; r++) printf("chg %d=%02x\n", r, rd(CHG, r) & 0xff);
		return 0;
	}
	int id = -1;
	for (int i = 0; i < 60; i++) {
		if ((id = rd(CHG, 3)) >= 0 && (id >> 5) == 2) break;
		usleep(250000);
	}
	if (id < 0 || (id >> 5) != 2) { fprintf(stderr, "no bq2415x charger found (%d)\n", id); return 1; }
	signal(SIGTERM, stop); signal(SIGINT, stop);
	time_t t0 = time(NULL);
	while (run) {
		int mv = rdw(GAUGE, 0x0c), tk = rdw(GAUGE, 0x0a), ma = rdw(GAUGE, 0x0e);
		int dc = tk < 0 ? -9999 : tk - 2731;      /* 0.1 K -> 0.1 C */
		if (ma > 32767) ma -= 65536;
		const char *why = mv < 0 || tk < 0 ? "gauge not answering"
			: dc < 0 || dc > 450 ? "battery temperature out of range"
			: mv > 4300 ? "battery overvoltage" : NULL;
		const char *st;
		if (why) {
			wr(CHG, 1, 0x4c); st = why;            /* CE=1: charging off */
		} else {
			int a = rd(BCC, 0xaa);
			if (a >= 0) wr(BCC, 0xaa, a | 2);       /* BCC watchdog kick */
			int ctl = rd(BCC, 0xab), sts = rd(BCC, 0xac);
			if (ctl >= 0 && sts >= 0 && sts != 0xaa && (sts & 4) && (ctl & 0x0b) != 0x0b)
				wr(BCC, 0xab, ctl | 0x0b);          /* CHGMODE_SW, SW_USBCHRG_EN, SW_CHRG_DET */
			wr(CHG, 0, 0xc0); wr(CHG, 1, 0x48); wr(CHG, 2, 0x8e); wr(CHG, 4, 0x19); wr(CHG, 5, 0x04);
			int s = rd(CHG, 0);
			static const char *n[] = { "ready", "charging", "full", "fault" };
			st = s < 0 ? "charger not answering" : n[(s >> 4) & 3];
		}
		printf("%5lds %s %d mV %d mA %d.%d C\n", (long)(time(NULL) - t0), st, mv, ma, dc / 10, abs(dc % 10));
		sleep(2);
	}
	wr(CHG, 1, 0x4c);
	return 0;
}
