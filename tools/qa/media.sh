# plugin registry, a test clip, tone heard by the phone's own microphone
export XDG_RUNTIME_DIR=/run/user/0
/root/qa/shell-restart.sh; sleep 1
cd /root/qa
[ -f clip.mp4 ] || ffmpeg -v error -y -f lavfi -i testsrc=s=480x270:r=25:d=6 -f lavfi -i sine=880:d=6 -c:v libx264 -preset ultrafast -pix_fmt yuv420p -c:a aac -shortest clip.mp4
[ -f tone.ogg ] || ffmpeg -v error -y -f lavfi -i sine=1000:d=3 -c:a libvorbis tone.ogg
wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.45
(timeout 4 pw-record --rate 16000 --channels 1 rec.wav &) ; sleep 1; pw-play tone.ogg; sleep 1
python3 - <<'P'
import wave,array,math
w=wave.open('/root/qa/rec.wav'); r=w.getframerate(); a=array.array('h',w.readframes(w.getnframes())); n=len(a)
def g(x,f):
    k=2*math.cos(2*math.pi*f/r); s1=s2=0
    for v in x: s0=v+k*s1-s2; s2=s1; s1=s0
    return math.sqrt(max(s1*s1+s2*s2-k*s1*s2,0))/len(x)*2
B=r//4
for i in range(0,n-B,B): print("%.2fs 1kHz %6.1f  700Hz %6.1f  1.7k %6.1f"%(i/r,g(a[i:i+B],1000),g(a[i:i+B],700),g(a[i:i+B],1700)))
P
ps -o pid,rss,args | grep "[s]gx-cheip/cheip"; tail -4 /var/log/cheip-shell.log
