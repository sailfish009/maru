#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
import hashlib,subprocess,os
R='/research'; V=R+'/maru_v0.0073'; exe=V+'/runtime/maru-media'
checks=[]
def chk(n,ok,d=''):
 checks.append((n,bool(ok))); print(('PASS ' if ok else 'FAIL ')+n+' :: '+str(d))
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
try:
 r=subprocess.run(['ldd',exe],capture_output=True,text=True)
 ok=os.access(exe,os.X_OK) and 'libc.so.6' in r.stdout and 'libm.so.6' in r.stdout
 chk('hosted_runtime_glibc_linked',ok,sha(exe)[:16]+' dynamic')
except Exception as e: chk('hosted_runtime_glibc_linked',False,repr(e))
try:
 out=subprocess.run(['timeout','60',exe,V+'/tests/video_control_test.l'],capture_output=True,text=True).stdout
 open(V+'/out_video_control.txt','w').write(out)
 chk('video_test_runs', 'OPEN|1' in out and 'CLOSE|0' in out, out.strip().replace('\n',' / '))
except Exception as e: chk('video_test_runs',False,repr(e))
try:
 ok=('META|frames=10|w=16|h=16|ch=1|' in out and
     'COPY0|256|b0=0|b255=254|blk0=0|blk255=254|' in out and
     'COPY9|256|b0=0|' in out and 'RAW|2560' in out)
 chk('video_open_copy_metadata_control',ok,'frames=10 16x16 gray copy/byte/raw')
except Exception as e: chk('video_open_copy_metadata_control',False,repr(e))
try:
 raw='/tmp/maru_video_gray16x16_10f.raw'; oracle=R+'/build/media_ir_0001/testdata/decoded_gray16x16.raw'
 ok=sha(raw)==sha(oracle)=='1fa7cff27a28f0d0b2ff29a479dcc09946b5d7c82e1cb357e58d036f8f9704b6' and os.path.getsize(raw)==2560
 chk('decoded_gray_raw_matches_oracle_exactly',ok,sha(raw))
except Exception as e: chk('decoded_gray_raw_matches_oracle_exactly',False,repr(e))
try:
 src=open(V+'/src/maru/source/evaluator/media_kernels_0910.l').read()
 low=open(V+'/README.md').read()
 ok=all(f'(mb-video-{n}' in src for n in ['open','frames','copy','checksum','write-raw','close']) and 'mb-video' in low
 chk('lisp_video_control_api_present',ok,'open/frames/copy/checksum/write-raw/close')
except Exception as e: chk('lisp_video_control_api_present',False,repr(e))
try:
 # confirm source-level require is embedded in generated LL module
 ll=open(V+'/runtime/maru-media','rb').read()
 ok=b'mb-video-open' in ll and b'mb-video-close' in ll
 chk('compiled_runtime_contains_video_api',ok,'video symbols embedded')
except Exception as e: chk('compiled_runtime_contains_video_api',False,repr(e))
n=sum(1 for _,o in checks if o); print(f'checks {n} / {len(checks)}')
print('G-MARU-V0073-VIDEO PASS' if n==len(checks) else 'G-MARU-V0073-VIDEO FAIL')
raise SystemExit(0 if n==len(checks) else 1)
PY
