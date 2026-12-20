# gpu/ - PowerVR SGX530 kernel driver

`pvrsgx/` is the openpvrsgx DRM driver (DDK 1.17.4948957, `GPL-2.0 OR MIT`)
taken from Maemo Leste's kernel fork (`maemo-leste/droid4-linux`,
branch `leste/maemo-6.18.y`), reduced to the one DDK version the N9's
SGX530 rev 1.2.5 uses. `patches/` are Leste's two driver tweaks (0055, 0057).
`tools/add-pvrsgx.sh <linux-src>` copies it into a kernel tree.

Also exports __vmalloc_node_range from mm/vmalloc.c (done by the script).
Needs CONFIG_PREEMPT_VOLUNTARY (or PREEMPT) and CONFIG_SGX_DRM=y.

Edits made here to build on Linux 6.6 (the fork targets 6.18):
- `pvr-drv.c`: dropped `.fop_flags = FOP_UNSIGNED_OFFSET` (6.6's `drm_open()`
  sets FMODE_UNSIGNED_OFFSET); `pvr_remove()` returns `int` (6.6 platform
  driver signature).
