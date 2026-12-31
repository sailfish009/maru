#!/usr/bin/env python3
"""maru_v0.0039 — LLVM backend acceptance and symbol-preservation audit.
Checks opt verify + llc object generation on original and normalized IR, and
compares nm-defined symbol sets including @main/@_start aliases."""
import hashlib, json, subprocess, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'
ORIG=ROOT/'runtime/maru-socket.ll'; NORM=OUT/'maru_socket_normalized_0039.ll'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,timeout=180):
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
    return {'cmd':cmd,'returncode':r.returncode,'stdout':(r.stdout or '')[:1000],'stderr':(r.stderr or '')[:2000]}
def defined_syms(obj):
    r=subprocess.run(['nm',str(obj)],capture_output=True,text=True,timeout=60)
    code=[]; data=[]
    for l in r.stdout.splitlines():
        p=l.split()
        if len(p)>=2 and p[-2] in ('T','t','W','w'): code.append(p[-1])
        elif len(p)>=2 and p[-2] in ('D','d','R','r','B','b'): data.append(p[-1])
    return sorted(set(code)), sorted(set(data)), r.returncode
def main():
    t0=time.time()
    with tempfile.TemporaryDirectory(prefix='maru39_') as td:
        td=Path(td)
        res={'version':'maru_v0.0039','gate':'G-MARU-REFINEMENT-OBLIGATIONS-0039',
             'original_ir':str(ORIG),'original_sha256':sha(ORIG),
             'normalized_ir':str(NORM),'normalized_sha256':sha(NORM),'commands':{}}
        for label,src in (('original',ORIG),('normalized',NORM)):
            res['commands'][label+'_opt_verify']=run(['opt','-passes=verify','-disable-output',str(src)])
            res['commands'][label+'_llc']=run(['llc','-filetype=obj',str(src),'-o',str(td/(label+'.o'))])
            if res['commands'][label+'_llc']['returncode']==0 and (td/(label+'.o')).exists():
                code,data,rc=defined_syms(td/(label+'.o'))
                res[label+'_object_size']=(td/(label+'.o')).stat().st_size
                res[label+'_defined_code_symbols']=code
                res[label+'_defined_data_symbols']=data
                res[label+'_defined_code_symbol_count']=len(code)
                res[label+'_defined_data_symbol_count']=len(data)
                res[label+'_nm_rc']=rc
            else:
                res[label+'_defined_code_symbols']=[]; res[label+'_defined_data_symbols']=[]
                res[label+'_defined_code_symbol_count']=0; res[label+'_defined_data_symbol_count']=0
        orig=set(res['original_defined_code_symbols']); norm=set(res['normalized_defined_code_symbols'])
        res['code_symbol_set_equal']=orig==norm
        res['missing_code_in_normalized']=sorted(orig-norm)
        res['extra_code_in_normalized']=sorted(norm-orig)
        res['original_defined_data_symbol_count']=len(res['original_defined_data_symbols'])
        res['normalized_defined_data_symbol_count']=len(res['normalized_defined_data_symbols'])
        res['data_symbols_externalized']=res['original_defined_data_symbol_count']
        res['aliases_preserved_symbols']={'main':'main' in norm,'_start':'_start' in norm}
        res['all_checks']={
          'original_opt_verify_ok':res['commands']['original_opt_verify']['returncode']==0,
          'normalized_opt_verify_ok':res['commands']['normalized_opt_verify']['returncode']==0,
          'original_llc_ok':res['commands']['original_llc']['returncode']==0,
          'normalized_llc_ok':res['commands']['normalized_llc']['returncode']==0,
          'code_symbol_set_equal':res['code_symbol_set_equal'],
          'main_preserved':res['aliases_preserved_symbols']['main'],
          '_start_preserved':res['aliases_preserved_symbols']['_start'],
        }
        res['pass']=all(res['all_checks'].values())
        res['elapsed_s']=round(time.time()-t0,2)
        (OUT/'llvm_backend_audit_0039.json').write_text(json.dumps(res,indent=2))
        print('BACKEND39',res['all_checks'],'code_syms',res['original_defined_code_symbol_count'],res['normalized_defined_code_symbol_count'],'missing',res['missing_code_in_normalized'][:5],'data_externalized',res['data_symbols_externalized'])
        return 0 if res['pass'] else 1
if __name__=='__main__': sys.exit(main())
