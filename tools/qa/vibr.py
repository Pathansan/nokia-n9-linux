import fcntl,os,struct,time,subprocess
def regs(l):
    out={}
    for n,a in (("0-0049",(1,2,0x3a,0x45,0x46)),("0-004a",(0xee,0xef,0xf0,0xf8,0xf9))):
        for ln in open("/sys/kernel/debug/regmap/%s/registers"%n):
            k,v=ln.split(":"); 
            if int(k,16) in a: out[n[-2:]+":"+k.strip()]=v.strip()
    print(l,out)
vf=os.open("/dev/input/event3",os.O_RDWR)
eff=bytearray(struct.pack("HhHHHHH",0x50,-1,0,0,0,1500,0)+b"\0\0"+struct.pack("HH",0xffff,0xffff)); eff+=b"\0"*(44-len(eff))
regs("idle")
fcntl.ioctl(vf,0x402c4580,eff); id=struct.unpack("h",eff[2:4])[0]
print("id",id,os.write(vf,struct.pack("llHHi",0,0,0x15,id,1))); time.sleep(.3); regs("on")
