# stress.sh SECONDS: checked computation (hashes must match), clock, voltage and temperature
T=${1:-20}; cd /tmp; head -c 6000000 /dev/urandom > st.bin; want=$(sha256sum < st.bin); w2=$(gzip -1 -c st.bin | gunzip -c | md5sum)
end=$(($(cut -d. -f1 /proc/uptime)+T)); n=0; bad=0
while [ $(cut -d. -f1 /proc/uptime) -lt $end ]; do
 [ "$(sha256sum < st.bin)" = "$want" ] || bad=$((bad+1)); [ "$(gzip -1 -c st.bin | gunzip -c | md5sum)" = "$w2" ] || bad=$((bad+1)); n=$((n+1))
done
echo "rounds $n bad $bad  $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq) kHz  $(cat /sys/module/n9_cpuvolt/parameters/microvolts) uV  temp $(cat /sys/class/thermal/thermal_zone0/temp)"; rm -f st.bin
