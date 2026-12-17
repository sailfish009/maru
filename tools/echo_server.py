#!/usr/bin/env python3
"""오프라인 소켓 검증용 에코 서버 (단일 연결, ECHO: 접두)."""
import socket, sys, threading
PORT=int(sys.argv[1]) if len(sys.argv)>1 else 9999
s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
s.bind(("127.0.0.1",PORT)); s.listen(8); s.settimeout(60)
sys.stderr.write("echo listening %d\n"%PORT); sys.stderr.flush()
def h(c):
    try:
        d=c.recv(256)
        if d: c.sendall(b"ECHO:"+d)
    except Exception: pass
    c.close()
try:
    while True:
        c,_=s.accept(); threading.Thread(target=h,args=(c,),daemon=True).start()
except Exception: pass
