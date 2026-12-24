import fcntl,os,struct,time,select,subprocess,array,math
# vibration, seen by the accelerometer
acc=os.open("/dev/input/event1",os.O_RDONLY|os.O_NONBLOCK)
def spread(sec):
    v={0:[],1:[],2:[]};t=time.time()
    while time.time()-t<sec:
        if select.select([acc],[],[],0.05)[0]:
            d=os.read(acc,1600)
            for i in range(0,len(d),16):
                ty,c,x=struct.unpack("HHi",d[i+8:i+16])
                if ty==3 and c in v: v[c].append(x)
    return {k:(len(a),max(a)-min(a) if a else 0) for k,a in v.items()}
print("still",spread(0.7))
vf=os.open("/dev/input/event3",os.O_RDWR)
eff=struct.pack("HhHHHHHHH",0x50,-1,0,0,0,400,0,0,0)
eff=bytearray(struct.pack("Hh H HH HH",0x50,-1,0,0,0,600,0)+b"\0\0"+struct.pack("HH",0x9000,0x9000)); eff+=b"\0"*(44-len(eff))
try:
    fcntl.ioctl(vf,0x402c4580,eff); id=struct.unpack("h",eff[2:4])[0]
    os.write(vf,struct.pack("llHHi",0,0,0x15,id,1)); print("vibrating",spread(0.6))
    os.write(vf,struct.pack("llHHi",0,0,0x15,id,0))
except Exception as e: print("vib",e)
# speaker heard by the microphone: 0.7 s quiet 1 kHz
r=48000;a=array.array("h",(int(6000*math.sin(2*math.pi*1000*i/r)) for i in range(int(r*0.7))));open("/tmp/t.raw","wb").write(a.tobytes())
rec=subprocess.Popen("pw-record --rate 48000 --channels 1 --format s16 /tmp/r.wav",shell=True,stderr=subprocess.DEVNULL)
time.sleep(1.3)
subprocess.run("pw-play --raw --rate 48000 --channels 1 --format s16 /tmp/t.raw",shell=True); time.sleep(.5)
subprocess.run(["killall","-INT","pw-record"]); rec.wait()
s=array.array("h",open("/tmp/r.wav","rb").read()[44:][:2*48000*6//2*2//2*2])
def lvl(x,f=1000):
    c=sum(v*math.cos(2*math.pi*f*i/r) for i,v in enumerate(x));q=sum(v*math.sin(2*math.pi*f*i/r) for i,v in enumerate(x));return 2*math.hypot(c,q)/len(x)
for k in range(0,len(s)-4800,9600): print("%.1fs 1k=%.0f rms=%.0f"%(k/r,lvl(s[k:k+4800]),math.sqrt(sum(v*v for v in s[k:k+4800])/4800)))
# flashlight LED, a blink
p="/sys/class/leds/as3645a:flash/brightness"
open(p,"w").write("1");time.sleep(.2);print("torch on",open(p).read().strip());open(p,"w").write("0");print("off",open(p).read().strip())
