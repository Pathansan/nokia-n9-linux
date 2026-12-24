#!/bin/bash
# give the phone's USB link the address 192.168.42.2 when it lacks one
for d in /sys/class/net/*; do i=${d##*/}; [ "$(basename "$(readlink $d/device/driver 2>/dev/null)")" = cdc_ether ] || continue
 ip -4 -br a show $i | grep -q 192.168.42.2/ || nmcli dev modify $i ipv4.method manual ipv4.addresses 192.168.42.2/24 >/dev/null 2>&1; done
