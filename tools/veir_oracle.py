import re
from pathlib import Path

def tok(s):
    s=re.sub(r'//.*','',s); out=[]; i=0
    while i<len(s):
        c=s[i]
        if c.isspace(): i+=1; continue
        if s.startswith('->',i): out.append('->'); i+=2; continue
        if c in ',:(){}=': out.append(c); i+=1; continue
        j=i
        while j<len(s) and not s[j].isspace() and s[j] not in ',:(){}=' and not s.startswith('->',j): j+=1
        out.append(s[i:j]); i=j
    return out
def parse_params(ts):
    ps=[]; k=0
    while k<len(ts):
        if ts[k].startswith('%'):
            ty=ts[k+2] if k+2<len(ts) and ts[k+1]==':' else '?'
            ps.append((ts[k],ty)); k+=3
        else: k+=1
    return ps
def parse_bpart(ts):
    if not ts: return '',[],ts
    lbl=ts[0]; cur=ts[1:]; args=[]
    if cur and cur[0]=='(':
        cur=cur[1:]
        while cur and cur[0]!=')':
            if cur[0]!=',': args.append(cur[0])
            cur=cur[1:]
        if cur: cur=cur[1:]
    return lbl,args,cur
def parse_ir(path):
    funcs=[]; cur=None; blk=None
    for raw in Path(path).read_text().splitlines():
        s=raw.strip()
        if not s or s.startswith('//'): continue
        t=tok(s)
        if t[0]=='func':
            name=t[1][1:]; lp=t.index('('); rp=t.index(')')
            params=parse_params(t[lp+1:rp])
            ret=t[t.index('->')+1] if '->' in t else ''
            cur={'name':name,'params':params,'ret':ret,'blocks':[]}; blk=None; funcs.append(cur)
        elif t[0].startswith('^'):
            lbl=t[0]; bp=[]
            if '(' in t:
                lp=t.index('('); rp=t.index(')'); bp=parse_params(t[lp+1:rp])
            blk={'label':lbl,'params':bp,'ops':[]}; cur['blocks'].append(blk)
        elif t[0]=='}': cur=None; blk=None
        else:
            assign=(len(t)>1 and t[1]=='=')
            res=t[0] if assign else ''
            op=t[2] if assign else t[0]
            r=t[3:] if assign else t[1:]
            if op=='arith.constant': o={'op':op,'res':res,'rtype':r[2],'args':[],'attrs':[int(r[0])]}
            elif op in ('arith.addi','arith.subi','arith.muli','arith.divsi'):
                o={'op':op,'res':res,'rtype':r[4],'args':[r[0],r[2]],'attrs':[]}
            elif op=='arith.cmpi': o={'op':op,'res':res,'rtype':'i1','args':[r[2],r[4]],'attrs':[r[0],r[6]]}
            elif op=='cf.br':
                lbl,args,_=parse_bpart(r)
                o={'op':op,'res':'','rtype':'','args':args,'attrs':[lbl]}
            elif op=='cf.cond_br':
                cond=r[0]; lbl1,a1,rem=parse_bpart(r[2:])
                if rem and rem[0]==',': lbl2,a2,_=parse_bpart(rem[1:])
                else: lbl2,a2='',[]
                o={'op':op,'res':'','rtype':'','args':[cond]+a1+a2,'attrs':[lbl1,lbl2,len(a1),len(a2)]}
            elif op=='func.return':
                o={'op':op,'res':'','rtype':'','args':[r[0]] if r else [],'attrs':[r[2]] if len(r)>=3 else []}
            else: raise ValueError('unknown op '+op)
            blk['ops'].append(o)
    return funcs

def validate(funcs):
    types={'i1','i32','i64'}
    for f in funcs:
        labels=[b['label'] for b in f['blocks']]
        if not f['blocks'] or len(set(labels))!=len(labels): return False,'bad_blocks'
        bylabel={b['label']:b for b in f['blocks']}
        entry=labels[0]; defs={}
        for p,ty in f['params']:
            if ty not in types: return False,'bad_type'
            if p in defs: return False,'duplicate_def'
            defs[p]=(ty,entry,-1)
        for b in f['blocks']:
            for p,ty in b['params']:
                if ty not in types: return False,'bad_block_arg_type'
                if p in defs: return False,'duplicate_def'
                defs[p]=(ty,b['label'],-1)
        for b in f['blocks']:
            for idx,o in enumerate(b['ops']):
                if o['res']:
                    if o['res'] in defs: return False,'duplicate_def'
                    defs[o['res']]=(o['rtype'],b['label'],idx)
        preds={l:set() for l in labels}
        for b in f['blocks']:
            if not b['ops']: return False,'missing_terminator'
            for idx,o in enumerate(b['ops']):
                term=o['op'] in ('cf.br','cf.cond_br','func.return')
                if term and idx!=len(b['ops'])-1: return False,'terminator_not_last'
                if not term and idx==len(b['ops'])-1: return False,'missing_terminator'
            last=b['ops'][-1]
            if last['op']=='cf.br':
                t=last['attrs'][0]
                if t not in labels: return False,'br_bad'
                preds[t].add(b['label'])
            elif last['op']=='cf.cond_br':
                for t in last['attrs'][:2]:
                    if t not in labels: return False,'cond_br_bad'
                    preds[t].add(b['label'])
        dom={l:set(labels) for l in labels}; dom[entry]={entry}; changed=True
        while changed:
            changed=False
            for l in labels:
                if l==entry: continue
                nd={l}|set.intersection(*(dom[p] for p in preds[l])) if preds[l] else {l}
                if nd!=dom[l]: dom[l]=nd; changed=True
        for b in f['blocks']:
            for idx,o in enumerate(b['ops']):
                for a in o['args']:
                    if a not in defs: return False,'undefined_operand:'+a
                    ty,db,dp=defs[a]
                    if db==b['label']:
                        if dp>=idx: return False,'use_before_def'
                    elif db not in dom[b['label']]: return False,'dominance'
                op=o['op']
                if op in ('arith.addi','arith.subi','arith.muli','arith.divsi'):
                    if len(o['args'])!=2 or o['rtype'] not in types: return False,'binop_shape'
                    if defs[o['args'][0]][0]!=o['rtype'] or defs[o['args'][1]][0]!=o['rtype']: return False,'binop_type'
                elif op=='arith.cmpi':
                    if o['rtype']!='i1' or defs[o['args'][0]][0]!=defs[o['args'][1]][0]: return False,'cmpi_type'
                elif op=='cf.br':
                    tgt=o['attrs'][0]; bps=bylabel[tgt]['params']
                    if len(o['args'])!=len(bps): return False,'branch_arity'
                    for a,(p,ty) in zip(o['args'],bps):
                        if defs[a][0]!=ty: return False,'branch_type'
                elif op=='cf.cond_br':
                    t1,t2,nt,nf=o['attrs']
                    if len(o['args'])!=1+nt+nf: return False,'cond_br_bad'
                    if defs[o['args'][0]][0]!='i1': return False,'cond_type'
                    ta=o['args'][1:1+nt]; fa=o['args'][1+nt:]
                    for tgt,args in [(t1,ta),(t2,fa)]:
                        bps=bylabel[tgt]['params']
                        if len(args)!=len(bps): return False,'branch_arity'
                        for a,(p,ty) in zip(args,bps):
                            if defs[a][0]!=ty: return False,'branch_type'
                elif op=='func.return':
                    if f['ret']:
                        if len(o['args'])!=1 or defs[o['args'][0]][0]!=f['ret']: return False,'return_type'
                        if o['attrs'] and o['attrs'][0]!=f['ret']: return False,'return_attr_type'
    return True,'ok'

def eval_ir(funcs,name,args,fuel=1000):
    f=next(x for x in funcs if x['name']==name)
    env={p:a for (p,ty),a in zip(f['params'],args)}
    blocks={b['label']:b for b in f['blocks']}; lbl=f['blocks'][0]['label']; pc=0; steps=0
    def bind(tgt,vals):
        nonlocal env
        for (p,ty),v in zip(blocks[tgt]['params'],vals): env[p]=v
    while steps<fuel:
        o=blocks[lbl]['ops'][pc]; op=o['op']
        if op=='arith.constant': env[o['res']]=o['attrs'][0]; pc+=1
        elif op in ('arith.addi','arith.subi','arith.muli','arith.divsi'):
            a=env[o['args'][0]]; b=env[o['args'][1]]
            if op=='arith.divsi' and b==0: return 'ub','div0'
            env[o['res']]={'arith.addi':a+b,'arith.subi':a-b,'arith.muli':a*b,'arith.divsi':int(a/b) if b else 0}[op]; pc+=1
        elif op=='arith.cmpi':
            a=env[o['args'][0]]; b=env[o['args'][1]]; p=o['attrs'][0]
            env[o['res']]={'eq':a==b,'ne':a!=b,'slt':a<b,'sle':a<=b,'sgt':a>b,'sge':a>=b}[p]; pc+=1
        elif op=='cf.br':
            tgt=o['attrs'][0]; vals=[env[a] for a in o['args']]; bind(tgt,vals); lbl=tgt; pc=0
        elif op=='cf.cond_br':
            cv=env[o['args'][0]]; t1,t2,nt,nf=o['attrs']
            tgt=t1 if cv else t2; vals=[env[a] for a in (o['args'][1:1+nt] if cv else o['args'][1+nt:])]
            bind(tgt,vals); lbl=tgt; pc=0
        elif op=='func.return':
            return 'ok',(env[o['args'][0]] if o['args'] else None)
        steps+=1
    return 'fuel',fuel


def fold_ir(funcs):
    total=0
    out=[]
    for f in funcs:
        newblocks=[]
        for b in f['blocks']:
            consts={}; newops=[]
            for o in b['ops']:
                op=o['op']
                if op=='arith.constant':
                    consts[o['res']]=o['attrs'][0]; newops.append(o)
                elif op in ('arith.addi','arith.subi','arith.muli','arith.divsi'):
                    av=consts.get(o['args'][0]); bv=consts.get(o['args'][1])
                    if av is not None and bv is not None and not (op=='arith.divsi' and bv==0):
                        v={'arith.addi':av+bv,'arith.subi':av-bv,'arith.muli':av*bv,'arith.divsi':int(av/bv) if bv else 0}[op]
                        newops.append({'op':'arith.constant','res':o['res'],'rtype':o['rtype'],'args':[],'attrs':[v]})
                        consts[o['res']]=v; total+=1
                    else: newops.append(o)
                elif op=='arith.cmpi':
                    av=consts.get(o['args'][0]); bv=consts.get(o['args'][1])
                    if av is not None and bv is not None:
                        p=o['attrs'][0]; v={'eq':av==bv,'ne':av!=bv,'slt':av<bv,'sle':av<=bv,'sgt':av>bv,'sge':av>=bv}[p]
                        newops.append({'op':'arith.constant','res':o['res'],'rtype':o['rtype'],'args':[],'attrs':[1 if v else 0]})
                        consts[o['res']]=1 if v else 0; total+=1
                    else: newops.append(o)
                elif op=='cf.cond_br':
                    c=consts.get(o['args'][0])
                    if c is not None:
                        newops.append({'op':'cf.br','res':'','rtype':'','args':[],'attrs':[o['attrs'][0] if c else o['attrs'][1]]})
                        total+=1
                    else: newops.append(o)
                else: newops.append(o)
            newblocks.append({'label':b['label'],'params':b['params'],'ops':newops})
        # reachability
        reach={newblocks[0]['label']}; changed=True
        while changed:
            changed=False
            for b in newblocks:
                if b['label'] not in reach: continue
                last=b['ops'][-1]
                tg=[]
                if last['op']=='cf.br': tg=[last['attrs'][0]]
                elif last['op']=='cf.cond_br': tg=last['attrs']
                for t in tg:
                    if t not in reach: reach.add(t); changed=True
        f2=dict(f); f2['blocks']=[b for b in newblocks if b['label'] in reach]
        out.append(f2)
    return out,total


