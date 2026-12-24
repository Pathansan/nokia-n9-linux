import sys,json,socket
s=socket.socket(socket.AF_UNIX); s.connect("/run/user/0/cheip-pick.sock"); s.sendall((json.dumps({"play":sys.argv[1],"title":"Test clip"})+"\n").encode()); print(s.makefile().readline())
