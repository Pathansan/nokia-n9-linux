#!/bin/sh
# type.sh TEXT: tap the text on the shell's keyboard, then enter
python3 - "$1" <<P
import sys,subprocess
K={}
for r,y,xs in (("qwertyuiop",636,(27,75,122,170,217,264,312,358,406,452)),("asdfghjkl",693,(44,92,142,191,240,289,337,386,436)),("zxcvbnm",751,(97,144,191,241,289,335,382)),(". ",809,(379,240))):
    for c,x in zip(r,xs): K[c]=(x,y)
a=[]
for c in sys.argv[1]: a+=["tap",*map(str,K[c]),"sleep","0.1"]
subprocess.run(["python3","/root/qa/touch.py",*a,"tap","440","809"])
P
