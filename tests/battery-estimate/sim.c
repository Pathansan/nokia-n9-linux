/* SPDX-License-Identifier: GPL-2.0 */
/* Simulated N9 battery against the estimate in the kernel patch; see run.sh. */
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef int64_t s64;
#define min_t(t, a, b) ((t)(a) < (t)(b) ? (t)(a) : (t)(b))
#define clamp_t(t, v, lo, hi) ((t)(v) < (t)(lo) ? (t)(lo) : (t)(v) > (t)(hi) ? (t)(hi) : (t)(v))
static s64 div_s64(s64 a, int32_t b) { return a / b; }	/* the kernel's divisor is 32 bit too */

#include "state.h"
#include "step.h"

static const struct { int uv, pct; } tab[] = {
#include "table.h"
};
#define N ((int)(sizeof(tab) / sizeof(tab[0])))

static double ocv_of(double pct)	/* mV */
{
	for (int i = 1; i < N; i++)
		if (pct >= tab[i].pct)
			return (tab[i].uv + (pct - tab[i].pct) * (tab[i - 1].uv - tab[i].uv) /
				(tab[i - 1].pct - tab[i].pct)) / 1000.0;
	return tab[N - 1].uv / 1000.0;
}

static int pct_of(int uv)		/* like power_supply_ocv2cap_simple() */
{
	if (uv >= tab[0].uv)
		return tab[0].pct;
	for (int i = 1; i < N; i++)
		if (uv >= tab[i].uv)
			return tab[i].pct + (tab[i - 1].pct - tab[i].pct) * (uv - tab[i].uv) /
				(tab[i - 1].uv - tab[i].uv);
	return 0;
}

struct sim {
	double mah, soc, r_ohm;		/* the real cell: its resistance is not known to the driver */
	struct bq27xxx_ocv_state st;
	double old;			/* the estimate before this change, 1/100 %, -1 = none */
	int poll_s, since;
	double max_err, max_old, over;	/* over: how far the estimate was above the real charge */
};

static int est(const struct sim *s) { return (s->st.soc_ppm + 5000) / 10000; }

static void reading(struct sim *s, double ma)
{
	int volt = lround(ocv_of(s->soc) + ma * s->r_ohm), curr = lround(ma);
	int pct = pct_of(volt * 1000 - curr * 200);
	int w = abs(curr) < 50 ? 500 : abs(curr) < 200 ? 250 : 100;

	bq27xxx_ocv_step(&s->st, pct, volt, curr, s->since * 1000u, 1450);
	s->old = s->old < 0 ? pct * 100 : s->old + (pct * 100 - s->old) * w / 1000;
	s->since = 0;
}

/* ma > 0 charges; jitter moves the load around its mean. Stops when empty. */
static void run(struct sim *s, double ma, double jitter, int seconds)
{
	s->max_err = s->max_old = s->over = 0;
	for (int t = 0; t < seconds && s->soc > 0; t++) {
		double i = ma + jitter * sin(t / 37.0);

		if (i > 0 && ocv_of(s->soc) + i * s->r_ohm > 4200)	/* the charger holds 4.20 V */
			i = fmax((4200 - ocv_of(s->soc)) / s->r_ohm, 0);
		if (i > 0 && i < 100 && ma > 0)
			i = 0;						/* and ends at 100 mA */
		s->soc = fmin(s->soc + i / 36.0 / s->mah, 100);
		if (++s->since >= s->poll_s) {
			reading(s, i);
			s->max_err = fmax(s->max_err, fabs(est(s) - s->soc));
			s->over = fmax(s->over, est(s) - s->soc);
			s->max_old = fmax(s->max_old, fabs(s->old / 100 - s->soc));
		}
	}
}

static int bad;
static void check(const char *what, const struct sim *s, bool ok)
{
	printf("%-4s %-52s real %5.1f  new %3d (worst error %4.1f, too high %4.1f)  old %3.0f (%4.1f)\n",
	       ok ? "ok" : "FAIL", what, s->soc, est(s), s->max_err, s->over, s->old / 100, s->max_old);
	bad += !ok;
}

static struct sim at(double soc, double r_ohm, double mah, int poll_s)
{
	struct sim s = { .mah = mah, .soc = soc, .r_ohm = r_ohm, .old = -1, .poll_s = poll_s };
	return s;
}

int main(void)
{
	static const double r[] = { 0.15, 0.2, 0.35, 0.45 }, cap[] = { 1450, 1200 };
	char name[80];

	for (int a = 0; a < 4; a++)
		for (int b = 0; b < 2; b++) {
			struct sim s = at(31, r[a], cap[b], 5);
			/* an aged cell fills faster than 1450 mAh would: unseen by counting, reads low */
			double aged = 100 * 400 * (1 / cap[b] - 1 / 1450.0);

#define NAME(x) (snprintf(name, sizeof(name), "%s, R %.0f mOhm, %.0f mAh", x, r[a] * 1000, cap[b]), name)
			run(&s, -40, 10, 60);
			run(&s, 400, 60, 3600);
			check(NAME("charging 1 h from 31 %"), &s, s.max_err <= 8 + aged && s.over <= 3);
			run(&s, -276, 100, 3600);
			check(NAME("then 1 h on battery"), &s, s.max_err <= 12 && s.over <= 5);
			run(&s, -276, 100, 100000);
			check(NAME("until empty"), &s, est(&s) <= 2 && s.over <= 8);
			s = at(60, r[a], cap[b], 5);
			run(&s, -40, 10, 60);
			run(&s, 500, 60, 5 * 3600);
			check(NAME("charged to the end"), &s, est(&s) >= 97);
		}

	struct sim s = at(31, 0.35, 1450, 5);
	run(&s, 400, 60, 1800);
	run(&s, -40, 10, 120);
	check("started on the charger, 2 min after unplugging", &s, fabs(est(&s) - s.soc) <= 4);

	s = at(50, 0.35, 1450, 5);
	run(&s, -700, 50, 10);
	run(&s, -100, 20, 120);
	check("first reading under heavy load, 2 min later", &s, fabs(est(&s) - s.soc) <= 8);

	s = at(80, 0.35, 1450, 360);
	run(&s, -90, 60, 6 * 3600);
	check("read only every 6 min, 6 h", &s, s.max_err <= 8);

	s = at(8, 0.35, 1450, 5);
	run(&s, -300, 50, 60);
	run(&s, -300, 50, 100000);
	check("from 8 % until empty", &s, est(&s) <= 2);

	/* extremes must not overflow or leave 0..100 % */
	struct bq27xxx_ocv_state st = { 0 };
	srand(1);
	for (int i = 0; i < 2000000; i++) {
		bq27xxx_ocv_step(&st, rand() % 101, 2500 + rand() % 2101, rand() % 6001 - 3000,
				 i % 7 ? (unsigned int)rand() % 20000 : UINT_MAX, i % 5 ? 1450 : 0);
		if (st.soc_ppm < 0 || st.soc_ppm > 1000000) { printf("FAIL out of range\n"); bad++; break; }
	}
	printf(bad ? "%d FAILED\n" : "all passed\n", bad);
	return bad != 0;
}
