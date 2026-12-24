import sys,struct,zlib
W,H=int(sys.argv[3]),int(sys.argv[4]); d=open(sys.argv[1],'rb').read(); b=bytearray(); c=lambda v:0 if v<0 else 255 if v>255 else int(v)
st=int(sys.argv[5]) if len(sys.argv)>5 else 1
Y=d[1::2]; s=sorted(Y[::97]); print('Y',s[0],s[len(s)//2],s[-1])
for y in range(0,H,st):
    b.append(0); r=d[y*W*2:(y+1)*W*2]
    for x in range(0,W*2-3,4*((st+1)//2)):
        u,y0,v,y1=r[x:x+4]; u-=128; v-=128
        for yy in ((y0,y1) if st==1 else (y0,)): b+=bytes((c(yy+1.4*v),c(yy-.34*u-.71*v),c(yy+1.77*u)))
w=(len(b)//len(range(0,H,st))-1)//3
ch=lambda t,d: struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
open(sys.argv[2],'wb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,len(range(0,H,st)),8,2,0,0,0))+ch(b'IDAT',zlib.compress(bytes(b)))+ch(b'IEND',b''))
