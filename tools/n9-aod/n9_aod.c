// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nokia N9: let the AMOLED panel hold a still picture on its own.
 *
 * The panel is a command mode one: it has a memory and refreshes itself from it. The kernel still keeps the
 * whole display engine and the DSI link running while a still clock is shown. With "park" set, switching the
 * output off (DPMS) shuts those down but leaves the panel lit, showing the last frame. Switching the output on
 * brings the link back without a panel reset; if the panel does not answer as expected, the normal start-up
 * with reset is used.
 *
 * Works from outside the built-in panel driver (panel-dsi-cm), whose struct is mirrored below.
 */
#include <linux/backlight.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/io.h>
#include <linux/iopoll.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/reboot.h>
#include <linux/regulator/consumer.h>
#include <drm/drm_connector.h>
#include <drm/drm_crtc.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_modes.h>
#include <drm/drm_panel.h>
#include <video/mipi_display.h>

/* the start of panel-dsi-cm.c's struct, 6.6 with the N9 patch */
struct panel_drv_data {
	struct mipi_dsi_device *dsi;
	struct drm_panel panel;
	struct drm_display_mode mode;
	struct drm_connector *connector;
	u16 cur_w, cur_h;
	bool rotated;
	struct mutex lock;
	struct backlight_device *bldev;
	struct backlight_device *extbldev;
	unsigned long hw_guard_end, hw_guard_wait;
	const void *panel_data;
	struct gpio_desc *reset_gpio;
	struct regulator_bulk_data supplies[2];
	bool use_dsi_backlight;
	bool enabled;
	bool intro_printed;
};

static bool park;
module_param(park, bool, 0644);
MODULE_PARM_DESC(park, "keep the panel lit when the output is switched off");
static bool idle;
module_param(idle, bool, 0644);
MODULE_PARM_DESC(idle, "parked: the panel's idle mode (8 colours)");
static unsigned int parked_count, fallback_count, retry_count;
module_param(parked_count, uint, 0444);
module_param(fallback_count, uint, 0444);
module_param(retry_count, uint, 0444);
static unsigned int no_sleep_count;
module_param(no_sleep_count, uint, 0444);
static u8 held_mode, held_brightness;	/* the panel's own words on return, before anything is written to it */
module_param(held_mode, byte, 0444);
module_param(held_brightness, byte, 0444);
static bool held;
module_param(held, bool, 0444);

/* the DSI block and its PHY; the N9's three lanes all have their positive wire on DX */
#define DSI_BASE		0x4804fc00
#define DSI_CIO_CFG1		0x48
#define DSI_CIO_IRQ_STATUS	0x4c
#define CIO_ULPS_ALL0		BIT(30)
#define DSI_TIMING1		0x58
#define DSI_CIO_CFG2		0x78
#define ULPS_SIG2_LANES		GENMASK(7, 5)
#define DSI_VC_CTRL(n)		(0x100 + (n) * 0x20)
#define PHY_CFG10		0x228
#define PHY_LANES		GENMASK(22, 17)	/* DY0 DX0 DY1 DX1 DY2 DX2 */
#define PHY_MARK1		(BIT(18) | BIT(20) | BIT(22))
#define PHY_OVERRIDE		BIT(27)
static void __iomem *dsi_regs;

/*
 * The GPU's clock source. After a start the register says 4, 192 MHz from DPLL4, while the kernel believes in its own
 * choice, CORE/2 from DPLL3. So nothing keeps DPLL4 running for the GPU; the display engine did by accident. With
 * that off, DPLL4 stops by itself, the GPU's registers do not answer (external abort in SGXReset) and the phone
 * crashes. Set to what the kernel believes (195 MHz), it stays powered whatever the display does.
 */
#define CM_SGX_BASE		0x48004b00
#define CM_SGX_FCLKEN		0x00
#define CM_SGX_CLKSEL		0x40
#define SGX_CORE_D2		5
static void __iomem *cm_sgx;
static unsigned int gpu_clock_found, gpu_refused_count;
module_param(gpu_clock_found, uint, 0444);
MODULE_PARM_DESC(gpu_clock_found, "the GPU's clock source when the module was loaded (5: as the kernel believes)");
module_param(gpu_refused_count, uint, 0444);

static bool gpu_clock_good(void)
{
	return (readl(cm_sgx + CM_SGX_CLKSEL) & 7) == SGX_CORE_D2;
}

static struct panel_drv_data *dd;
static const struct drm_panel_funcs *orig;
static struct drm_panel_funcs mine;

/* omapdrm's reads return 0 when they work, which mipi_dsi_dcs_get_power_mode() takes for "no data" */
static int power_mode(u8 *mode)
{
	return mipi_dsi_dcs_read(dd->dsi, MIPI_DCS_GET_POWER_MODE, mode, 1);
}

static bool wait_reg(u32 reg, u32 mask, u32 want)
{
	u32 v;

	return !readl_poll_timeout(dsi_regs + reg, v, (v & mask) == want, 20, 20000);
}

/*
 * The panel's receivers must be put into the ultra low power state before the link goes off. If the wires just
 * drop, the panel can take that for the start of something: then it still understands low power commands (first
 * lane only) but garbles everything at full speed until its next reset. As omapdss did up to 4.x.
 */
static bool lanes_sleep(void)
{
	u32 v;
	int i;

	writel(readl(dsi_regs + DSI_TIMING1) | BIT(15), dsi_regs + DSI_TIMING1);	/* force the stop state */
	if (!wait_reg(DSI_TIMING1, BIT(15), 0))
		return false;
	for (i = 0; i < 4; i++) {
		writel(readl(dsi_regs + DSI_VC_CTRL(i)) & ~BIT(0), dsi_regs + DSI_VC_CTRL(i));
		if (!wait_reg(DSI_VC_CTRL(i), BIT(0), 0))
			return false;
	}
	v = readl(dsi_regs + DSI_CIO_CFG2);
	if (v & (BIT(16) | BIT(17)))	/* still sending */
		return false;
	writel(CIO_ULPS_ALL0, dsi_regs + DSI_CIO_IRQ_STATUS);
	writel(v | ULPS_SIG2_LANES, dsi_regs + DSI_CIO_CFG2);
	readl(dsi_regs + DSI_CIO_CFG2);
	if (!wait_reg(DSI_CIO_IRQ_STATUS, CIO_ULPS_ALL0, CIO_ULPS_ALL0)) {
		writel(v, dsi_regs + DSI_CIO_CFG2);
		return false;
	}
	writel(v, dsi_regs + DSI_CIO_CFG2);
	readl(dsi_regs + DSI_CIO_CFG2);
	/* the wires stay low from here on: the output stage in its own ULPS mode, then switched off by the kernel */
	v = readl(dsi_regs + DSI_CIO_CFG1) & ~GENMASK(28, 27);
	writel(v | (2 << 27), dsi_regs + DSI_CIO_CFG1);
	return wait_reg(DSI_CIO_CFG1, GENMASK(26, 25), 2 << 25);
}

/*
 * The way out: Mark-1 (positive wire high, negative low) for 1 ms, then the stop state. The link hardware was reset
 * meanwhile, does not know that the panel sleeps and will not send this, so drive the wires by hand.
 */
static void lanes_wake(void)
{
	u32 l = readl(dsi_regs + PHY_CFG10) & ~(PHY_LANES | PHY_OVERRIDE);

	writel(l | PHY_MARK1, dsi_regs + PHY_CFG10);
	writel(l | PHY_MARK1 | PHY_OVERRIDE, dsi_regs + PHY_CFG10);
	readl(dsi_regs + PHY_CFG10);
	usleep_range(1200, 2000);
	writel(l | PHY_MARK1, dsi_regs + PHY_CFG10);
	writel(l, dsi_regs + PHY_CFG10);
	readl(dsi_regs + PHY_CFG10);
	usleep_range(100, 200);
}

static int aod_disable(struct drm_panel *p)
{
	u8 mode = 0;
	int r;

	if (!READ_ONCE(park) || !dd->enabled || dd->rotated)
		return orig->disable(p);
	if (!gpu_clock_good()) {
		gpu_refused_count++;
		return orig->disable(p);
	}

	mutex_lock(&dd->lock);
	dd->dsi->mode_flags |= MIPI_DSI_MODE_LPM;
	r = power_mode(&mode);
	if (r < 0 || (mode & 0x14) != 0x14) {
		dd->dsi->mode_flags &= ~MIPI_DSI_MODE_LPM;
		mutex_unlock(&dd->lock);
		return orig->disable(p);
	}
	if (idle)
		mipi_dsi_dcs_write(dd->dsi, MIPI_DCS_ENTER_IDLE_MODE, NULL, 0);
	if (!lanes_sleep())
		no_sleep_count++;	/* the check on return covers it */
	dd->enabled = false;	/* brightness writes wait until the link is back */
	held = true;
	parked_count++;
	__module_get(THIS_MODULE);
	mutex_unlock(&dd->lock);
	pr_debug("n9_aod: parked, power mode %02x\n", mode);
	return 0;
}

static int aod_unprepare(struct drm_panel *p)
{
	return held ? 0 : orig->unprepare(p);	/* the supplies stay on */
}

static int aod_prepare(struct drm_panel *p)
{
	return held ? 0 : orig->prepare(p);
}

/* Is the link good? Asked at low power and at full speed. */
static int link_check(u8 *mode)
{
	int r = -EIO, i;

	dd->dsi->mode_flags |= MIPI_DSI_MODE_LPM;
	/* the first answer after the lanes come up is the panel's error report about that; asking clears it */
	for (i = 0; i < 5; i++) {
		r = power_mode(mode);
		if (r >= 0)
			break;
		retry_count++;
		usleep_range(2000, 4000);
	}
	if (r < 0)
		return r;
	mipi_dsi_dcs_read(dd->dsi, MIPI_DCS_GET_DISPLAY_BRIGHTNESS, &held_brightness, 1);
	held_mode = *mode;

	dd->dsi->mode_flags &= ~MIPI_DSI_MODE_LPM;
	for (i = 0; i < 3 && r >= 0; i++)
		r = power_mode(mode);
	dd->dsi->mode_flags |= MIPI_DSI_MODE_LPM;
	return r;
}

static int aod_enable(struct drm_panel *p)
{
	const struct drm_display_mode *m = NULL;
	u8 mode = 0;
	int r;

	if (!held)
		return orig->enable(p);

	if (dd->connector && dd->connector->state && dd->connector->state->crtc && dd->connector->state->crtc->state)
		m = &dd->connector->state->crtc->state->mode;

	mutex_lock(&dd->lock);
	lanes_wake();
	r = link_check(&mode);
	/* awake (bit 4), display on (bit 2), and still the upright picture */
	if (r < 0 || (mode & 0x14) != 0x14 || (m && m->hdisplay > m->vdisplay)) {
		pr_info("n9_aod: full panel start (read %d, power mode %02x)\n", r, mode);
		fallback_count++;
		held = false;
		mutex_unlock(&dd->lock);
		module_put(THIS_MODULE);
		return orig->enable(p);
	}
	if (mode & 0x40)
		mipi_dsi_dcs_write(dd->dsi, MIPI_DCS_EXIT_IDLE_MODE, NULL, 0);
	dd->dsi->mode_flags &= ~MIPI_DSI_MODE_LPM;
	dd->enabled = true;
	held = false;
	mutex_unlock(&dd->lock);
	if (dd->bldev)
		backlight_update_status(dd->bldev);
	module_put(THIS_MODULE);
	return 0;
}

/* read only: what the panel says about itself */
static int state_get(char *buf, const struct kernel_param *kp)
{
	u8 pm = 0, am = 0, br = 0;
	int a = -1, b = -1, c = -1;

	mutex_lock(&dd->lock);
	if (dd->enabled) {
		a = mipi_dsi_dcs_read(dd->dsi, MIPI_DCS_GET_POWER_MODE, &pm, 1);
		b = mipi_dsi_dcs_read(dd->dsi, MIPI_DCS_GET_ADDRESS_MODE, &am, 1);
		c = mipi_dsi_dcs_read(dd->dsi, MIPI_DCS_GET_DISPLAY_BRIGHTNESS, &br, 1);
	}
	mutex_unlock(&dd->lock);
	return sysfs_emit(buf, "power %02x (%d) address %02x (%d) brightness %02x (%d) held %d\n", pm, a, am, b, br, c, held);
}
static const struct kernel_param_ops state_ops = { .get = state_get };
module_param_cb(state, &state_ops, NULL, 0444);

/* going down: the output switched off then means dark, as without the module */
static int aod_reboot(struct notifier_block *nb, unsigned long what, void *cmd)
{
	WRITE_ONCE(park, false);
	return NOTIFY_DONE;
}
static struct notifier_block aod_nb = { .notifier_call = aod_reboot };

static int __init aod_init(void)
{
	struct backlight_device *bl = backlight_device_get_by_name("4804fc00.encoder.0");

	if (!bl)
		return -ENODEV;
	dd = bl_get_data(bl);
	/* the mirrored struct must fit what is really there */
	if (!dd || dd->bldev != bl || &dd->dsi->dev != bl->dev.parent || dd->panel.dev != bl->dev.parent ||
	    !dd->panel.funcs || dd->mode.hdisplay != 480 || dd->mode.vdisplay != 854 || dd->cur_w != 480) {
		pr_err("n9_aod: not the panel driver this was made for\n");
		put_device(&bl->dev);
		return -EINVAL;
	}
	dsi_regs = ioremap(DSI_BASE, 0x240);
	if (!dsi_regs) {
		put_device(&bl->dev);
		return -ENOMEM;
	}
	cm_sgx = ioremap(CM_SGX_BASE, 0x50);
	if (!cm_sgx) {
		iounmap(dsi_regs);
		put_device(&bl->dev);
		return -ENOMEM;
	}
	gpu_clock_found = readl(cm_sgx + CM_SGX_CLKSEL) & 7;
	/* only while the GPU's clock is off; else it stays as it is and nothing is parked */
	if (!gpu_clock_good() && !(readl(cm_sgx + CM_SGX_FCLKEN) & BIT(1)))
		writel(SGX_CORE_D2, cm_sgx + CM_SGX_CLKSEL);
	pr_info("n9_aod: GPU clock source %u -> %u\n", gpu_clock_found, readl(cm_sgx + CM_SGX_CLKSEL) & 7);
	orig = dd->panel.funcs;
	mine = *orig;
	mine.disable = aod_disable;
	mine.unprepare = aod_unprepare;
	mine.prepare = aod_prepare;
	mine.enable = aod_enable;
	WRITE_ONCE(dd->panel.funcs, &mine);
	register_reboot_notifier(&aod_nb);
	put_device(&bl->dev);
	return 0;
}

static void __exit aod_exit(void)
{
	unregister_reboot_notifier(&aod_nb);
	WRITE_ONCE(dd->panel.funcs, orig);
	msleep(300);
	iounmap(cm_sgx);
	iounmap(dsi_regs);
}
module_init(aod_init);
module_exit(aod_exit);
MODULE_DESCRIPTION("Nokia N9: panel keeps the clock while the display engine sleeps");
MODULE_LICENSE("GPL");
