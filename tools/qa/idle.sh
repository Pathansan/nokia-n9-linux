#!/bin/sh
# standby: screen off, then what still runs in 25 s
cat /sys/class/backlight/*/bl_power /sys/class/backlight/*/actual_brightness | tr '\n' ' '; echo
snap(){ for p in /proc/[0-9]*; do read -r l < $p/stat 2>/dev/null || continue; r=${l##*) }; set -- $r; c=$(cat $p/comm 2>/dev/null); echo "${p#/proc/} $(( ${12}+${13} )) $(awk '/ctxt/{s+=$2}END{print s}' $p/status 2>/dev/null) $c"; done; }
snap > /tmp/s1; cp /proc/stat /tmp/st1; cat /proc/interrupts > /tmp/i1
sleep 25
snap > /tmp/s2; cat /proc/interrupts > /tmp/i2
awk 'NR==FNR{a[$1]=$2;b[$1]=$3;next} ($1 in a)&&($2-a[$1]>0||$3-b[$1]>12){print $2-a[$1]" ticks", $3-b[$1]" wakes", $4}' /tmp/s1 /tmp/s2 | sort -rn | head -14
head -1 /tmp/st1; head -1 /proc/stat
awk 'NR==FNR{a[$1]=$2;next} $2-a[$1]>20{print $2-a[$1],$0}' /tmp/i1 /tmp/i2 | sort -rn | head -8
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
for s in /sys/devices/system/cpu/cpu0/cpuidle/state*; do echo "$(cat $s/name) $(cat $s/usage) $(cat $s/time) dis=$(cat $s/disable)"; done
