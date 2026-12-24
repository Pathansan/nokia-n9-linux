import ctypes as C,time
f=C.CDLL("libfontconfig.so.1")
for n in("FcNameParse","FcFontSort","FcFontMatch","FcInitLoadConfigAndFonts"): getattr(f,n).restype=C.c_void_p
t=time.time(); f.FcInit(); print("init %.2f"%(time.time()-t))
L="th ta te ka hy he el ru uk am km my si bn gu pa ml kn lo ne sw fr de it es pl ro cs hu fi".split()
a=b=0
for l in L:
    p=C.c_void_p(f.FcNameParse(("Helvetica Neue,Arial,sans-serif:lang="+l).encode()))
    t=time.time(); f.FcConfigSubstitute(None,p,0); f.FcDefaultSubstitute(p); a+=time.time()-t
    r=C.c_int(); t=time.time(); f.FcFontSort(None,p,1,None,C.byref(r)); b+=time.time()-t
print("per language: rules %.1f ms, sort %.1f ms"%(a/len(L)*1e3,b/len(L)*1e3))
