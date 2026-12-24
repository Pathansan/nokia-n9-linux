# vtest.sh FILE: play it, count the frames shown, CPU share
cd /root/qa; export XDG_RUNTIME_DIR=/run/user/0; ./wake.sh >/dev/null; python3 play.py http://127.0.0.1:8099/$1; sleep 4; n0=$(grep -c ^[0-9] /tmp/glprof.txt); t0=$(cut -d" " -f1 /proc/uptime); s0=$(head -1 /proc/stat)
sleep ${T:-10}; n1=$(grep -c ^[0-9] /tmp/glprof.txt); t1=$(cut -d" " -f1 /proc/uptime); s1=$(head -1 /proc/stat)
python3 -c "
a='$s0'.split()[1:];b='$s1'.split()[1:];d=[int(y)-int(x) for x,y in zip(a,b)]
print('$1 frames/s %.1f  cpu busy %.0f%%'%(($n1-$n0)/($t1-$t0),100*(1-d[3]/sum(d))))"
tail -${T:-10} /tmp/glprof.txt | tail -2
