import ctypes as C,time
f=C.CDLL("libfontconfig.so.1",mode=C.RTLD_GLOBAL)
g=C.CDLL(None)
for n in("FcNameParse","FcFontSort","FcFontMatch","FcPatternFormat","FcNameUnparse"):
    for h in (f,g): getattr(h,n).restype=C.c_void_p
f.FcInit(); out=[]
L="th ta te ka hy he el ru uk am km my si bn gu pa ml kn lo ne sw fr de it es pl ro cs hu fi".split()
for r in range(3):
    t=time.time(); o=[]
    for l in L:
        for fam in ("Helvetica Neue,Arial,sans-serif","serif","monospace","Noto Sans"):
            p=C.c_void_p(f.FcNameParse((fam+":lang="+l).encode()))
            g.FcConfigSubstitute(None,p,0); f.FcDefaultSubstitute(p); x=C.c_int()
            m=C.c_void_p(g.FcFontMatch(None,p,C.byref(x))); o.append(C.string_at(f.FcPatternFormat(m,b"%{file}|%{=unparse}")))
            s=g.FcFontSort(None,p,1,None,C.byref(x)); fs=C.cast(s,C.POINTER(C.c_int)); o.append(str(fs[0]).encode()); f.FcFontSetDestroy(C.c_void_p(s))
            f.FcPatternDestroy(m); f.FcPatternDestroy(p)
    out.append(o); print("round %d: %.0f ms"%(r,(time.time()-t)*1e3))
import hashlib; print([hashlib.md5(b"\n".join(o)).hexdigest()[:10] for o in out])
