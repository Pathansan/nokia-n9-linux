import fcntl,os,struct,time,subprocess,array,math
vf=os.open("/dev/input/event3",os.O_RDWR)
rec=subprocess.Popen("pw-record --rate 48000 --channels 1 --format s16 /tmp/r.wav",shell=True,stderr=subprocess.DEVNULL)
time.sleep(2)
for d,m in((0,0xffff),(0xc000,0xffff),(0,0x6000),(0xc000,0x6000)):
    eff=bytearray(struct.pack("HhHHHHH",0x50,-1,d,0,0,600,0)+b"\0\0"+struct.pack("HH",m,m)); eff+=b"\0"*(44-len(eff))
    fcntl.ioctl(vf,0x402c4580,eff); i=struct.unpack("h",eff[2:4])[0]
    os.write(vf,struct.pack("llHHi",0,0,0x15,i,1)); time.sleep(.9)
subprocess.run(["killall","-INT","pw-record"]); rec.wait()
dd=open("/tmp/r.wav","rb").read()[44:]; s=array.array("h",dd[:len(dd)//2*2])
print([round(math.sqrt(sum(v*v for v in s[k:k+14400])/14400)) for k in range(48000,len(s)-14400,14400)])
