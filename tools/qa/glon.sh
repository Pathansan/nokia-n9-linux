printf 'CHEIP_LDOPTS="--preload /root/qa/glprof.so"\nexport GLPROF_OUT=/tmp/glprof.txt\n' > /run/cheip-debug.env
sh /root/qa/shell-restart.sh; sleep 9; python3 /root/qa/gest.py; echo; python3 /root/qa/gest.py; echo "temp $(cat /sys/class/thermal/thermal_zone0/temp) $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq)"
