cd /root/qa; G=/opt/sgx-cheip; L=$G/usr/lib/arm-linux-gnueabihf; export XDG_RUNTIME_DIR=/run/user/0 GST_PLUGIN_SYSTEM_PATH_1_0=$L/gstreamer-1.0 GST_REGISTRY_1_0=/var/cache/cheip-gst.bin GIO_MODULE_DIR=$L/gio/modules
time timeout 50 $G/lib/ld-linux-armhf.so.3 --library-path $L ./gt "$@" 2>&1 | tail -20
