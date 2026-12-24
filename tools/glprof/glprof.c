/* LD_PRELOAD frame profiler for EGL/GLES2 programs (Cheip shell on the N9).
 * One line per frame in $GLPROF_OUT: start_ms gap draw_ms swap_ms draws fbo clears texnew texkb finish_ms
 * gap = idle time between the previous swap's end and this frame's first GL call. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef void *(*dlsym_t)(void *, const char *);
static dlsym_t real_dlsym;
static double ms(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec*1e3+t.tv_nsec/1e6; }
static double first,lastend,fin,up; static int draws,fbo,clears,texn,progs; static long texb,vb; static FILE *out;
#define MARK() do{ if(!first) first=ms(); }while(0)
static void *(*r_getproc)(const char*);
static unsigned (*r_swap)(void*,void*), (*r_swapd)(void*,void*,int*,int);
static void (*r_da)(unsigned,int,int),(*r_de)(unsigned,int,unsigned,const void*),(*r_bf)(unsigned,unsigned),(*r_cl)(unsigned),(*r_fi)(void),(*r_up)(unsigned);
static void (*r_ti)(unsigned,int,int,int,int,int,unsigned,unsigned,const void*),(*r_ts)(unsigned,int,int,int,int,int,unsigned,unsigned,const void*),(*r_bd)(unsigned,long,const void*,unsigned);
/* live switches, re-read every frame from /tmp/glprof.mode: "lo hi flags" = run only draws lo..hi-1;
 * flags 128/256: first draw with a flat colour / bare copy program, 2048/4096: that with a lod bias / a tint, 512: its texture unfiltered, 1024: print its state, 8: no blending for the first draw, 4: list every render target of the frame [fbo:size @draws before], 1: no blending, 2: finish + print the time of every draw (once) */
static int lo=0,hi=1<<30,flags=0,dn=0,curfbo=0,curtex=0,curprog=0; static void (*r_en)(unsigned),(*r_bt)(unsigned,unsigned),(*r_rp)(int,int,int,int,unsigned,unsigned,void*),(*r_vp)(int,int,int,int); static int vpw,vph;
static struct { int w,h,mip,f; } texi[4096];
static void mode(void){ FILE*f=fopen("/tmp/glprof.mode","r"); lo=0;hi=1<<30;flags=0; if(f){ if(fscanf(f,"%d %d %d",&lo,&hi,&flags)<1) lo=0; fclose(f);} dn=0; }
static int skip(void){ int i=dn++; return i<lo||i>=hi; }
static void *gp(const char*n);
static void h_en(unsigned c){ if(c==0x0BE2&&(flags&1)) return; r_en(c); }
static void h_bt(unsigned t,unsigned x){ curtex=x; r_bt(t,x); }
static void h_vp(int x,int y,int w,int h){ vpw=w; vph=h; if(flags&4) fprintf(stderr," [%d:%dx%d @%d]",curfbo,w,h,draws); r_vp(x,y,w,h); }
static void (*r_gm)(unsigned); static void h_gm(unsigned t){ if(curtex<4096) texi[curtex].mip=1; r_gm(t); }
static void report(const char*k,int c,double a){ char px[4]; r_rp(0,0,1,1,0x1908,0x1401,px); fprintf(stderr,"D %d %s n=%d prog %d fbo %d vp %dx%d tex %d (%dx%d mip%d f%x) %.1f ms\n",dn-1,k,c,curprog,curfbo,vpw,vph,curtex,curtex<4096?texi[curtex].w:0,curtex<4096?texi[curtex].h:0,curtex<4096?texi[curtex].mip:0,curtex<4096?texi[curtex].f:0,ms()-a); }
/* the first draw through a minimal program: what the fill itself costs on this surface */
static unsigned mk(int k){ static unsigned (*cs)(unsigned),(*cp)(void); static void (*co)(unsigned),(*at)(unsigned,unsigned),(*ba)(unsigned,unsigned,const char*),(*li)(unsigned),(*ss)(unsigned,int,const char*const*,const int*),(*gpi)(unsigned,unsigned,int*); cs=gp("glCreateShader");cp=gp("glCreateProgram");co=gp("glCompileShader");at=gp("glAttachShader");ba=gp("glBindAttribLocation");li=gp("glLinkProgram");ss=gp("glShaderSource");gpi=gp("glGetProgramiv");
 const char*v="attribute vec2 vertex;varying highp vec2 t;void main(){t=vertex/vec2(480.,854.);gl_Position=vec4(2.*t.x-1.,1.-2.*t.y,0.,1.);}";
 const char*f=k==2?"precision lowp float;varying highp vec2 t;uniform lowp sampler2D tex;void main(){gl_FragColor=texture2D(tex,t,-0.5);}":k==3?"precision lowp float;varying highp vec2 t;uniform vec4 frag[16];uniform lowp sampler2D tex;void main(){lowp vec4 k=frag[6]+vec4(1.);gl_FragColor=texture2D(tex,t)*k;}":k?"precision lowp float;varying highp vec2 t;uniform lowp sampler2D tex;void main(){gl_FragColor=texture2D(tex,t);}":"precision lowp float;varying highp vec2 t;void main(){gl_FragColor=vec4(.2,.3,.5,1.);}";
 unsigned a=cs(0x8B31),b=cs(0x8B30),p=cp(); ss(a,1,&v,0);co(a);ss(b,1,&f,0);co(b);at(p,a);at(p,b);ba(p,0,"vertex");li(p); int ok=0; gpi(p,0x8B82,&ok); fprintf(stderr,"probe program %d ok %d\n",p,ok); return p; }
static void first_pre(int c){ static void (*tp)(unsigned,unsigned,int),(*gt)(unsigned,unsigned,int*),(*gi)(unsigned,int*); static unsigned char (*ie)(unsigned); if(!tp){ tp=gp("glTexParameteri"); gt=gp("glGetTexParameteriv"); gi=gp("glGetIntegerv"); ie=gp("glIsEnabled"); }
 if(flags&1024){ int a=0,b=0,w=0,sc[4]={0}; gt(0xDE1,0x2801,&a);gt(0xDE1,0x2800,&b);gt(0xDE1,0x2802,&w);gi(0x0C10,sc); fprintf(stderr,"first: n %d prog %d fbo %d tex %d (%dx%d mip%d f%x) min %x mag %x wrap %x blend %d scissor %d [%d %d %d %d] stencil %d depth %d vp %dx%d\n",c,curprog,curfbo,curtex,texi[curtex&4095].w,texi[curtex&4095].h,texi[curtex&4095].mip,texi[curtex&4095].f,a,b,w,ie(0x0BE2),ie(0x0C11),sc[0],sc[1],sc[2],sc[3],ie(0x0B90),ie(0x0B71),vpw,vph); }
 static int nf; int want=!!(flags&512); if(want!=nf){ nf=want; tp(0xDE1,0x2801,want?0x2600:0x2601); tp(0xDE1,0x2800,want?0x2600:0x2601); }
 static unsigned pr[4]; int k=(flags&128)?0:(flags&256)?1:(flags&2048)?2:(flags&4096)?3:-1; if(k>=0){ if(!pr[k]) pr[k]=mk(k); r_up(pr[k]); } }
static void h_da(unsigned m,int f,int c){ MARK(); draws++; if(skip()) return; double a=ms(); int one=dn==1; if(one) first_pre(c); if((flags&8)&&draws==1){ static void(*d)(unsigned); if(!d) d=dlsym(RTLD_NEXT,"glDisable"); if(!d&&r_getproc) d=(void*)r_getproc("glDisable"); if(d) d(0x0BE2); r_da(m,f,c); r_en(0x0BE2); } else r_da(m,f,c); if(one&&(flags&6528)) r_up(curprog); if(flags&2) report("arr",c,a); }
static void h_de(unsigned m,int c,unsigned t,const void*p){ MARK(); draws++; if(skip()) return; double a=ms(); r_de(m,c,t,p); if(flags&2) report("elt",c,a); }
static void h_bf(unsigned t,unsigned f){ MARK(); fbo++; curfbo=f; r_bf(t,f); }
static void h_cl(unsigned m){ MARK(); clears++; static void(*dis)(unsigned),(*enb)(unsigned); if(!dis){dis=gp("glDisable");enb=gp("glEnable");} if(flags&64) dis(0x0C11); r_cl((flags&32)?m|0x100:m); if(flags&64) enb(0x0C11); }
static void h_up(unsigned p){ progs++; curprog=p; r_up(p); }
static void h_fi(void){ double a=ms(); r_fi(); fin+=ms()-a; }
static void h_ti(unsigned t,int l,int i,int w,int h,int b,unsigned f,unsigned ty,const void*p){ MARK(); double a=ms(); texn++; if(l==0&&curtex<4096){ texi[curtex].w=w; texi[curtex].h=h; texi[curtex].f=f; } if(p) texb+=(long)w*h*(f==0x1909||f==0x1906?1:4); r_ti(t,l,i,w,h,b,f,ty,p); up+=ms()-a; }
static void h_ts(unsigned t,int l,int x,int y,int w,int h,unsigned f,unsigned ty,const void*p){ MARK(); double a=ms(); texb+=(long)w*h*(f==0x1909||f==0x1906?1:4); r_ts(t,l,x,y,w,h,f,ty,p); up+=ms()-a; }
static void h_bd(unsigned t,long s,const void*p,unsigned u){ MARK(); vb+=s; r_bd(t,s,p,u); }
static void done(double a){ double b=ms(); if(!out){ const char*o=getenv("GLPROF_OUT"); out=fopen(o?o:"/tmp/glprof.txt","w"); if(!out) return; }
 if(!first) first=a;
 fprintf(out,"%.1f gap %.1f draw %.1f swap %.1f n %d fbo %d clr %d prog %d tex %d texkb %ld up %.1f vbkb %ld fin %.1f\n",first,lastend?first-lastend:0,a-first,b-a,draws,fbo,clears,progs,texn,texb/1024,up,vb/1024,fin); fflush(out);
 if(flags&4) fprintf(stderr,"\nV n%d ",draws); if(flags&2){ remove("/tmp/glprof.mode"); fprintf(stderr,"D end\n"); } mode(); first=0; lastend=b; fin=up=0; draws=fbo=clears=texn=progs=0; texb=vb=0; }
static void *gp(const char*n){ void*p=dlsym(RTLD_NEXT,n); return p?p:(r_getproc?r_getproc(n):0); }
static void pre(void){ static int once; static void(*disc)(unsigned,int,const unsigned*),(*gi)(unsigned,int*); static const unsigned char*(*gs)(unsigned);
 if(!once){ once=1; disc=gp("glDiscardFramebufferEXT"); gi=gp("glGetIntegerv"); gs=gp("glGetString"); int v[8]={0}; unsigned q[8]={0x80A9,0x80A8,0x0D56,0x0D57,0x0D52,0x0D55,0x0D33}; if(gi) for(int i=0;i<7;i++) gi(q[i],v+i); fprintf(stderr,"GL samples %d buffers %d depth %d stencil %d red %d alpha %d maxtex %d disc %p\n%s\n",v[0],v[1],v[2],v[3],v[4],v[5],v[6],(void*)disc,gs?(const char*)gs(0x1F03):""); }
 if((flags&16)&&disc){ unsigned a[2]={0x1801,0x1802}; disc(0x8D40,2,a); } }
static unsigned h_swap(void*d,void*s){ pre(); double a=ms(); unsigned r=r_swap(d,s); done(a); return r; }
static unsigned h_swapd(void*d,void*s,int*q,int n){ double a=ms(); unsigned r=r_swapd(d,s,q,n); done(a); return r; }
static void (*r_xswap)(void*,unsigned long);
static void h_xswap(void*d,unsigned long w){ double a=ms(); r_xswap(d,w); done(a); }
static void *h_getproc(const char*n);
/* $GLPROF_SH/{vs,fs}.glsl replace femtovg's main shaders (the #define header and filters.glsl stay) */
static void (*r_ss)(unsigned,int,const char*const*,const int*); static void (*r_gs)(unsigned,unsigned,int*); 
static char *slurp(const char*n){ const char*d=getenv("GLPROF_SH"); if(!d) return 0; char b[300]; snprintf(b,300,"%s/%s",d,n); FILE*f=fopen(b,"r"); if(!f) return 0; char*s=calloc(1,400000); fread(s,1,399999,f); fclose(f); return s; }
static void h_ss(unsigned sh,int n,const char*const*src,const int*len){
 static char *vs,*fs; static int init; if(!init){ init=1; vs=slurp("vs.glsl"); fs=slurp("fs.glsl"); }
 char *all=calloc(1,400000),*q=all; for(int i=0;i<n;i++){ size_t l=(len&&len[i]>=0)?(size_t)len[i]:strlen(src[i]); memcpy(q,src[i],l); q+=l; }
 char *m; const char *body=0,*tail="";
 if(fs&&(m=strstr(all,"precision highp float;"))&&!strstr(all,"attribute vec2")&&strstr(all,"SELECT_SHADER")){ body=fs; char*t=strstr(m,"gl_FragColor = result;"); if(t&&(t=strchr(t,'}'))) tail=t+1; }
 else if(vs&&(m=strstr(all,"uniform vec2 viewSize;"))) body=vs;
 if(body){ char *o=calloc(1,800000); snprintf(o,800000,"%.*s%s\n%s",(int)(m-all),all,body,tail); const char*c=o; r_ss(sh,1,&c,0); free(o);} else r_ss(sh,n,src,len); free(all); }
static void *(*r_dlopen)(const char*,int);
void *dlopen(const char*n,int f){ if(!r_dlopen) r_dlopen=(void*(*)(const char*,int))dlvsym(RTLD_NEXT,"dlopen","GLIBC_2.34"); if(n&&getenv("GLPROF_EGL")&&strstr(n,"libGLX")) return 0; if(n&&getenv("GLPROF_EGL")&&!strncmp(n,"libGL.so",8)) return 0; return r_dlopen(n,f); }
static void *wrap(const char*n,void*p){ if(!p||!n) return p;
#define W(N,R,H) if(!strcmp(n,N)){ R=p; return H; }
 W("eglGetProcAddress",r_getproc,h_getproc) W("eglSwapBuffers",r_swap,h_swap)
 W("glEnable",r_en,h_en) W("glBindTexture",r_bt,h_bt) W("glViewport",r_vp,h_vp) W("glGenerateMipmap",r_gm,h_gm) if(!strcmp(n,"glReadPixels")) r_rp=p;
 W("glShaderSource",r_ss,h_ss)
 W("glXGetProcAddress",r_getproc,h_getproc) W("glXGetProcAddressARB",r_getproc,h_getproc) W("glXSwapBuffers",r_xswap,h_xswap)
 W("eglSwapBuffersWithDamageKHR",r_swapd,h_swapd) W("eglSwapBuffersWithDamageEXT",r_swapd,h_swapd)
 W("glDrawArrays",r_da,h_da) W("glDrawElements",r_de,h_de) W("glBindFramebuffer",r_bf,h_bf) W("glClear",r_cl,h_cl) W("glFinish",r_fi,h_fi)
 W("glTexImage2D",r_ti,h_ti) W("glTexSubImage2D",r_ts,h_ts) W("glBufferData",r_bd,h_bd) W("glUseProgram",r_up,h_up)
 return p; }
static void *h_getproc(const char*n){ return wrap(n,r_getproc(n)); }
void *dlsym(void*h,const char*n){ if(!real_dlsym){ real_dlsym=(dlsym_t)dlvsym(RTLD_NEXT,"dlsym","GLIBC_2.4"); if(!real_dlsym) real_dlsym=(dlsym_t)dlvsym(RTLD_NEXT,"dlsym","GLIBC_2.34"); }
 void*p=real_dlsym(h,n);
 if(n&&(!strncmp(n,"egl",3)||!strncmp(n,"gl",2))){ Dl_info i; if(dladdr(__builtin_return_address(0),&i)&&i.dli_fname&&strstr(i.dli_fname,".so")) return p; return wrap(n,p); }
 return p; }
