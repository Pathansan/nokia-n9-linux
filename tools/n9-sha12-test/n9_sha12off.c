// SPDX-License-Identifier: GPL-2.0
/* Test: while loaded, the SHA12 block's interface clock is off. Unload omap_sham first. */
#include <linux/module.h>
#include <linux/clk.h>
#include <linux/clk-provider.h>
#include <linux/io.h>
#include <linux/delay.h>
#include <linux/err.h>
static struct clk *ick;
static bool off = true;
module_param(off, bool, 0444);
static int __init sha12off_init(void)
{
	void __iomem *cm = ioremap(0x48004a00, 0x40), *sha = ioremap(0x480c3000, 0x80);
	int ret = 0;

	if (!cm || !sha) { ret = -ENOMEM; goto out; }
	ick = clk_get(NULL, "sha12_ick");
	if (IS_ERR(ick)) { ret = PTR_ERR(ick); goto out; }
	pr_info("n9_sha12: enable_count %d iclken1 %08x idlest1 %08x\n", __clk_is_enabled(ick), readl(cm + 0x10), readl(cm + 0x20));
	if (readl(cm + 0x10) & BIT(27))
		pr_info("n9_sha12: sysconfig %08x sysstatus %08x\n", readl(sha + 0x60), readl(sha + 0x64));
	if (!off || !__clk_is_enabled(ick)) { clk_put(ick); ret = -ECANCELED; goto out; }
	clk_disable(ick);
	udelay(100);
	pr_info("n9_sha12: off, iclken1 %08x idlest1 %08x\n", readl(cm + 0x10), readl(cm + 0x20));
out:
	if (cm) iounmap(cm);
	if (sha) iounmap(sha);
	return ret;
}
static void __exit sha12off_exit(void)
{
	pr_info("n9_sha12: clock back on: %d\n", clk_enable(ick));
	clk_put(ick);
}
module_init(sha12off_init);
module_exit(sha12off_exit);
MODULE_LICENSE("GPL");
