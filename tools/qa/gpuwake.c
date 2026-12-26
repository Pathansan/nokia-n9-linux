/* wakes the GPU every MS ms, N times: a small off-screen drawing with an upload */
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
#include <gbm.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
int main(int c,char**v){
 int n=atoi(v[1]),ms=atoi(v[2]); const char*dev=c>3?v[3]:"/dev/dri/card0"; int fd=open(dev,O_RDWR|O_CLOEXEC); struct gbm_device*g=gbm_create_device(fd);
 EGLDisplay d=eglGetDisplay((EGLNativeDisplayType)g); EGLint a,b; if(!eglInitialize(d,&a,&b)){printf("init %x\n",eglGetError());return 1;}
 printf("EGL %d.%d %s\n",a,b,eglQueryString(d,EGL_VENDOR)); eglBindAPI(EGL_OPENGL_ES_API);
 EGLint ca[]={EGL_SURFACE_TYPE,EGL_WINDOW_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,EGL_RED_SIZE,8,EGL_NONE}; EGLConfig cf[64]; EGLint nc=0; eglChooseConfig(d,ca,cf,64,&nc); if(!nc){puts("no config");return 1;}
 EGLint xa[]={EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE}; EGLContext x=eglCreateContext(d,cf[0],0,xa);
 if(!eglMakeCurrent(d,0,0,x)){printf("surfaceless current %x\n",eglGetError()); return 1;}
 printf("%s\n",glGetString(GL_RENDERER)); GLuint t[2],f; glGenTextures(2,t); static unsigned char px[128*128*4];
 for(int i=0;i<2;i++){glBindTexture(GL_TEXTURE_2D,t[i]);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA,128,128,0,GL_RGBA,GL_UNSIGNED_BYTE,px);}
 glGenFramebuffers(1,&f); glBindFramebuffer(GL_FRAMEBUFFER,f); glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,t[0],0); printf("fb %x\n",glCheckFramebufferStatus(GL_FRAMEBUFFER)); fflush(stdout);
 int bad=0; for(int i=0;i<n;i++){ unsigned char o[4]={0}; glClearColor((i&7)/7.f,0,1,1); glClear(GL_COLOR_BUFFER_BIT); glReadPixels(3,3,1,1,GL_RGBA,GL_UNSIGNED_BYTE,o); if(o[2]!=255||abs(o[0]-(i&7)*255/7)>2)bad++; if(i%20==19){printf("%d bad %d err %x\n",i+1,bad,glGetError());fflush(stdout);} usleep(ms*1000);} return bad!=0;}
