import fcntl,os,struct,time,subprocess,array,math
vf=os.open("/dev/input/event3",os.O_RDWR)
eff=bytearray(struct.pack("HhHHHHH",0x50,-1,0,0,0,900,0)+b"\0\0"+struct.pack("HH",0xffff,0xffff)); eff+=b"\0"*(44-len(eff))
fcntl.ioctl(vf,0x402c4580,eff); id=struct.unpack("h",eff[2:4])[0]
rec=subprocess.Popen("pw-record --rate 48000 --channels 1 --format s16 /tmp/r.wav",shell=True,stderr=subprocess.DEVNULL)
time.sleep(2.2); os.write(vf,struct.pack("llHHi",0,0,0x15,id,1)); time.sleep(.3)
print(subprocess.getoutput("cat /proc/interrupts | grep -i -E 'vib' ; for r in 0x2a; do :; done"))
time.sleep(1.1)
subprocess.run(["killall","-INT","pw-record"]); rec.wait()
d=open("/tmp/r.wav","rb").read()[44:]; s=array.array("h",d[:len(d)//2*2]); r=48000
for k in range(48000,len(s)-9600,9600):
    x=s[k:k+9600]; m=sum(x)/len(x); y=[v-m for v in x]
    # simple low band
    b=0;e=0
    for v in y: b+=0.05*(v-b); e+=b*b
    print("%.1fs rms=%.0f low=%.0f"%(k/r,math.sqrt(sum(v*v for v in y)/len(y)),math.sqrt(e/len(y))))
