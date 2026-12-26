# real shell: standby (power key event) -> clock rests -> double tap at a random moment -> awake? N rounds
import os,sys,time,random,struct,subprocess,glob
P='/sys/module/n9_aod/parameters/'; F='/run/cheip-screen-off'; rd=lambda p:open(p).read().strip()
BL=glob.glob('/sys/class/backlight/*/')[0]
key=next(('/dev/input/'+os.path.basename(os.path.dirname(os.path.dirname(n)))) for n in glob.glob('/sys/class/input/event*/device/name') if 'pwr' in rd(n).lower() or 'power' in rd(n).lower())
KFD=os.open(key,os.O_RDWR)
def power():
    for v in(1,0):
        os.write(KFD,struct.pack('<iiHHi',0,0,1,116,v)+struct.pack('<iiHHi',0,0,0,0,0)); time.sleep(.08)
def until(f,t):
    t0=time.time()
    while time.time()-t0<t:
        if f(): return int((time.time()-t0)*1000)
        time.sleep(.01)
    return None
sys.argv,N=['x','sleep','0'],int(sys.argv[1]); exec(open('/root/qa/touch.py').read().replace('sys.exit(__doc__)','pass'))
held=lambda: rd(P+'held')=='Y'
ok=0; c0=(rd(P+'fallback_count'),rd(P+'retry_count'),rd(P+'no_sleep_count'))
print('start: flag',os.path.exists(F),'held',held(),'bright',rd(BL+'brightness'),'key',key)
for i in range(N):
    if not os.path.exists(F): power()
    a=until(held,6); time.sleep(random.uniform(0,1.2)) 
    h=held(); tap(240,420); time.sleep(.15); tap(240,420)
    u=until(lambda: not held(),2); w=until(lambda: not os.path.exists(F),3); time.sleep(.6)
    s=rd(P+'state'); b=rd(BL+'actual_brightness'); good=a is not None and u is not None and w is not None and 'power b4 (0)' in s and rd('/sys/class/drm/card0-DSI-1/dpms')=='On'
    ok+=good; print(i,'OK' if good else 'BAD','rest after',a,'held',h,'link back',u,'awake',w,'bright',b,s if not good else '',flush=True)
    time.sleep(.5)
power(); print('back in standby, rest after',until(held,6),'| good',ok,'of',N,'| fallback/retry/no-sleep',c0,'->',(rd(P+'fallback_count'),rd(P+'retry_count'),rd(P+'no_sleep_count')))
