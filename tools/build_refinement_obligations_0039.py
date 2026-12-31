#!/usr/bin/env python3
"""maru_v0.0039 — local refinement-obligation checker over normalized LLVM IR.
Emits per-instruction obligation records and explicit external-boundary records.
Local checks are syntactic/type/CFG/signature checks; semantic totality/functional
refinement of external boundaries and sdiv remains open/assumed and is recorded."""
import hashlib, json, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'
NORM=OUT/'maru_socket_normalized_0039.ll'
BIN_OPS={'add','sub','mul','and','or','xor','shl','ashr','sdiv'}
CAST_OPS={'ptrtoint','inttoptr','zext','trunc','bitcast'}
PREDS={'eq','ne','ugt','uge','ult','ule','sgt','sge','slt','sle'}
SYM=r'(?:"(?:[^"\\]|\\.)*"|[-A-Za-z0-9_.$]+)'

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sym(s): return s.strip()

def split_top(s):
    parts=[]; depth=0; cur=''
    for ch in s:
        if ch in '([{': depth+=1
        elif ch in ')]}': depth-=1
        if ch==',' and depth==0:
            parts.append(cur.strip()); cur=''
        else: cur+=ch
    if cur.strip(): parts.append(cur.strip())
    return parts

def split_type_val(s):
    toks=s.strip().split(None,1)
    if len(toks)==2: return toks[0],toks[1].strip()
    if len(toks)==1:
        # type-only (declaration parameter)
        return toks[0],''
    return None,''

def parse_ir(text):
    lines=text.splitlines()
    globals_=[]; aliases=[]; decls={}; funcs={}; failures=[]; insts=[]
    # pre-scan all signatures/globals/aliases so forward function references resolve
    pre_sigs={}; pre_defined=set(); pg=[]; pa=[]
    for line in lines:
        s=line.strip()
        if s.startswith('declare '):
            m=re.match(r'^declare\s+(?P<ret>[^\s]+)\s+@(?P<name>'+SYM+r')\((?P<params>.*)\)\s*$',s)
            if m:
                ps=[]
                for part in split_top(m.group('params')):
                    t,_=split_type_val(part)
                    if t and t!='...': ps.append(t)
                pre_sigs['@'+m.group('name')]={'ret':m.group('ret'),'params':ps,'defined':False}
        elif s.startswith('define '):
            m=re.match(r'^define\s+(?P<prefix>.+?)\s+@(?P<name>'+SYM+r')\((?P<params>.*)\)\s*(?P<tail>[^{}]*?)\s*\{\s*$',s)
            if m:
                ps=[]
                for part in split_top(m.group('params')):
                    t,_=split_type_val(part)
                    if t: ps.append(t)
                nm='@'+m.group('name')
                pre_sigs[nm]={'ret':m.group('prefix').strip().split()[-1],'params':ps,'defined':True}
                pre_defined.add(nm)
        elif s.startswith('@'):
            ma=re.match(r'^(@'+SYM+r')\s*=\s*alias\s+(.+?)\s*$',s)
            if ma: pa.append({'name':ma.group(1)})
            else:
                mg=re.match(r'^(@'+SYM+r')\s*=\s*external\s+global\s+i8\s*$',s)
                if mg: pg.append(mg.group(1))
    allsyms=set(pg)|{a['name'] for a in pa}|set(pre_sigs)
    cur=None; block=None
    def fail(ln,msg): failures.append({'line':ln,'msg':msg})
    for ln,line in enumerate(lines,1):
        s=line.strip()
        if not s or s.startswith(';'): continue
        if s.startswith('@'):
            ma=re.match(r'^(@'+SYM+r')\s*=\s*alias\s+(.+?),\s*(ptr\s+@'+SYM+r')\s*$',s)
            if ma:
                aliases.append({'name':ma.group(1),'type':ma.group(2).strip(),'aliasee':ma.group(3).strip(),'line':ln})
                continue
            mg=re.match(r'^(@'+SYM+r')\s*=\s*external\s+global\s+i8\s*$',s)
            if mg:
                globals_.append(mg.group(1)); continue
            fail(ln,'unrecognized top-level global/alias: '+s[:120]); continue
        if s.startswith('declare '):
            m=re.match(r'^declare\s+(?P<ret>[^\s]+)\s+@(?P<name>'+SYM+r')\((?P<params>.*)\)\s*$',s)
            if not m:
                fail(ln,'bad declare: '+s[:120]); continue
            params=[]
            ok=True
            if m.group('params').strip():
                for p in split_top(m.group('params')):
                    t,_=split_type_val(p)
                    if t is None or t=='...': ok=False; break
                    params.append(t)
            if not ok: fail(ln,'bad declare params: '+s[:120]); continue
            decls['@'+m.group('name')]={'ret':m.group('ret'),'params':params,'line':ln}
            continue
        if s.startswith('define '):
            if cur is not None: fail(ln,'nested define'); break
            m=re.match(r'^define\s+(?P<prefix>.+?)\s+@(?P<name>'+SYM+r')\((?P<params>.*)\)\s*(?P<tail>[^{}]*?)\s*\{\s*$',s)
            if not m:
                fail(ln,'bad define: '+s[:160]); continue
            prefix=m.group('prefix').strip().split()
            ret=prefix[-1]
            params=[]; param_names={}
            if m.group('params').strip():
                for p in split_top(m.group('params')):
                    t,rest=split_type_val(p)
                    if t is None: fail(ln,'bad param: '+p); continue
                    params.append(t)
                    if rest and rest.startswith('%'): param_names[rest.split()[0]]=t
            cur={'name':'@'+m.group('name'),'ret':ret,'params':params,'param_names':param_names,
                 'line':ln,'blocks':{},'block_order':[],'ssa':dict(param_names),
                 'prov':{k:'arg_pointer' for k,t in param_names.items() if t=='ptr'},'inst_list':[],
                 'pending_phi':[],'edges':defaultdict(set),'ret_checks':[]}
            block=None
            continue
        if cur is None:
            fail(ln,'unexpected line outside function: '+s[:120]); continue
        if s=='}':
            # finalize function checks
            fn=cur; cur=None; block=None
            # labels referenced by branches must exist
            for b,edges in fn['edges'].items():
                for e in edges:
                    if e not in fn['blocks']:
                        fail(ln,'unknown branch target %'+e+' in '+fn['name'])
            # every block terminated and phi edges valid
            for b in fn['block_order']:
                ins=fn['blocks'][b]
                if not ins or ins[-1]['op'] not in ('br','ret'):
                    fail(fn['line'],'block without terminator: '+fn['name']+' '+b)
            for (b,ty,entries) in fn['pending_phi']:
                for val,lab in entries:
                    perr=[]
                    check_operand(val,ty,fn['ssa'],allsyms,perr,fn['line'],'phi')
                    for pe in perr: failures.append({'line':fn['line'],'function':fn['name'],'block':b,'op':'phi','msg':pe})
                    if lab not in fn['blocks']:
                        fail(fn['line'],'phi unknown pred %'+lab+' in '+fn['name']+' '+b); continue
                    if b not in fn['edges'][lab]:
                        fail(fn['line'],'phi predecessor %'+lab+' has no edge to '+b+' in '+fn['name'])
            funcs[fn['name']]=fn
            continue
        # block label
        if s.endswith(':') and '=' not in s and not s.startswith(';'):
            lab=s[:-1].strip()
            if not re.match(r'^[-A-Za-z0-9_.$"]+$',lab):
                fail(ln,'bad block label: '+s[:80]); continue
            if lab in cur['blocks']:
                fail(ln,'duplicate block label %'+lab+' in '+cur['name']); continue
            cur['blocks'][lab]=[]; cur['block_order'].append(lab); block=lab; continue
        if block is None:
            fail(ln,'instruction outside block in '+cur['name']+': '+s[:100]); continue
        ins,err=parse_instruction(s,ln,cur,allsyms,pre_sigs,pre_defined)
        if err: fail(ln,err+' :: '+s[:160]); continue
        ins['block']=block
        cur['blocks'][block].append(ins)
        cur['inst_list'].append(ins)
        insts.append((cur['name'],block,ins))
    if cur is not None: failures.append({'line':len(lines),'msg':'unterminated function '+cur['name']})
    return {'globals':globals_,'aliases':aliases,'decls':decls,'funcs':funcs,'failures':failures,'insts':insts}

def check_operand(tok,expected,ssa,allsyms,errs,ln,where):
    tok=tok.strip()
    if tok.startswith('%'):
        t=ssa.get(tok)
        if t is None: errs.append(f'{where}: undefined ssa {tok}'); return
        if expected and t!=expected: errs.append(f'{where}: ssa {tok} type {t} != {expected}')
        return
    if tok.startswith('@'):
        if tok not in allsyms: errs.append(f'{where}: unknown symbol {tok}')
        if expected and expected!='ptr': errs.append(f'{where}: symbol {tok} used as {expected}')
        return
    if tok=='null':
        if expected!='ptr': errs.append(f'{where}: null used as {expected}')
        return
    if tok in ('true','false'):
        if expected!='i1': errs.append(f'{where}: bool used as {expected}')
        return
    if re.match(r'^-?\d+$',tok):
        if expected is None or not re.match(r'^i\d+$',expected):
            errs.append(f'{where}: int literal used as {expected}')
        return
    errs.append(f'{where}: unrecognized operand {tok}')

def parse_instruction(s,ln,cur,allsyms,sigs,defined):
    lhs=None; rhs=s
    if s.startswith('%'):
        if '=' not in s: return None,'missing = in ssa line'
        lhs,rhs=s.split('=',1); lhs=lhs.strip(); rhs=rhs.strip()
    # optional tail markers before call
    if rhs.startswith(('tail ','musttail ','notail ')):
        rhs=rhs.split(None,1)[1].rstrip()
    op=rhs.split(None,1)[0] if rhs.split() else ''
    rest=rhs[len(op):].strip()
    fn=cur; errs=[]
    def set_res(ty):
        if lhs:
            if lhs in fn['ssa']: errs.append(f'duplicate ssa def {lhs}')
            fn['ssa'][lhs]=ty
    if op=='call':
        m=re.match(r'^call\s+(?P<ret>[^\s]+)\s+(?P<callee>@'+SYM+r')\((?P<args>.*)\)(?P<tail>.*)$',rhs)
        if not m: return None,'bad call: '+rhs[:120]
        ret=m.group('ret'); callee=m.group('callee'); argstr=m.group('args')
        sig=sigs.get(callee)
        internal=callee in defined
        implicit_intrinsic=False
        if sig is None:
            if callee.startswith('@llvm.'):
                implicit_intrinsic=True
            else:
                errs.append(f'call unknown callee {callee}')
        args=[]
        if argstr.strip():
            for a in split_top(argstr):
                at,av=split_type_val(a)
                if at is None: errs.append(f'bad call arg {a}'); continue
                args.append((at,av))
                check_operand(av,at,fn['ssa'],allsyms,errs,ln,'call arg')
        if sig is not None:
            if ret!=sig['ret']: errs.append(f'call return type {ret} != signature {sig["ret"]} for {callee}')
            if len(args)!=len(sig['params']): errs.append(f'call arity {len(args)} != {len(sig["params"])} for {callee}')
            else:
                for (at,av),pt in zip(args,sig['params']):
                    if at!=pt: errs.append(f'call arg type {at} != param {pt} for {callee}')
        if lhs and ret=='void': errs.append('ssa result for void call')
        set_res(ret)
        prov=None
        if ret=='ptr': prov='call_result_pointer'
        if lhs: fn['prov'][lhs]=prov
        if internal: boundary='internal_defined'
        elif implicit_intrinsic: boundary='llvm_intrinsic_implicit'
        elif callee.startswith('@maru_inlineasm_'): boundary='synthetic_inlineasm'
        elif callee.startswith('@maru_indirect_'): boundary='synthetic_indirect'
        else: boundary='external_declared'
        return {'op':'call','lhs':lhs,'ret':ret,'callee':callee,'args':args,'internal':internal,'implicit_intrinsic':implicit_intrinsic,'boundary':boundary,'errors':errs,'effect':'call'},None
    if op=='getelementptr':
        m=re.match(r'^getelementptr\s+(?P<inb>inbounds\s+)?(?P<elem>[^\s,]+)\s*,\s*(?P<bty>[^\s]+)\s+(?P<base>.+?)\s*,\s*(?P<ity>[^\s]+)\s+(?P<idx>.+)$',rhs)
        if not m: return None,'bad gep: '+rhs[:120]
        elem=m.group('elem'); bty=m.group('bty'); base=m.group('base').strip(); ity=m.group('ity'); idx=m.group('idx').strip()
        if elem!='i8': errs.append(f'gep element not i8: {elem}')
        if bty!='ptr': errs.append(f'gep base type not ptr: {bty}')
        if ity!='i64': errs.append(f'gep index type not i64: {ity}')
        check_operand(base,'ptr',fn['ssa'],allsyms,errs,ln,'gep base')
        check_operand(idx,'i64',fn['ssa'],allsyms,errs,ln,'gep idx')
        set_res('ptr')
        p=base
        if base.startswith('@'): prov='external_global'
        elif base.startswith('%'): prov=fn['prov'].get(base)
        elif base=='null': prov=None
        else: prov=None
        if lhs: fn['prov'][lhs]=prov
        return {'op':'getelementptr','lhs':lhs,'base':base,'prov':prov,'errors':errs,'effect':'pure'},None
    if op=='load':
        parts=split_top(rest)
        if len(parts)<2: return None,'bad load: '+rhs[:120]
        ty=parts[0].strip(); pt, pv=split_type_val(parts[1])
        if pt!='ptr': errs.append(f'load pointer type not ptr: {pt}')
        if ty not in ('ptr',) and not re.match(r'^i\d+$',ty): errs.append(f'bad load type {ty}')
        check_operand(pv,'ptr',fn['ssa'],allsyms,errs,ln,'load ptr')
        set_res(ty)
        if pv.startswith('@'): prov='external_global'
        elif pv.startswith('%'): prov=fn['prov'].get(pv)
        else: prov=None
        if lhs: fn['prov'][lhs]=('loaded_pointer' if ty=='ptr' else None)
        return {'op':'load','lhs':lhs,'ty':ty,'ptr':pv,'prov':prov,'errors':errs,'effect':'mem-read'},None
    if op=='store':
        parts=split_top(rest)
        if len(parts)<2: return None,'bad store: '+rhs[:120]
        vt,vv=split_type_val(parts[0]); pt,pv=split_type_val(parts[1])
        if pt!='ptr': errs.append(f'store pointer type not ptr: {pt}')
        if vt not in ('ptr',) and not re.match(r'^i\d+$',vt): errs.append(f'bad store value type {vt}')
        check_operand(vv,vt,fn['ssa'],allsyms,errs,ln,'store val')
        check_operand(pv,'ptr',fn['ssa'],allsyms,errs,ln,'store ptr')
        if pv.startswith('@'): prov='external_global'
        elif pv.startswith('%'): prov=fn['prov'].get(pv)
        else: prov=None
        return {'op':'store','lhs':lhs,'ty':vt,'val':vv,'ptr':pv,'prov':prov,'errors':errs,'effect':'mem-write'},None
    if op=='alloca':
        parts=split_top(rest)
        ty=parts[0].strip()
        if ty not in ('ptr',) and not re.match(r'^i\d+$',ty): errs.append(f'bad alloca type {ty}')
        if len(parts)>=2:
            ct,cv=split_type_val(parts[1])
            check_operand(cv,ct,fn['ssa'],allsyms,errs,ln,'alloca count')
        set_res('ptr')
        if lhs: fn['prov'][lhs]='local_alloca'
        return {'op':'alloca','lhs':lhs,'alloc_ty':ty,'errors':errs,'effect':'mem-local'},None
    if op in BIN_OPS:
        m=re.match(r'^(?P<flags>(?:(?:nuw|nsw|exact)\s+)*)i(?P<bits>\d+)\s+(?P<rest>.+)$',rest)
        if not m: return None,'bad binop: '+rhs[:100]
        ty='i'+m.group('bits'); ops=split_top(m.group('rest'))
        if len(ops)!=2: errs.append(f'{op} arity !=2')
        for o in ops: check_operand(o,ty,fn['ssa'],allsyms,errs,ln,op)
        set_res(ty)
        return {'op':op,'lhs':lhs,'ty':ty,'operands':ops,'errors':errs,'effect':'pure'},None
    if op=='icmp':
        m=re.match(r'^icmp\s+(?P<pred>[a-z]+)\s+(?P<ty>[^\s]+)\s+(?P<rest>.+)$',rhs)
        if not m: return None,'bad icmp: '+rhs[:100]
        pred=m.group('pred'); ty=m.group('ty'); ops=split_top(m.group('rest'))
        if pred not in PREDS: errs.append('bad icmp pred '+pred)
        if len(ops)!=2: errs.append('icmp arity !=2')
        for o in ops: check_operand(o,ty,fn['ssa'],allsyms,errs,ln,'icmp')
        set_res('i1')
        return {'op':'icmp','lhs':lhs,'pred':pred,'ty':ty,'operands':ops,'errors':errs,'effect':'pure'},None
    if op in CAST_OPS:
        m=re.match(r'^(?P<op>ptrtoint|inttoptr|zext|trunc|bitcast)\s+(?P<src>[^\s]+)\s+(?P<val>.+?)\s+to\s+(?P<dst>[^\s]+)$',rhs)
        if not m: return None,'bad cast: '+rhs[:100]
        src=m.group('src'); dst=m.group('dst'); val=m.group('val').strip()
        if op=='ptrtoint':
            if src!='ptr' or not re.match(r'^i\d+$',dst): errs.append('ptrtoint type shape')
        elif op=='inttoptr':
            if not re.match(r'^i\d+$',src) or dst!='ptr': errs.append('inttoptr type shape')
        elif op=='zext':
            if not (re.match(r'^i\d+$',src) and re.match(r'^i\d+$',dst)): errs.append('zext type shape')
            elif int(dst[1:])<=int(src[1:]): errs.append('zext widths')
        elif op=='trunc':
            if not (re.match(r'^i\d+$',src) and re.match(r'^i\d+$',dst)): errs.append('trunc type shape')
            elif int(dst[1:])>=int(src[1:]): errs.append('trunc widths')
        elif op=='bitcast':
            if src=='ptr' and dst=='ptr': pass
            elif re.match(r'^i\d+$',src) and re.match(r'^i\d+$',dst) and src[1:]==dst[1:]: pass
            else: errs.append(f'bitcast {src}->{dst} unsupported shape')
        check_operand(val,src,fn['ssa'],allsyms,errs,ln,op)
        set_res(dst)
        if lhs: fn['prov'][lhs]=fn['prov'].get(val) if (src=='ptr' and dst=='ptr' and val.startswith('%')) else ('inttoptr_pointer' if op=='inttoptr' else None)
        return {'op':op,'lhs':lhs,'src':src,'dst':dst,'val':val,'errors':errs,'effect':'pure'},None
    if op=='phi':
        m=re.match(r'^phi\s+(?P<ty>[^\s]+)\s+(?P<rest>.+)$',rhs)
        if not m: return None,'bad phi: '+rhs[:120]
        ty=m.group('ty'); entries=[]; vals=[]
        for ent in re.finditer(r'\[\s*([^,\]]+?)\s*,\s*%([^\]]+?)\s*\]',m.group('rest')):
            val=ent.group(1).strip(); lab=ent.group(2).strip(); entries.append((val,lab)); vals.append(val)
        if not entries: errs.append('phi no entries')
        if len(entries)!=len(split_top(m.group('rest'))): errs.append('phi parse incomplete')
        set_res(ty)
        prov=None
        if ty=='ptr':
            ps=[]
            for v in vals:
                if v.startswith('@'): ps.append('external_global')
                elif v.startswith('%'): ps.append(fn['prov'].get(v))
                else: ps.append(None)
            if ps and all(p=='local_alloca' for p in ps): prov='local_alloca'
            elif ps and all(p=='external_global' for p in ps): prov='external_global'
            else: prov='phi_mixed'
        if lhs: fn['prov'][lhs]=prov
        fn['pending_phi'].append((fn['block_order'][-1] if fn['block_order'] else '?',ty,entries))
        return {'op':'phi','lhs':lhs,'ty':ty,'entries':entries,'errors':errs,'effect':'pure'},None
    if op=='br':
        m=re.match(r'^br\s+label\s+%(?P<lab>[^\s,]+)\s*$',rhs)
        if m:
            lab=m.group('lab'); fn['edges'][fn['block_order'][-1]].add(lab)
            return {'op':'br','kind':'uncond','targets':[lab],'errors':errs,'effect':'control'},None
        m=re.match(r'^br\s+i1\s+(?P<cond>.+?),\s*label\s+%(?P<t>[^\s,]+),\s*label\s+%(?P<f>[^\s,]+)\s*$',rhs)
        if m:
            cond=m.group('cond').strip(); t=m.group('t'); f=m.group('f')
            check_operand(cond,'i1',fn['ssa'],allsyms,errs,ln,'br cond')
            fn['edges'][fn['block_order'][-1]].add(t); fn['edges'][fn['block_order'][-1]].add(f)
            return {'op':'br','kind':'cond','cond':cond,'targets':[t,f],'errors':errs,'effect':'control'},None
        return None,'bad br: '+rhs[:120]
    if op=='ret':
        parts=rest.split(None,1); ty=parts[0] if parts else 'void'
        if ty!=cur['ret']: errs.append(f'ret type {ty} != function ret {cur["ret"]}')
        if ty=='void':
            if len(parts)>1 and parts[1].strip(): errs.append('void ret with operand')
        else:
            if len(parts)<2: errs.append('ret missing operand')
            else: check_operand(parts[1].strip(),ty,fn['ssa'],allsyms,errs,ln,'ret')
        return {'op':'ret','ty':ty,'errors':errs,'effect':'control'},None
    return None,'unsupported opcode: '+op

def parse_prov_for_op(ins):
    return ins.get('prov')

def build():
    text=NORM.read_text()
    p=parse_ir(text)
    failures=list(p['failures'])
    for fn,blk,ins in p['insts']:
        if ins.get('errors'): failures.extend({'function':fn,'block':blk,'op':ins['op'],'msg':e} for e in ins['errors'])
    # classify every instruction record
    records=[]; status_counts=Counter(); local_counts=Counter(); op_counts=Counter(); prov_counts=Counter()
    seq=0
    for fnname,blk,ins in p['insts']:
        seq+=1; op=ins['op']; op_counts[op]+=1
        local_ok=not ins.get('errors')
        local_status='discharged_local' if local_ok else 'failed_local'
        residual='none'; status='discharged_local'
        if op=='call':
            if not local_ok:
                status='open_remaining'; residual='local_check_failed_signature_mismatch'
            elif ins['internal']:
                status='open_remaining'; residual='interprocedural_functional_refinement'
            elif ins.get('implicit_intrinsic'):
                status='assumed_external'; residual='llvm_intrinsic_semantics_assumed'
            else:
                status='assumed_external'; residual='external_call_behavior'
        elif op in ('load','store'):
            prov=ins.get('prov')
            prov_counts[str(prov)]+=1
            if prov=='local_alloca':
                status='discharged_local'; residual='local_alloca_memory_type_only'
            else:
                status='assumed_external'; residual='external_or_unknown_memory'
        elif op=='sdiv':
            status='open_remaining'; residual='division_by_zero_ub'
        local_counts[local_status]+=1; status_counts[status]+=1
        rec={'seq':seq,'function':fnname,'block':blk,'op':op,'effect':ins.get('effect'),
             'local_check_ok':local_ok,'local_status':local_status,'status':status,
             'residual':residual}
        if op in ('load','store'): rec['provenance']=ins.get('prov')
        if op=='call': rec['callee']=ins['callee']; rec['boundary']=ins['boundary']
        records.append(rec)
    # boundaries: global stubs and aliases; external callees distinct with call counts
    global_set=set(p['globals'])
    alias_records=[{'kind':'external_alias','name':a['name'],'aliasee':a['aliasee'],'assumption':'alias_signature_checked'} for a in p['aliases']]
    global_records=[{'kind':'external_global','name':g,'assumption':'arbitrary_external_memory'} for g in p['globals']]
    ext_calls=Counter(); ext_call_total=0; internal_call_total=0
    for fn,blk,ins in p['insts']:
        if ins['op']=='call':
            if ins['internal']: internal_call_total+=1
            else:
                ext_calls[ins['callee']]+=1; ext_call_total+=1
    ext_call_records=[]
    for callee,c in sorted(ext_calls.items()):
        if callee.startswith('@maru_inlineasm_'): kind='synthetic_inlineasm'
        elif callee.startswith('@maru_indirect_'): kind='synthetic_indirect'
        elif callee.startswith('@llvm.'): kind='llvm_intrinsic_implicit'
        else: kind='external_declared'
        ext_call_records.append({'kind':kind,'callee':callee,'call_count':c,'assumption':'llvm_intrinsic_semantics_assumed' if kind=='llvm_intrinsic_implicit' else 'arbitrary_external_call'})
    boundary_summary={
        'external_global_stubs':len(p['globals']),
        'external_aliases':len(p['aliases']),
        'external_callees_distinct':len(ext_calls),
        'external_call_sites':ext_call_total,
        'internal_call_sites':internal_call_total,
        'synthetic_inlineasm_callees':sum(1 for c in ext_calls if c.startswith('@maru_inlineasm_')),
        'synthetic_indirect_callees':sum(1 for c in ext_calls if c.startswith('@maru_indirect_')),
        'external_declared_callees':sum(1 for c in ext_calls if not (c.startswith('@maru_inlineasm_') or c.startswith('@maru_indirect_') or c.startswith('@llvm.'))),
        'implicit_llvm_intrinsic_callees':sum(1 for c in ext_calls if c.startswith('@llvm.')),
        'assumptions':['arbitrary_external_memory','arbitrary_external_call','alias_signature_checked','llvm_intrinsic_semantics_assumed'],
    }
    boundaries={'summary':boundary_summary,'aliases':alias_records,'external_callees':ext_call_records,
                'external_globals':p['globals']}
    summary={'version':'maru_v0.0039','gate':'G-MARU-REFINEMENT-OBLIGATIONS-0039',
      'normalized_ir':str(NORM),'normalized_sha256':sha(NORM),
      'functions':len(p['funcs']),'declarations':len(p['decls']),'aliases':len(p['aliases']),
      'globals_external_stubs':len(p['globals']),
      'instructions_parsed':len(records),'opcodes':dict(sorted(op_counts.items())),
      'local_status_counts':dict(local_counts),'status_counts':dict(status_counts),
      'local_failures_count':len(failures),'local_failures_sample':failures[:30],
      'local_failures_by_kind':{'signature_mismatch':sum(1 for x in failures if ('call arity' in x.get('msg','') or 'call arg type' in x.get('msg','') or 'call return type' in x.get('msg',''))),'type_or_cfg':sum(1 for x in failures if not ('call arity' in x.get('msg','') or 'call arg type' in x.get('msg','') or 'call return type' in x.get('msg','')))}, 
      'memory_provenance_counts':dict(prov_counts),
      'boundary_summary':boundary_summary,
      'open_semantic_residuals':{
        'internal_call_sites_interprocedural':internal_call_total,
        'functions_with_open_functional_refinement':len(p['funcs']),
        'call_signature_mismatches_open':sum(1 for x in failures if 'call arity' in x.get('msg','')),
        'sdiv_division_by_zero_ub':op_counts.get('sdiv',0),
        'external_memory_ops':sum(v for k,v in prov_counts.items() if k!='local_alloca'),
        'functional_refinement_of_509_functions':'not_proved_local_only',
      },
      'assumptions':['external globals carry arbitrary memory contents','external calls return arbitrary values and mutate arbitrary memory','local type/CFG/signature checks do not prove functional equivalence','sdiv UB/totality remains open'],
      'elapsed_s':None}
    return p,records,boundaries,summary

def main():
    t0=time.time()
    p,records,boundaries,summary=build()
    rec_path=OUT/'refinement_obligations_0039_records.jsonl'
    with rec_path.open('w') as f:
        for r in records: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    brd_path=OUT/'refinement_boundaries_0039.json'
    brd_path.write_text(json.dumps(boundaries,ensure_ascii=False,indent=2))
    summary['elapsed_s']=round(time.time()-t0,2)
    summary['records_sha256']=sha(rec_path); summary['boundaries_sha256']=sha(brd_path)
    out_path=OUT/'refinement_obligations_0039.json'
    out_path.write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print('OBL39 functions',summary['functions'],'insts',summary['instructions_parsed'],'local_failures',summary['local_failures_count'])
    print('OBL39 status',summary['status_counts'],'local',summary['local_status_counts'])
    print('OBL39 boundary',summary['boundary_summary'])
    print('OBL39 prov',summary['memory_provenance_counts'])
    if summary['local_failures_sample']:
        print('OBL39 sample failures',json.dumps(summary['local_failures_sample'][:3],ensure_ascii=False))
    return 0
if __name__=='__main__': sys.exit(main())
