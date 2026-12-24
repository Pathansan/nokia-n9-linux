// SPDX-License-Identifier: GPL-2.0
/*
 * Nokia N9: CPU voltage that really follows the CPU clock.
 *
 * twl-core sets SMARTREFLEX_ENABLE, so the TWL5031 takes VDD1 only from the
 * SmartReflex I2C bus. cpufreq-dt sets it through the regulator on the main
 * bus, which the chip then ignores: VDD1 stayed at 1.2 V at 800 MHz, where the
 * OPP table asks for 1.325 V. This module sends the voltage through the PRM
 * voltage controller around each clock change.
 *
 * boost=1 also allows the 1 GHz step. The N9 shipped with it, but the
 * "speed binned" bit ti-cpufreq looks at is not set on these chips; the OPP1G
 * calibration fuse is, and is checked here. Load before cpufreq-dt, or reload
 * cpufreq-dt afterwards.
 */
#include <linux/clk.h>
#include <linux/cpu.h>
#include <linux/cpufreq.h>
#include <linux/delay.h>
#include <linux/io.h>
#include <linux/iopoll.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/slab.h>

#define PRM_GR		0x48307200
#define VC_CMD_VAL_0	0x2c
#define VC_BYPASS	0x3c
#define VC_VALID	BIT(24)
#define SR_ADDR		0x12
#define SR_VDD1		0x00
#define FUSE_OPP1G	0x48002380

static void __iomem *prm;
static unsigned int cur_uv;
static bool boosted;
static DEFINE_MUTEX(lock);

static unsigned int khz_to_uv(unsigned int khz)
{
	if (khz <= 300000)
		return 1012500;
	if (khz <= 600000)
		return 1200000;
	if (khz <= 800000)
		return 1325000;
	return 1375000;
}

static int set_vdd1(unsigned int uv)
{
	u32 vsel = DIV_ROUND_UP(uv - 600000, 12500), v;
	int ret;

	mutex_lock(&lock);
	/* what the voltage controller sends when the CPU leaves retention */
	v = readl_relaxed(prm + VC_CMD_VAL_0);
	writel_relaxed((v & 0x00ffffff) | vsel << 24, prm + VC_CMD_VAL_0);

	v = vsel << 16 | SR_VDD1 << 8 | SR_ADDR;
	writel_relaxed(v, prm + VC_BYPASS);
	writel(v | VC_VALID, prm + VC_BYPASS);
	ret = readl_poll_timeout(prm + VC_BYPASS, v, !(v & VC_VALID), 10, 5000);
	if (ret)
		pr_err("n9_cpuvolt: voltage controller did not answer\n");
	else
		cur_uv = uv;
	/* the supply ramps at 4 mV/us at the slowest */
	usleep_range(120, 200);
	mutex_unlock(&lock);
	return ret;
}

static int on_change(struct notifier_block *nb, unsigned long event, void *data)
{
	struct cpufreq_freqs *f = data;
	unsigned int uv = khz_to_uv(f->new);

	if ((event == CPUFREQ_PRECHANGE && f->new > f->old) ||
	    (event == CPUFREQ_POSTCHANGE && f->new < f->old))
		set_vdd1(uv);
	return NOTIFY_OK;
}
static struct notifier_block nb = { .notifier_call = on_change };

static int allow_1ghz(void)
{
	struct device_node *np;
	struct property *p, *old;
	void __iomem *fuse;
	u32 val;

	if (boosted)
		return 0;
	fuse = ioremap(FUSE_OPP1G, 4);
	if (!fuse)
		return -ENOMEM;
	val = readl(fuse);
	iounmap(fuse);
	if (!val) {
		pr_warn("n9_cpuvolt: this chip has no 1 GHz calibration\n");
		return -ENODEV;
	}
	np = of_find_node_by_name(NULL, "opp-1000000000");
	if (!np)
		return -ENOENT;
	p = kzalloc(sizeof(*p) + 2 * sizeof(__be32), GFP_KERNEL);
	if (!p) {
		of_node_put(np);
		return -ENOMEM;
	}
	p->name = "opp-supported-hw";
	p->length = 2 * sizeof(__be32);
	p->value = p + 1;
	((__be32 *)p->value)[0] = cpu_to_be32(0xffffffff);
	((__be32 *)p->value)[1] = cpu_to_be32(3);
	old = of_find_property(np, "opp-supported-hw", NULL);
	if (old)
		of_remove_property(np, old);
	of_add_property(np, p);
	old = of_find_property(np, "turbo-mode", NULL);
	if (old)
		of_remove_property(np, old);
	of_node_put(np);
	boosted = true;
	pr_info("n9_cpuvolt: 1 GHz allowed (fuse %#x)\n", val);
	return 0;
}

static int boost_set(const char *s, const struct kernel_param *kp)
{
	bool on;
	int ret = kstrtobool(s, &on);

	return ret ? ret : on ? allow_1ghz() : 0;
}
static const struct kernel_param_ops boost_ops = {
	.set = boost_set, .get = param_get_bool,
};
module_param_cb(boost, &boost_ops, &boosted, 0644);
MODULE_PARM_DESC(boost, "allow 1 GHz; reload cpufreq-dt afterwards");
module_param_named(microvolts, cur_uv, uint, 0444);

static int __init n9_cpuvolt_init(void)
{
	struct clk *clk;
	unsigned int khz;

	if (!of_machine_is_compatible("nokia,omap3-n9"))
		return -ENODEV;
	prm = ioremap(PRM_GR, 0x100);
	if (!prm)
		return -ENOMEM;
	khz = cpufreq_get(0);
	if (!khz) {
		clk = clk_get(get_cpu_device(0), NULL);
		khz = IS_ERR(clk) ? 800000 : clk_get_rate(clk) / 1000;
		if (!IS_ERR(clk))
			clk_put(clk);
	}
	set_vdd1(khz_to_uv(khz));
	pr_info("n9_cpuvolt: %u kHz, VDD1 %u uV\n", khz, cur_uv);
	return cpufreq_register_notifier(&nb, CPUFREQ_TRANSITION_NOTIFIER);
}
/* no exit: without the module the voltage no longer follows the clock */
module_init(n9_cpuvolt_init);

MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Nokia N9 CPU voltage and 1 GHz step");
