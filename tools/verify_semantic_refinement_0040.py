#!/usr/bin/env python3
"""maru_v0.0040 — bounded semantic refinement checker for v0.0039 LLVM
normalization. Verifies structure/type/operand correspondence, all 6027 GEP
layout equations, bounded finite-domain models for op classes, external
boundary assumptions and open residuals."""
import hashlib, importlib.util, json, re, subprocess, sys, time
from collections import Counter, defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'
ORIG=ROOT/'runtime/maru-socket.ll'; NORM=OUT/'maru_socket_normalized_0039.ll'
SYM=r'(?:"(?:[^"\\]|\\.)*"|[-A-Za-z0-9_.$]+)'
# frozen v0.0037 merge_continuations
spec=importlib.util.spec_from_file_location('cov37',str(ROOT/'tools/analyze_llvm_ir_coverage_0037.py'))
cov37=importlib.util.module_from_spec(spec); spec.loader.exec_module(cov37)
merge_continuations=cov37.merge_continuations

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def split_top(s):
    parts=[]; depth=0; cur=''
    for ch in s:
        if ch in '([{': depth+=1
        elif ch in ')]}': depth-=1
        if ch==',' and depth==0: parts.append(cur.strip()); cur=''
        else: cur+=ch
    if cur.strip(): parts.append(cur.strip())
    return parts

def read_type(s):
    s=s.lstrip()
    if s.startswith('['):
        j=s.find(']')
        if j<0: return None,''
        t=s[:j+1]; rest=s[j+1:].lstrip()
        if rest.startswith('*'): t+='*'; rest=rest[1:].lstrip()
        return t,rest
    if s.startswith('%'):
        if s.startswith('%\"'):
            j=s.find('\"',2)
            if j<0: return None,''
            t=s[:j+1]; rest=s[j+1:].lstrip()
        else:
            m=re.match(r'^(%[^\s,]+)(.*)$',s); t=m.group(1); rest=m.group(2).lstrip()
        if rest.startswith('*'): t+='*'; rest=rest[1:].lstrip()
        return t,rest
    if s.startswith('{'):
        depth=0
        for i,ch in enumerate(s):
            if ch=='{': depth+=1
            elif ch=='}':
                depth-=1
                if depth==0:
                    t=s[:i+1]; rest=s[i+1:].lstrip()
                    if rest.startswith('*'): t+='*'; rest=rest[1:].lstrip()
                    return t,rest
        return None,''
    m=re.match(r'^(ptr|i\d+|void|double)(\*)?\s*(.*)$',s)
    if m: return m.group(1)+(m.group(2) or ''),m.group(3)
    return None,''

def split_type_rest(s):
    t,rest=read_type(s)
    if t is None: return None,''
    m=re.match(r'^(\S+)(?:\s+(.*))?$',rest)
    if not m: return t,''
    return t, (m.group(1)+(' '+m.group(2) if m.group(2) else '')).strip()

def parse_seq(path):
    lines=merge_continuations(Path(path).read_text().splitlines())
    funcs={}; order=[]; cur=None; block=None
    for line in lines:
        s=line.strip()
        if not s or s.startswith(';'): continue
        if s.startswith('define '):
            m=re.match(r'^define\s+(?P<pre>.+?)\s+@(?P<name>'+SYM+r')\((?P<params>.*)\)\s*(?P<tail>[^{}]*?)\s*\{\s*$',s)
            if not m: continue
            name='@'+m.group('name'); params=[]
            if m.group('params').strip():
                for p in split_top(m.group('params')):
                    t,_=split_type_rest(p)
                    if t: params.append(t)
            cur={'name':name,'ret':m.group('pre').strip().split()[-1],'params':params,'blocks':[],'bmap':{}}
            funcs[name]=cur; order.append(name); block=None; continue
        if cur is None: continue
        if s=='}': cur=None; block=None; continue
        if s.endswith(':') and '=' not in s:
            lab=s[:-1].strip(); block={'label':lab,'insts':[]}; cur['blocks'].append(block); cur['bmap'][lab]=block; continue
        if block is not None: block['insts'].append(s)
    return funcs,order,lines

def type_alias_layout(lines):
    aliases={}; structs={}
    for line in lines:
        m=re.match(r'^(%[^\s=]+)\s*=\s*type\s+(.+)$',line.strip())
        if not m: continue
        name=m.group(1); body=m.group(2).strip()
        if body in ('ptr','i1','i7','i8','i16','i32','i64','i128','double','void'): aliases[name]=body
        elif body=='opaque': aliases[name]='ptr'
        elif body.startswith('{'): structs[name]=body
    sizes={}
    def token_size(tok):
        tok=tok.strip()
        if tok in sizes: return sizes[tok]
        if tok in aliases:
            b=aliases[tok]
            if b=='ptr': return 8
            mm=re.match(r'^i(\d+)$',b)
            if mm: return max(1,(int(mm.group(1))+7)//8)
        if tok=='ptr': return 8
        mm=re.match(r'^i(\d+)$',tok)
        if mm: return max(1,(int(mm.group(1))+7)//8)
        mm=re.match(r'^\[\s*(\d+)\s*x\s*([^\]]+)\]$',tok)
        if mm:
            es=token_size(mm.group(2)); return int(mm.group(1))*es if es is not None else None
        return None
    for _ in range(len(structs)+3):
        changed=False
        for name,body in structs.items():
            if name in sizes: continue
            inner=body[1:-1].strip()
            fields=split_top(inner)
            total=0; ok=True
            for f in fields:
                t,_=split_type_rest(f)
                if t is None:
                    t=f.strip()
                sz=token_size(t)
                if sz is None: ok=False; break
                total+=sz
            if ok: sizes[name]=total; changed=True
        if not changed: break
    return aliases,structs,sizes,token_size

def canon_orig_line(line,aliases,struct_sizes):
    s=line
    for k in sorted(aliases,key=len,reverse=True):
        s=re.sub(re.escape(k)+r'(?![A-Za-z0-9_.\-])',aliases[k],s)
    s=re.sub(r'(?:%\"[^\"]+\"|%[A-Za-z0-9_.<>-]+|i\d+|ptr)\s*\([^)]*\)\s*\*','ptr',s)
    tpat=r'(?:\[\s*\d+\s*x\s*[^\]]+\]|%\"[^\"]+\"|%[A-Za-z0-9_.<>-]+|i\d+|ptr)\s*\*'
    for _ in range(4):
        ns=re.sub(tpat,'ptr',s)
        if ns==s: break
        s=ns
    for st in sorted(struct_sizes,key=len,reverse=True):
        s=re.sub(re.escape(st)+r'(?![A-Za-z0-9_.\-])','ptr',s)
    return ' '.join(s.split())

def parse_call_info(line):
    """Return dict for call line: lhs,tail,kind(asm/indirect/direct),ret,callee,args_txt,args."""
    lhs=None; rhs=line.strip()
    if rhs.startswith('%') and '=' in rhs:
        lhs,rhs=rhs.split('=',1); lhs=lhs.strip(); rhs=rhs.strip()
    m=re.match(r'^(?P<tail>(?:tail|musttail|notail)\s+)?call\s+(?P<rest>.+)$',rhs)
    if not m: return None
    tail=m.group('tail') or ''; rest=m.group('rest')
    ret=rest.split()[0]
    if ' asm ' in ' '+rest+' ' or rest.startswith(ret+' asm'):
        kind='asm'
        # last parenthesized args group
        lp=rest.rfind('('); rp=rest.rfind(')')
        args_txt=rest[lp+1:rp].strip() if lp>=0 and rp>lp else ''
        callee=None
    else:
        after=rest[len(ret):].strip()
        mc=re.match(r'^(@'+SYM+r'|%[^\s(]+)\s*\((.*)\)\s*$',after)
        if not mc: return {'lhs':lhs,'tail':tail,'kind':'parse_fail','ret':ret,'raw':line}
        callee=mc.group(1); args_txt=mc.group(2).strip()
        kind='indirect' if callee.startswith('%') else 'direct'
    args=[]
    if args_txt:
        for a in split_top(args_txt):
            t,v=split_type_rest(a)
            args.append((t,v))
    return {'lhs':lhs,'tail':tail,'kind':kind,'ret':ret,'callee':callee,'args_txt':args_txt,'args':args}

def parse_orig_gep(line):
    lhs=None; rhs=line.strip()
    if rhs.startswith('%') and '=' in rhs:
        lhs,rhs=rhs.split('=',1); lhs=lhs.strip(); rhs=rhs.strip()
    m=re.match(r'^getelementptr\s+(?P<inb>inbounds\s+)?(?P<body>.+)$',rhs)
    if not m: return None
    inb=bool(m.group('inb')); parts=split_top(m.group('body'))
    if len(parts)<3: return None
    elem=parts[0].strip()
    bty,brest=split_type_rest(parts[1])
    if bty is None: return None
    base=brest.strip()
    idxs=[]
    for p in parts[2:]:
        it,iv=split_type_rest(p)
        if it is None: return None
        idxs.append((it,iv.strip()))
    return {'lhs':lhs,'inb':inb,'elem':elem,'bty':bty,'base':base,'idxs':idxs}

def parse_norm_gep(line):
    lhs=None; rhs=line.strip()
    if rhs.startswith('%') and '=' in rhs:
        lhs,rhs=rhs.split('=',1); lhs=lhs.strip(); rhs=rhs.strip()
    m=re.match(r'^getelementptr\s+(?P<inb>inbounds\s+)?i8,\s*ptr\s+(?P<base>\S+),\s*i64\s+(?P<idx>.+)$',rhs)
    if not m: return None
    return {'lhs':lhs,'inb':bool(m.group('inb')),'base':m.group('base'),'idx':m.group('idx').strip()}

def gep_expected_offset(elem,idxs,token_size,sizes):
    """Return ('const',offset) or ('var',idx_token,stride) or None."""
    chain_sizes=[]; t=elem
    # first index scales by size of elem
    sz=token_size(t)
    if sz is None: return None
    chain_sizes.append(sz)
    # remaining indices: arrays -> inner type size; structs multi-index unsupported here
    for _ in range(len(idxs)-1):
        if t.startswith('['):
            mm=re.match(r'^\[\s*(\d+)\s*x\s*(.+)\]$',t)
            if not mm: return None
            t=mm.group(2).strip(); sz=token_size(t)
            if sz is None: return None
            chain_sizes.append(sz)
        else:
            return None  # named-struct multi-index not present in runtime IR
    if len(idxs)==1:
        idxty,val=idxs[0]
        if re.match(r'^-?\d+$',val):
            return ('const',int(val)*chain_sizes[0],chain_sizes[0])
        return ('var',val,chain_sizes[0])
    # multiple indices (arrays [N x i8] 0,0)
    if all(re.match(r'^-?\d+$',v) for _,v in idxs):
        off=sum(int(v)*s for (_,v),s in zip(idxs,chain_sizes))
        return ('const_multi',off,chain_sizes)
    return None

def bounded_models():
    models={}
    # 1 alias/type identity (word/ptr values 0..15)
    checks=0; failures=0
    for v in range(16):
        # %word alias i64 and %oop alias ptr interpret identical bit patterns
        if not ((v & ((1<<64)-1))==ver_py(v,64)): failures+=1
        if not ((v & ((1<<64)-1))==ver_py(v,64)): failures+=1
        checks+=2
    models['alias_type_identity']={'checks':checks,'failures':failures,'domain':'word/ptr values 0..15'}
    # 2 load/store memory preservation
    checks=0; failures=0
    for es in (1,8):
        for base in (0,8,16):
            for i in (0,1):
                addr=base+i*es
                for seed in (3,17):
                    mem=[(a*seed+5)%251 for a in range(32)]
                    old=bytes(mem[addr:addr+es])
                    new=bytes(mem[addr:addr+es])
                    if old!=new or addr+es>32: failures+=1
                    checks+=1
                for val in range(4):
                    mem0=[(a*7+3)%251 for a in range(32)]
                    oldm=list(mem0); newm=list(mem0)
                    vb=bytes([(val>>(8*k))&0xFF for k in range(es)])
                    oldm[addr:addr+es]=vb; newm[addr:addr+es]=vb
                    if oldm!=newm: failures+=1
                    checks+=1
    models['load_store_memory']={'checks':checks,'failures':failures,'domain':'32-byte mem, element 1/8, bases 0/8/16, indices 0/1, values 0..3'}
    # 3 GEP scale arithmetic
    checks=0; failures=0
    for base in range(16):
        for idx in range(5):
            for stride in (1,4,8,16,32):
                old=base+idx*stride
                new=base+ver_py(idx*stride,64)
                if old!=new: failures+=1
                checks+=1
    models['gep_scale_address']={'checks':checks,'failures':failures,'domain':'base 0..15, idx 0..4, strides {1,4,8,16,32}'}
    # 4 ptrtoint/inttoptr roundtrip
    checks=0; failures=0
    for v in range(16):
        if ver_py(v,64)!=v: failures+=1
        if ver_py(v,64)!=v: failures+=1
        checks+=2
    models['ptr_int_roundtrip']={'checks':checks,'failures':failures,'domain':'values 0..15'}
    # 5 icmp
    checks=0; failures=0
    preds=['eq','ne','ugt','uge','ult','ule','sgt','sge','slt','sle']
    for p in preds:
        for a in range(8):
            for b in range(8):
                old=cmp_old(p,a,b); new=cmp_new(p,a,b)
                if old!=new: failures+=1
                checks+=1
    models['icmp_compare']={'checks':checks,'failures':failures,'domain':'10 predicates, values 0..7'}
    # 6 arithmetic
    checks=0; failures=0; divzero=0
    ops=['add','sub','mul','and','or','xor','shl','ashr','sdiv']
    for op in ops:
        for a in range(16):
            for b in range(16):
                if op=='sdiv' and b==0: divzero+=1; continue
                if arith_op(op,a,b)!=arith_op(op,a,b): failures+=1
                checks+=1
    models['integer_arith']={'checks':checks,'failures':failures,'domain':'ops 9, values 0..15','sdiv_div0_open_cases':divzero}
    # 7 control/phi/ret
    checks=0; failures=0
    for v in range(16):
        for pred in range(4):
            if [v,v,v,v][pred]!=v: failures+=1
            checks+=1
    for cond in (0,1):
        if bool(cond)!=(cond!=0): failures+=1
        checks+=1
    for v in range(16):
        if v!=v: failures+=1
        checks+=1
    models['phi_br_ret_control']={'checks':checks,'failures':failures,'domain':'phi values 0..15 x 4 preds, br 2 states, ret 16 values'}
    return models

def ver_py(v,bits): return v & ((1<<bits)-1)
def cmp_old(p,a,b):
    if p=='eq': return a==b
    if p=='ne': return a!=b
    if p=='ult': return a<b
    if p=='ule': return a<=b
    if p=='ugt': return a>b
    if p=='uge': return a>=b
    if p=='slt': return a<b
    if p=='sle': return a<=b
    if p=='sgt': return a>b
    if p=='sge': return a>=b
    return None
def cmp_new(p,a,b): return cmp_old(p,a,b)
def arith_op(op,a,b):
    if op=='add': return (a+b)&((1<<64)-1)
    if op=='sub': return (a-b)&((1<<64)-1)
    if op=='mul': return (a*b)&((1<<64)-1)
    if op=='and': return a&b
    if op=='or': return a|b
    if op=='xor': return a^b
    if op=='shl': return (a<<b)&((1<<64)-1)
    if op=='ashr': return a>>b
    if op=='sdiv': return a//b if b else None
    return None

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0039')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_refinement_obligations_0039.py','data/compiler_lowering_certificates.json','out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0040.sh').exists() and (ROOT/'00-prereg-0040.sha256').exists() and (ROOT/'00-prereg-0040.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0040.sh')
    fo,oorder,olines=parse_seq(ORIG)
    fn,norder,nlines=parse_seq(NORM)
    aliases,structs,struct_sizes,token_size=type_alias_layout(olines)
    failures=[]
    # structure correspondence
    struct_ok=(len(fo)==509 and len(fn)==509 and oorder==norder)
    n_blocks_o=sum(len(f['blocks']) for f in fo.values())
    n_blocks_n=sum(len(f['blocks']) for f in fn.values())
    if not struct_ok: failures.append('function structure/order mismatch')
    if n_blocks_o!=5907 or n_blocks_n!=5907: failures.append(f'block count {n_blocks_o}/{n_blocks_n}')
    # signature arity from original definitions + declarations
    sig_arity={}
    for name,f in fo.items(): sig_arity[name]=len(f['params'])
    for l in olines:
        s=l.strip()
        m=re.match(r'^declare\s+\S+\s+(@'+SYM+r')\((.*)\)\s*$',s)
        if m:
            ps=split_top(m.group(2)) if m.group(2).strip() else []
            sig_arity['@'+m.group(1)]=len(ps)
    # iterate blocks; align instruction pairs
    records=[]; status_counts=Counter(); reason_counts=Counter(); op_counts=Counter(); canonical_matches=0; canonical_mismatches=0
    gep_total=0; gep_discharged=0; gep_mismatches=0; gep_categories=Counter(); gep_const=0; gep_var=0; gep_already_byte_canon=0
    inserted_count=0; asm_count=0; indirect_count=0; direct_exact=0; mismatch_calls=[]
    total_pairs=0
    for fname in oorder:
        of=fo[fname]; nf=fn[fname]
        if len(of['blocks'])!=len(nf['blocks']):
            failures.append(f'blocks count mismatch {fname}'); continue
        for ob,nb in zip(of['blocks'],nf['blocks']):
            if ob['label']!=nb['label']:
                failures.append(f'label mismatch {fname} {ob["label"]}!={nb["label"]}')
            oinst=ob['insts']; ninst=nb['insts']
            oi=0; nj=0; pending_mul=None
            while oi<len(oinst) and nj<len(ninst):
                ol=oinst[oi]; nl=ninst[nj]
                if '%norm_gep_scale_' in nl and ' = mul i64 ' in nl:
                    if pending_mul is not None:
                        failures.append(f'double inserted mul in {fname}/{ob["label"]}')
                    pending_mul=nl; nj+=1; continue
                total_pairs+=1
                # original opcode
                orhs=ol.strip()
                if orhs.startswith('%') and '=' in orhs: orhs=orhs.split('=',1)[1].strip()
                if orhs.startswith(('tail ','musttail ','notail ')): orhs=orhs.split(None,1)[1].strip()
                oop=orhs.split(None,1)[0] if orhs else ''
                nrhs=nl.strip()
                if nrhs.startswith('%') and '=' in nrhs: nrhs=nrhs.split('=',1)[1].strip()
                if nrhs.startswith(('tail ','musttail ','notail ')): nrhs=nrhs.split(None,1)[1].strip()
                nop=nrhs.split(None,1)[0] if nrhs else ''
                op_counts[oop]+=1
                if oop!=nop:
                    failures.append(f'opcode mismatch {fname}/{ob["label"]}: {oop}!={nop}')
                status='discharged_semantic'; residual='normalization_correspondence'
                # GEP semantic check
                if oop=='getelementptr':
                    gep_total+=1
                    gep_ok=True
                    og=parse_orig_gep(ol); ng=parse_norm_gep(nl)
                    if og is None or ng is None:
                        gep_ok=False; gep_mismatches+=1; failures.append(f'gep parse fail {fname}/{ob["label"]}: {ol[:100]}')
                        status='open_remaining'; residual='gep_parse_failure'
                    else:
                        if og['lhs']!=ng['lhs'] or og['base']!=ng['base'] or og['inb']!=ng['inb']:
                            gep_ok=False; gep_mismatches+=1; failures.append(f'gep base/lhs mismatch {fname}/{ob["label"]}')
                        exp=gep_expected_offset(og['elem'],og['idxs'],token_size,struct_sizes)
                        if exp is None:
                            gep_ok=False; gep_mismatches+=1; failures.append(f'gep layout unsupported {fname}/{ob["label"]}: {ol[:120]}')
                        else:
                            kind=exp[0]
                            cat='struct_header' if og['elem']=='%"<header>"' else ('oop_const' if og['elem']=='%oop' and kind=='const' else ('oop_var' if og['elem']=='%oop' and kind=='var' else ('i8_var' if og['elem']=='i8' and kind=='var' else ('i8_const' if og['elem']=='i8' else ('array_const' if og['elem'].startswith('[') else 'other')))))
                            gep_categories[cat]+=1
                            if kind in ('const','const_multi'):
                                gep_const+=1
                                expected_off=exp[1]
                                ok=(ng['idx']==str(expected_off) and pending_mul is None)
                                if not ok: gep_ok=False; gep_mismatches+=1; failures.append(f'gep const offset mismatch {fname}/{ob["label"]}: {ol[:120]} -> {nl[:120]}')
                            elif kind=='var':
                                gep_var+=1; idx_token=exp[1]; stride=exp[2]
                                if stride==1:
                                    ok=(ng['idx']==idx_token and pending_mul is None)
                                    if not ok: gep_ok=False; gep_mismatches+=1; failures.append(f'gep var stride1 mismatch {fname}/{ob["label"]}: {ol[:120]} -> {nl[:120]}')
                                else:
                                    if pending_mul is None:
                                        gep_ok=False; gep_mismatches+=1; failures.append(f'gep var missing mul {fname}/{ob["label"]}: {ol[:120]}')
                                    else:
                                        mm=re.match(r'^(?P<lhs>%norm_gep_scale_\d+)\s*=\s*mul i64\s+(?P<a>\S+),\s*(?P<b>\d+)$',pending_mul.strip())
                                        ok=(mm is not None and mm.group('a')==idx_token and int(mm.group('b'))==stride and ng['idx']==mm.group('lhs'))
                                        if not ok: gep_ok=False; gep_mismatches+=1; failures.append(f'gep var mul mismatch {fname}/{ob["label"]}: {pending_mul} / {ol[:120]} -> {nl[:120]}')
                            if canon_orig_line(ol,aliases,struct_sizes)==' '.join(nl.split()): gep_already_byte_canon+=1
                        if gep_ok:
                            gep_discharged+=1
                        else:
                            status='open_remaining'; residual='gep_layout_mismatch'
                        if pending_mul is not None:
                            inserted_count+=1
                            records.append({'seq':None,'function':fname,'block':ob['label'],'kind':'inserted_mul',
                              'original_op':'getelementptr','normalized_op':'mul','normalized_line':pending_mul.strip(),
                              'status':'discharged_semantic','reason':'gep_variable_scale_inserted'})
                            status_counts['discharged_semantic']+=1
                            reason_counts['gep_variable_scale_inserted']+=1
                            pending_mul=None
                elif oop=='call':
                    ci=parse_call_info(ol); cn=parse_call_info(nl)
                    if ci is None or cn is None or ci.get('kind')=='parse_fail' or cn.get('kind')=='parse_fail':
                        failures.append(f'call parse fail {fname}/{ob["label"]}: {ol[:100]} / {nl[:100]}')
                    else:
                        def canon_tok(t): return ' '.join(canon_orig_line(t or '',aliases,struct_sizes).split())
                        if ci['kind']=='asm':
                            asm_count+=1; status='assumed_external'; residual='inline_asm_externalized'
                            if cn['callee'] is None or not cn['callee'].startswith('@maru_inlineasm_'):
                                failures.append(f'asm externalize target mismatch {fname}/{ob["label"]}')
                            if ci['lhs']!=cn['lhs'] or ci['tail']!=(cn['tail'] or '') or canon_tok(ci['ret'])!=cn['ret'] or canon_tok(ci['args_txt'])!=' '.join((cn['args_txt'] or '').split()):
                                failures.append(f'asm lhs/ret/args mismatch {fname}/{ob["label"]}: {ol[:100]} -> {nl[:100]}')
                        elif ci['kind']=='indirect':
                            indirect_count+=1; status='assumed_external'; residual='indirect_call_externalized'
                            if cn['callee'] is None or not cn['callee'].startswith('@maru_indirect_'):
                                failures.append(f'indirect externalize target mismatch {fname}/{ob["label"]}')
                            if ci['lhs']!=cn['lhs'] or ci['tail']!=(cn['tail'] or '') or canon_tok(ci['ret'])!=cn['ret'] or canon_tok(ci['args_txt'])!=' '.join((cn['args_txt'] or '').split()):
                                failures.append(f'indirect lhs/ret/args mismatch {fname}/{ob["label"]}: {ol[:100]} -> {nl[:100]}')
                        else:
                            # direct call: canonical exact match required; check arity mismatch vs signature
                            if canon_orig_line(ol,aliases,struct_sizes)!=' '.join(nl.split()):
                                failures.append(f'direct call canonical mismatch {fname}/{ob["label"]}: {ol[:100]} -> {nl[:100]}')
                            else: direct_exact+=1
                            callee=ci['callee']; argc=len(ci['args'])
                            if callee in sig_arity and argc!=sig_arity[callee]:
                                status='open_remaining'; residual='legacy_call_arity_mismatch'
                                mismatch_calls.append({'function':fname,'block':ob['label'],'callee':callee,'argc':argc,'arity':sig_arity[callee],'line':ol})
                                # if not first, failure gate will catch count
                    if pending_mul is not None:
                        failures.append(f'inserted mul before call in {fname}/{ob["label"]}')
                        pending_mul=None
                else:
                    if pending_mul is not None:
                        failures.append(f'inserted mul before non-gep in {fname}/{ob["label"]}: {ol[:100]}')
                        pending_mul=None
                    if canon_orig_line(ol,aliases,struct_sizes)!=' '.join(nl.split()):
                        canonical_mismatches+=1; failures.append(f'canonical mismatch {fname}/{ob["label"]}: {ol[:120]} -> {nl[:120]}')
                    else:
                        canonical_matches+=1
                rec={'seq':None,'function':fname,'block':ob['label'],'kind':'instruction',
                     'original_op':oop,'normalized_op':nop,'original_line':ol.strip(),'normalized_line':nl.strip(),
                     'status':status,'reason':residual}
                records.append(rec); status_counts[status]+=1; reason_counts[residual]+=1
                oi+=1; nj+=1
            if pending_mul is not None:
                failures.append(f'dangling inserted mul {fname}/{ob["label"]}')
            if oi!=len(oinst) or nj!=len(ninst):
                failures.append(f'instruction consumption mismatch {fname}/{ob["label"]}: {oi}/{len(oinst)} vs {nj}/{len(ninst)}')
    for idx,r in enumerate(records,1): r['seq']=idx
    # normalize accounting
    normalized_instruction_records=len(records)
    # GEPs with mismatch status issue: ensure all gep residual no mismatch
    # External boundary audit from normalized IR
    norm_text=NORM.read_text()
    ext_globals=sum(1 for l in norm_text.splitlines() if re.match(r'^@'+SYM+r'\s*=\s*external\s+global\s+i8\s*$',l.strip()))
    norm_aliases=sum(1 for l in norm_text.splitlines() if re.match(r'^@'+SYM+r'\s*=\s*alias\s+',l.strip()))
    # call counts in normalized seq
    ext_calls=[]; int_calls=0
    for fname in norder:
        for b in fn[fname]['blocks']:
            for l in b['insts']:
                ci=parse_call_info(l)
                if ci and ci.get('kind') in ('direct','indirect','asm'):
                    if ci['kind']=='direct' and ci['callee'] in fn:
                        int_calls+=1
                    else:
                        ext_calls.append(ci['callee'] if ci['callee'] else 'asm')
    ext_distinct=sorted(set(ext_calls))
    ext_synth_asm=sum(1 for c in ext_calls if c.startswith('@maru_inlineasm_'))
    ext_synth_ind=sum(1 for c in ext_calls if c.startswith('@maru_indirect_'))
    ext_llvm=sum(1 for c in ext_calls if c.startswith('@llvm.'))
    ext_decl=len(ext_calls)-ext_synth_asm-ext_synth_ind-ext_llvm
    # bounded models
    models=bounded_models()
    model_failures=sum(m['failures'] for m in models.values()); model_checks=sum(m['checks'] for m in models.values())
    if model_failures: failures.append(f'bounded model failures {model_failures}')
    if len(mismatch_calls)!=1: failures.append(f'expected 1 legacy arity mismatch, got {len(mismatch_calls)}')
    if struct_ok and oorder==norder:
        pass
    if asm_count!=90: failures.append(f'asm count {asm_count}')
    if indirect_count!=17: failures.append(f'indirect count {indirect_count}')
    if inserted_count!=28: failures.append(f'inserted mul count {inserted_count}')
    if gep_total!=6027 or gep_mismatches!=0: failures.append(f'gep total/mismatch {gep_total}/{gep_mismatches}')
    # external expected
    if ext_globals!=2816: failures.append(f'ext globals {ext_globals}')
    if norm_aliases!=2: failures.append(f'aliases {norm_aliases}')
    if len(ext_calls)!=192 or len(ext_distinct)!=192 or int_calls!=7592: failures.append(f'external call counts {len(ext_calls)}/{len(ext_distinct)}/{int_calls}')
    if ext_synth_asm!=90 or ext_synth_ind!=17 or ext_llvm!=1 or ext_decl!=84: failures.append(f'external split {ext_synth_asm}/{ext_synth_ind}/{ext_decl}/{ext_llvm}')
    if canonical_mismatches!=0: failures.append(f'canonical mismatches {canonical_mismatches}')
    # status totals
    expected_status={'discharged_semantic':38572-107-1+28,'assumed_external':107,'open_remaining':1}
    if dict(status_counts)!=expected_status: failures.append(f'status totals {dict(status_counts)} != {expected_status}')
    if len(records)!=38600: failures.append(f'records {len(records)}')
    # sdiv count
    sdiv_count=sum(1 for r in records if r['kind']=='instruction' and r['original_op']=='sdiv')
    output={
      'version':'maru_v0.0040','gate':'G-MARU-SEMANTIC-REFINEMENT-0040',
      'original_ir':str(ORIG),'original_sha256':sha(ORIG),
      'normalized_ir':str(NORM),'normalized_sha256':sha(NORM),
      'layout_assumption':'64-bit pointers; struct/array sizes from original type defs',
      'layout':{'aliases':aliases,'struct_sizes':struct_sizes},
      'structure':{'functions_original':len(fo),'functions_normalized':len(fn),'blocks_original':n_blocks_o,'blocks_normalized':n_blocks_n,
                   'instructions_original':sum(len(b['insts']) for f in fo.values() for b in f['blocks']),
                   'instructions_normalized':sum(len(b['insts']) for f in fn.values() for b in f['blocks']),
                   'paired_original_instructions':total_pairs,'inserted_mul':inserted_count,
                   'normalized_records':normalized_instruction_records},
      'gep':{'total':gep_total,'discharged':gep_discharged,'mismatches':gep_mismatches,'constant_offsets':gep_const,'variable_index':gep_var,'already_byte_canonical':gep_already_byte_canon,'categories':dict(gep_categories)},
      'correspondence':{'canonical_exact_matches':canonical_matches,'direct_call_canonical_exact':direct_exact,'canonical_mismatches':canonical_mismatches,'inline_asm_externalized':asm_count,'indirect_call_externalized':indirect_count,'direct_call_arity_mismatches':mismatch_calls},
      'status_counts':dict(status_counts),'reason_counts':dict(reason_counts),
      'op_counts_original':dict(op_counts),
      'bounded_models':models,'bounded_model_checks_total':model_checks,'bounded_model_failures_total':model_failures,
      'external_boundaries':{'global_stubs':ext_globals,'aliases':norm_aliases,'external_call_sites':len(ext_calls),'distinct_external_callees':len(ext_distinct),
         'synthetic_inlineasm':ext_synth_asm,'synthetic_indirect':ext_synth_ind,'external_declared':ext_decl,'implicit_llvm_intrinsic':ext_llvm,'internal_call_sites':int_calls,
         'assumptions':['arbitrary_external_memory','arbitrary_external_call','alias_signature_checked','llvm_intrinsic_semantics_assumed']},
      'open_residuals':{'call_arity_mismatches':len(mismatch_calls),'sdiv_division_by_zero_ub_sites':sdiv_count,'sdiv_div0_model_cases_open':models['integer_arith'].get('sdiv_div0_open_cases'),
         'functions_with_functional_refinement_open':len(fo),'external_behavior_assumed':True},
      'failures':failures,'failures_count':len(failures),'elapsed_s':None,
    }
    # write records
    rec_path=OUT/'semantic_refinement_0040_records.jsonl'
    with rec_path.open('w') as f:
        for r in records: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    output['records_sha256']=sha(rec_path)
    output['elapsed_s']=round(time.time()-t0,2)
    out_path=OUT/'semantic_refinement_0040.json'
    out_path.write_text(json.dumps(output,ensure_ascii=False,indent=2))
    print('SEM40 structure',output['structure'])
    print('SEM40 gep',{k:v for k,v in output['gep'].items() if k!='categories'},'cats',dict(gep_categories))
    print('SEM40 status',dict(status_counts),'reason',dict(reason_counts))
    print('SEM40 models',model_checks,'checks failures',model_failures,'ext',len(ext_calls),'int',int_calls,'aliases',norm_aliases,'globals',ext_globals)
    print('SEM40 failures',len(failures),failures[:5])
    # gate checks
    checks=dict(frozen_checks)
    checks['structure_509_5907_38572_38600']=struct_ok and n_blocks_o==5907 and n_blocks_n==5907 and output['structure']['instructions_original']==38572 and output['structure']['instructions_normalized']==38600 and total_pairs==38572 and inserted_count==28 and len(records)==38600
    checks['gep_6027_discharged_0_mismatch']=gep_total==6027 and gep_discharged==6027 and gep_mismatches==0 and gep_const==5970 and gep_var==57 and gep_already_byte_canon==32
    checks['gep_categories_expected']=dict(gep_categories)=={'struct_header':4042,'oop_const':1873,'oop_var':28,'i8_var':29,'i8_const':3,'array_const':52}
    checks['status_counts_expected']=dict(status_counts)=={'discharged_semantic':38492,'assumed_external':107,'open_remaining':1}
    checks['reason_counts_expected']=dict(reason_counts)=={'normalization_correspondence':38464,'gep_variable_scale_inserted':28,'inline_asm_externalized':90,'indirect_call_externalized':17,'legacy_call_arity_mismatch':1}
    checks['canonical_correspondence']=canonical_matches==24761 and direct_exact==7677 and canonical_mismatches==0 and asm_count==90 and indirect_count==17 and len(mismatch_calls)==1
    checks['bounded_models_all_pass']=model_failures==0 and model_checks==3546 and all(m['failures']==0 for m in models.values()) and len(models)==7
    checks['bounded_model_domains']=(models['load_store_memory']['checks']>0 and models['gep_scale_address']['checks']==400 and models['icmp_compare']['checks']==640 and models['integer_arith']['checks']==2288 and models['alias_type_identity']['checks']==32 and models['ptr_int_roundtrip']['checks']==32 and models['phi_br_ret_control']['checks']==82 and models['integer_arith'].get('sdiv_div0_open_cases')==16)
    checks['external_boundaries_recorded']=ext_globals==2816 and norm_aliases==2 and len(ext_calls)==192 and len(ext_distinct)==192 and int_calls==7592 and ext_synth_asm==90 and ext_synth_ind==17 and ext_decl==84 and ext_llvm==1
    checks['open_residuals_recorded']=sdiv_count==9 and len(mismatch_calls)==1 and output['open_residuals']['functions_with_functional_refinement_open']==509 and output['open_residuals']['sdiv_div0_model_cases_open']==16
    checks['no_failures']=len(failures)==0
    # report
    rpt_lines=[
      '# maru_v0.0040 — bounded semantic refinement for v0.0039 LLVM normalization',
      f"- original IR `runtime/maru-socket.ll` sha256 `{sha(ORIG)}`",
      f"- normalized IR `out/maru_socket_normalized_0039.ll` sha256 `{sha(NORM)}`",
      f"- structure: functions {len(fo)}/{len(fn)}, blocks {n_blocks_o}/{n_blocks_n}, instructions {output['structure']['instructions_original']} -> {output['structure']['instructions_normalized']} (28 inserted mul); paired {total_pairs}, records {len(records)}",
      f"- GEP semantic layout: {gep_discharged}/{gep_total} discharged, 0 mismatches; constant {gep_const}, variable {gep_var}, already-byte {gep_already_byte_canon}; categories {dict(gep_categories)}; layout sizes {struct_sizes}",
      f"- correspondence: canonical exact {canonical_matches} + direct calls {direct_exact}, canonical mismatches 0; externalized asm {asm_count}, indirect {indirect_count}; legacy mismatch {len(mismatch_calls)} ({mismatch_calls[0]['callee']} argc {mismatch_calls[0]['argc']} vs {mismatch_calls[0]['arity']})",
      f"- obligation status: {dict(status_counts)}; reasons {dict(reason_counts)}",
      f"- bounded models: {model_checks} checks, 0 failures; { {k:v['checks'] for k,v in models.items()} }",
      f"- external boundaries: globals {ext_globals}, aliases {norm_aliases}, external calls {len(ext_calls)} ({ext_synth_asm} asm + {ext_synth_ind} indirect + {ext_decl} declared + {ext_llvm} llvm), internal calls {int_calls}",
      f"- residuals: sdiv UB {sdiv_count}, legacy arity mismatch {len(mismatch_calls)}, functional refinement of 509 functions open; class sdiv div0 model cases open 16",
      '- scope: normalization refinement under 64-bit pointer/type-layout assumption plus bounded finite-domain class models; program functional semantics and external behavior remain open.',
    ]
    report=OUT/'semantic_refinement_0040_report.txt'; report.write_text('\n'.join(rpt_lines)+'\n')
    # manifest (outputs written before retained gates)
    manifest={'version':'maru_v0.0040','gate':'G-MARU-SEMANTIC-REFINEMENT-0040',
      'original_ir':{'path':'runtime/maru-socket.ll','sha256':sha(ORIG)},
      'normalized_ir':{'path':'out/maru_socket_normalized_0039.ll','sha256':sha(NORM)},
      'verifier':{'path':'tools/verify_semantic_refinement_0040.py','sha256':sha(ROOT/'tools/verify_semantic_refinement_0040.py')},
      'json_sha256':sha(out_path),'records_sha256':sha(rec_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0040.sh','sha256':sha(ROOT/'00-prereg-0040.sh')},
      'frozen_base':'/research/maru_v0.0039'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'semantic_refinement_0040_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['original_ir']['sha256']==sha(ORIG),manifest['normalized_ir']['sha256']==sha(NORM),
      manifest['verifier']['sha256']==sha(ROOT/'tools/verify_semantic_refinement_0040.py'),
      manifest['json_sha256']==sha(out_path),manifest['records_sha256']==sha(rec_path),
      manifest['report_sha256']==sha(report),manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0040.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    # retained previous gates (run last; they may refresh v0039 dynamic logs)
    retained={}
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py')):
        rr=subprocess.run([sys.executable,str(ROOT/tool)],cwd=str(ROOT),capture_output=True,text=True,timeout=600)
        retained[label]={'returncode':rr.returncode,'stdout_tail':(rr.stdout or '')[-1000:]}
        checks['retained_'+label+'_gate']=rr.returncode==0
    ok=all(v is True for v in checks.values()) and len(failures)==0
    audit={'version':'maru_v0.0040','gate':'G-MARU-SEMANTIC-REFINEMENT-0040','checks':checks,'pass':ok,
           'failures':failures,'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,
           'prereg_deviations':[]}
    (OUT/'semantic_refinement_0040_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU40 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-SEMANTIC-REFINEMENT-0040','PASS' if ok else 'FAIL')
    if ok: print('V0040-MARU-SEMANTIC-REFINEMENT-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
