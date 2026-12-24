linux)
	# Store apps (Alpine): only the packages the Store lists (a root-owned
	# file), from the system's own repositories, never removing system parts.
	# Progress for the shell: apk's own "done/total" lines
	case "$3" in ''|-*|*[!a-z0-9._+-]*) exit 1 ;; esac
	grep -qxF -- "$3" /usr/share/cheip/linux-apps.list || exit 1
	P=/run/cheip-linux-$3
	case "$2" in
	add)
		: > $P.progress; chmod 644 $P.progress; : > $P.log
		# what a package needs but does not list
		X=""
		case "$3" in
			dialect) X="libspelling" ;;
			mpv|celluloid|pipeline) X="yt-dlp" ;;
		esac
		# the index is a day old at most
		[ -n "$(find /var/cache/apk /lib/apk/db -name 'APKINDEX*' -mtime -1 2>/dev/null | head -n 1)" ] || apk update >> $P.log 2>&1
		for try in 1 2 3; do
			# apk 3 writes "done/total install": the shell reads "done/total"
			nice -n 10 apk --wait 900 add --progress-fd 3 "$3" $X 3>&1 >> $P.log 2>&1 | while read -r l _; do echo "$l" > $P.progress; done
			apk info -e "$3" >/dev/null && { rm -f $P.progress; exit 0; }
			# no network: say so at once, not after three rounds of waiting
			grep -qE 'DNS|temporary error|network|Unable to connect' $P.log && ! ip route get 1.1.1.1 >/dev/null 2>&1 && break
			apk update >> $P.log 2>&1
			sleep 5
		done
		rm -f $P.progress
		exit 1 ;;
	del)
		# never take a part of the system along with it
		apk del -s "$3" 2>/dev/null | sed -n 's/^([0-9]*\/[0-9]*) Purging \([^ ]*\).*/\1/p' |
			grep -qE '^(alpine-base|openrc|busybox|musl|apk-tools|openssh|dropbear|wpa_supplicant|eudev|udev|dbus|perl|doas|cheip|linux-firmware|mesa|libinput|libdrm|wayland|alsa)' && exit 1
		apk del "$3" > $P.log 2>&1 ;;
	*) exit 1 ;;
	esac ;;
