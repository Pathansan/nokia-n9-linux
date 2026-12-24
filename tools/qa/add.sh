# add.sh PKG...: Store installs through the helper, with the cable's internet
export http_proxy=http://192.168.42.2:3128 https_proxy=http://192.168.42.2:3128 XDG_RUNTIME_DIR=/run/user/0
for p in "$@"; do t=$(cut -d. -f1 /proc/uptime); /usr/libexec/cheip/cheip-helper linux add $p; r=$?; echo "$p rc=$r $(( $(cut -d. -f1 /proc/uptime) - t ))s $(apk info -e $p)"; done
