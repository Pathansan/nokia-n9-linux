// SPDX-License-Identifier: GPL-2.0-only
/*
 * Focus motor (AD5836 voice coil driver) of the rear camera of the Nokia N9.
 *
 * The chip shares the supply and the external clock of the camera sensor, so
 * it only answers while the camera is streaming. Register layout as used by
 * Nokia's GPL ad58xx driver. One attribute, "position": 0 (lens at rest,
 * far) to 1023.
 */
#include <linux/i2c.h>
#include <linux/module.h>

#define REG_INFO	0x00
#define REG_POS_MSB	0x03
#define REG_POS_LSB	0x04
#define REG_CTRL_LSB	0x06
#define CTRL_MOVE	BIT(0)
#define POS_MAX		1023

static ssize_t position_show(struct device *dev, struct device_attribute *attr,
			     char *buf)
{
	struct i2c_client *client = to_i2c_client(dev);
	int msb = i2c_smbus_read_byte_data(client, REG_POS_MSB);
	int lsb = i2c_smbus_read_byte_data(client, REG_POS_LSB);

	if (msb < 0 || lsb < 0)
		return -ENODEV;

	return sysfs_emit(buf, "%d\n", (msb & 3) << 8 | lsb);
}

static ssize_t position_store(struct device *dev, struct device_attribute *attr,
			      const char *buf, size_t count)
{
	struct i2c_client *client = to_i2c_client(dev);
	unsigned int pos;
	int ret;

	ret = kstrtouint(buf, 0, &pos);
	if (ret)
		return ret;
	if (pos > POS_MAX)
		return -EINVAL;

	ret = i2c_smbus_write_byte_data(client, REG_POS_LSB, pos & 0xff);
	if (!ret)
		ret = i2c_smbus_write_byte_data(client, REG_POS_MSB, pos >> 8);
	if (!ret)
		ret = i2c_smbus_write_byte_data(client, REG_CTRL_LSB, CTRL_MOVE);

	return ret ? ret : count;
}
static DEVICE_ATTR_RW(position);

static struct attribute *n9_lens_attrs[] = {
	&dev_attr_position.attr,
	NULL
};
ATTRIBUTE_GROUPS(n9_lens);

static int n9_lens_probe(struct i2c_client *client)
{
	/* Nothing to ask the chip here: it has no power yet. */
	return 0;
}

static const struct i2c_device_id n9_lens_id[] = {
	{ "n9-lens" },
	{ }
};
MODULE_DEVICE_TABLE(i2c, n9_lens_id);

static struct i2c_driver n9_lens_driver = {
	.driver = {
		.name = "n9-lens",
		.dev_groups = n9_lens_groups,
	},
	.probe = n9_lens_probe,
	.id_table = n9_lens_id,
};
module_i2c_driver(n9_lens_driver);

MODULE_DESCRIPTION("Nokia N9 rear camera focus motor");
MODULE_LICENSE("GPL");
