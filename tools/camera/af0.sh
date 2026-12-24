modprobe i2c-dev; L=/sys/class/leds/as3645a:flash; echo 1 > $L/brightness; G=120 bash /tmp/af.sh 2>&1 | tail -8; echo 0 > $L/brightness
