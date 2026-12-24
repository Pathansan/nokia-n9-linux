# ab2.sh secs "freqs" cyc|no
IF=wlan0; W="wpa_cli -i wlan0"
kill -STOP $(cat /run/n9-wifi-watch.pid); trap '$W set_network 0 freq_list "" >/dev/null; $W set_network 0 scan_freq "" >/dev/null; kill -CONT $(cat /run/n9-wifi-watch.pid); $W enable_network 0 >/dev/null' EXIT
$W set_network 0 freq_list "$2" >/dev/null; $W set_network 0 scan_freq "$2" >/dev/null
R=""; END=$(( $(cut -d. -f1 /proc/uptime) + $1 ))
while [ $(cut -d. -f1 /proc/uptime) -lt $END ]; do
 $W disconnect >/dev/null; usleep 300000
 [ "$3" = cyc ] && { ip link set $IF down; sleep 1; ip link set $IF up; iw dev $IF set power_save off; usleep 300000; $W disconnect >/dev/null; }
 $W bss_flush 0 >/dev/null; dmesg -c >/dev/null; $W select_network 0 >/dev/null
 i=0; while [ $i -lt 40 ]; do l=$(dmesg | grep -E 'timed out|wlan0: authenticated' | head -1); [ -n "$l" ] && break; usleep 200000; i=$((i+1)); done
 case "$l" in *timed*) R="$R FAIL";; *authenticated*) R="$R ok$(dmesg | grep -c 'send auth')";; *) R="$R none";; esac
done; echo "[$2 $3]:$R"
