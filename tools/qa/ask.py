import socket,json,time,sys
for u in sys.argv[1:]:
    t=time.time(); s=socket.socket(socket.AF_UNIX); s.settimeout(100); s.connect("/run/user/0/n9-video.sock"); s.sendall((json.dumps({"url":"https://www.youtube.com/watch?v="+u})+"\n").encode()); r=json.loads(s.makefile().readline()); print(round(time.time()-t,1), r.get("title"), r.get("error"), "itag=18" in r.get("stream",""),flush=True)
