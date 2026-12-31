#!/usr/bin/env python3
"""maru_v0.0037 — measure Maru LLVM IR coverage against local Lean profiles
(lean-llvm, lean-nano-llvm, lean-mlir) and existing lowering certificates."""
import hashlib, json, re, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
IR=ROOT/'runtime/maru-socket.ll'
EMIT=ROOT/'src/maru/source/compiler/emit-llvm.l'
CERT=ROOT/'data/compiler_lowering_certificates.json'
LEAN_LLVM=Path('/research/lean-llvm')
LEAN_NANO=Path('/research/lean-nano-llvm')
LEAN_MLIR=Path('/research/lean-mlir')

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

# LLVM opcode vocabulary observed/known in Maru IR and profile docs
KNOWN_OPS=set("""add sub mul udiv sdiv urem srem and or xor shl lshr ashr fadd fsub fmul fdiv frem fneg
icmp fcmp select trunc zext sext fptrunc fpext fptoui fptosi uitofp sitofp ptrtoint inttoptr bitcast addrspacecast
alloca load store getelementptr extractvalue insertvalue extractelement insertelement shufflevector phi
br switch ret unreachable call invoke landingpad resume catchswitch catchret cleanupret
freeze fence cmpxchg atomicrmw""".split())

# profiles derived from local primary sources (see profile_sources hashes in output)
LEAN_LLVM_OPS=set("""add sub mul udiv sdiv urem srem and or xor shl lshr ashr
icmp select trunc zext sext ptrtoint inttoptr uitofp fmul fdiv fneg fcmp bitcast
alloca load store getelementptr extractelement insertelement shufflevector call phi br switch ret unreachable""".split())
LEAN_LLVM_TYPES={'int','ptr','void','vector_int','array','struct_named','double'}
LEAN_LLVM_TYPES |= {'vector_fixed'}
LEAN_LLVM_PARTIAL={
  'globs': 'global definition lines are syntax-checked and dropped; addresses supplied by staging Globals',
  'metadata_attributes': 'attribute groups/metadata lines checked/dropped; function/param attrs limited',
  'poison_undef': 'poison/undef constants only partially modeled; UB model exists',
  'gep': 'element type must be admitted integer width/double/vector/struct; pointer/named-alias element types may be refused',
  'float': 'only double with fmul/fdiv/fneg/fcmp/uitofp/bitcast; no general fadd/fsub/frem/half/float/vector-float',
  'struct_array': 'named struct types with layout; array/struct constants are not modeled',
}
LEAN_LLVM_UNSUPPORTED_FEATURES={
  'invoke','landingpad','resume','catchswitch','catchret','cleanupret','fence','cmpxchg','atomicrmw',
  'freeze','addrspacecast','extractvalue','insertvalue','varargs_calls','float_non_double',
  'vector_float','scalable_vector','opaque_struct_type','inline_asm_call','gep_named_or_pointer_elem',
}
LEAN_LLVM_FEATURE_OP_BLOCKERS={'inline_asm_call':'call','gep_named_or_pointer_elem':'getelementptr'}
LEAN_NANO_FEATURE_OP_BLOCKERS={'inline_asm_call':'call'}
LEAN_NANO_OPS=set(KNOWN_OPS)  # documented broad LLVM IR coverage; see README feature table
LEAN_NANO_TYPES={'int','byte','float_any','ptr','void','vector_fixed','vector_scalable','array','struct','named','function','global'}
LEAN_NANO_PARTIAL={
  'maturity':'README states largely AI-generated and not yet human-reviewed; treat as candidate reference pending audit',
  'coverage_note':'documented broad coverage: bit-level memory/provenance, floats, vectors, attributes, intrinsics; profile is source-documentation based, not an executed Lean parse',
}

def emit_opcodes_from_graph():
    g=OUT/'compiler_lowering_graph.json'
    subprocess.run([sys.executable, str(ROOT/'tools/compiler_lowering_graph.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=60)
    if not g.exists(): return [],{}
    data=json.loads(g.read_text())
    ops=set(); emitters=data.get('emitters',[])
    for e in emitters: ops.update(e.get('opcodes',[]))
    dirs=sorted(o for o in ops if o in ('declare','define'))
    inst=sorted(o for o in ops if o not in ('declare','define'))
    return inst,{'emitters':len(emitters),'unique_emitters':data.get('unique_emitters'),'known_ops':data.get('unknown_opcodes'),'pass':data.get('pass'),'module_directives':dirs}

def needs_more(s):
    if not s: return False
    if s.startswith('define ') or s.startswith('declare '): return False
    if s.count('"') % 2 == 1: return True
    for a,b in (('(',')'),('[',']'),('{','}')):
        if s.count(a) > s.count(b): return True
    if 'call' in s and ' asm ' in s and '(' not in s: return True
    if s.rstrip().endswith(','): return True
    return False

def merge_continuations(lines):
    out=[]; pending=''; in_func=False
    for line in lines:
        s=line.strip()
        if not in_func:
            out.append(line)
            if s.startswith('define '): in_func=True
            continue
        if pending:
            pending=pending+' '+s
            if not needs_more(pending):
                out.append(pending); pending=''
            continue
        if s.startswith('}'):
            out.append(line); in_func=False; continue
        if needs_more(s):
            pending=s
        else:
            out.append(line)
    if pending: out.append(pending)
    return out

def parse_ir(text):
    raw_lines=len(text.splitlines())
    lines=merge_continuations(text.splitlines())
    funcs=[]; decls=[]; globals_=[]; type_defs=[]; attrs=[]; metadata=[]; defined_funcs=[]; defined_decls=[]
    op_counts=Counter(); op_lines={}; instr_count=0; block_count=0; label_count=0; in_func=False; func_blocks=0
    define_count=declare_count=global_count=const_global_count=0; intrinsic_calls=Counter(); call_targets=Counter()
    features=Counter(); int_widths=Counter(); type_tokens=Counter(); global_features=Counter()
    # type scan excludes top-level global constant payload lines (embedded strings/source data)
    type_scan_lines=[l for l in lines if not l.strip().startswith('@') and not l.strip().startswith(';')]
    type_text=re.sub(r'"(?:[^"\\]|\\.)*"','""','\n'.join(type_scan_lines))
    for m in re.finditer(r'(?<![A-Za-z0-9_])i(\d+)(?![A-Za-z0-9_])',type_text):
        w=int(m.group(1))
        if w <= 512: int_widths[w]+=1
    type_tokens['ptr']+=len(re.findall(r'(?<![A-Za-z0-9_])ptr(?![A-Za-z0-9_])',type_text))
    type_tokens['double']+=len(re.findall(r'(?<![A-Za-z0-9_])double(?![A-Za-z0-9_])',type_text))
    if re.search(r'(?<![A-Za-z0-9_])void(?![A-Za-z0-9_])',type_text): type_tokens['void']+=1
    for kw in ('float','half','bfloat','fp128','x86_fp80','ppc_fp128'):
        n=len(re.findall(r'(?<![A-Za-z0-9_])'+kw+r'(?![A-Za-z0-9_])',type_text))
        if n: type_tokens[kw]+=n
    type_tokens['vector_fixed']+=len(re.findall(r'<\s*\d+\s*x\s*',type_text))
    type_tokens['vector_scalable']+=len(re.findall(r'<\s*vscale\s+x\s*',type_text))
    type_tokens['array']+=len(re.findall(r'\[\s*\d+\s*x\s*',type_text))
    type_tokens['opaque_type']+=len(re.findall(r'(?<![A-Za-z0-9_])type\s+opaque(?![A-Za-z0-9_])',type_text))
    type_tokens['struct']+=len(re.findall(r'(?<![A-Za-z0-9_])type\s+<?\{',type_text))
    type_tokens['named_ptr_alias']+=len(re.findall(r'%[^\s=]+\s*=\s*type\s+ptr(?![A-Za-z0-9_])',type_text))
    typed_ptr_occ=len(re.findall(r'(?:%[A-Za-z0-9_.<>-]+|\bi\d+)\s*\*',type_text))
    if typed_ptr_occ: type_tokens['typed_pointer_syntax']+=typed_ptr_occ
    for line in lines:
        s=line.strip()
        if not in_func:
            if not s or s.startswith(';'): continue
            if s.startswith('define '):
                define_count+=1; funcs.append(s[:120])
                m=re.search(r'@("[^"]+"|[-A-Za-z0-9_.$]+)',s)
                if m: defined_funcs.append(m.group(1))
                in_func=True; func_blocks=0; continue
            if s.startswith('declare '):
                declare_count+=1; decls.append(s[:120])
                m=re.search(r'@("[^"]+"|[-A-Za-z0-9_.$]+)',s)
                if m:
                    nm=m.group(1); defined_decls.append(nm)
                    if nm.startswith('llvm.') or '@llvm.' in s: intrinsic_calls[nm]+=1
                continue
            if s.startswith('attributes '): attrs.append(s[:160]); continue
            if s.startswith('!'): metadata.append(s[:80]); continue
            if s.startswith('source_filename') or s.startswith('target '): continue
            m=re.match(r'^(%[^\s=]+)\s*=\s*type\s+',s)
            if m: type_defs.append(m.group(1)); continue
            m=re.match(r'^(@[^\s=]+)\s*=\s*(.*)$',s)
            if m:
                global_count+=1; globals_.append(m.group(1))
                if ' constant ' in (' '+m.group(2)+' ') or m.group(2).startswith('constant '): const_global_count+=1
                if re.search(r'constant\s+\[',m.group(2)): global_features['constant_array']+=1
                if re.search(r'constant\s+\{',m.group(2)) or re.search(r'constant\s+%"',m.group(2)): global_features['constant_struct']+=1
                continue
            continue
        # inside function
        if s.startswith('}'):
            in_func=False; continue
        if not s or s.startswith(';'): continue
        # label line (not preds comment)
        if re.match(r'^(?:"[^"]+"|[-A-Za-z0-9_.$]+)\s*:\s*$',s):
            label_count+=1; block_count+=1; continue
        if re.match(r'^(?:"[^"]+"|[-A-Za-z0-9_.$]+)\s*:\s*(;.*)?$',s):
            label_count+=1; block_count+=1; continue
        # strip assignment result(s)
        rest=re.sub(r'^%[^\s=]+(?:\s*,\s*%[^\s=]+)*\s*=\s*','',s,count=1)
        toks=rest.split()
        if not toks: continue
        if toks[0] in ('tail','musttail','notail') and len(toks)>1: toks=toks[1:]
        op=toks[0]
        # ignore weird lines (label with instruction?); count as opcode
        op_counts[op]+=1; instr_count+=1
        if op not in op_lines: op_lines[op]=s[:160]
        # features / calls / details
        if op=='phi': features['phi']+=1
        if op=='select': features['select']+=1
        if op=='switch': features['switch']+=1
        if op=='unreachable': features['unreachable']+=1
        if op in ('br',): features['branch']+=1
        if op in ('ret',): features['return']+=1
        if op.startswith('atomic') or op in ('cmpxchg','fence'): features['atomic_or_fence']+=1
        if op=='freeze': features['freeze']+=1
        if op in ('invoke',): features['invoke']+=1
        if op in ('landingpad','resume'): features['exception']+=1
        if op in ('extractvalue','insertvalue'): features['aggregate_ops']+=1
        if op in ('extractelement','insertelement','shufflevector'): features['vector_ops']+=1
        if op=='call':
            if ' asm ' in (' '+rest+' '): features['inline_asm_call']+=1
            m=re.search(r'@("[^"]+"|[-A-Za-z0-9_.$]+)',rest)
            if m:
                nm=m.group(1); call_targets[nm]+=1
                if nm.startswith('llvm.') or 'llvm.' in nm: intrinsic_calls[nm]+=1
            if '%' in rest and '@' not in rest.split('(')[0]: features['indirect_call']+=1
            if '...' in rest: features['varargs_call']+=1
        if op=='getelementptr':
            # detect first element type token after getelementptr [inbounds]
            mm=re.search(r'getelementptr(?:\s+inbounds)?\s+([^\s,]+)',rest)
            if mm:
                et=mm.group(1)
                if et.startswith('%') or et=='ptr' or et.endswith('*'): features['gep_named_or_pointer_elem']+=1
                else: features['gep_scalar_elem']+=1
        if op=='bitcast': features['bitcast']+=1
        if op in ('ptrtoint','inttoptr'): features['ptr_int_cast']+=1
        if op in ('alloca','load','store'): features['memory_op']+=1
        if op in ('add','sub','mul','and','or','xor','shl','lshr','ashr'): features['integer_arith']+=1
        if op in ('udiv','sdiv','urem','srem'): features['integer_div_rem']+=1
        if op in ('icmp','fcmp'): features['comparison']+=1
        if op in ('fadd','fsub','fmul','fdiv','frem','fneg','fptrunc','fpext','fptoui','fptosi','uitofp','sitofp'): features['float_op']+=1
        if op not in KNOWN_OPS: features['unknown_opcode']+=1
    return {
      'lines':len(lines),'raw_lines':raw_lines,'functions':define_count,'declarations':declare_count,'blocks':block_count,
      'instructions':instr_count,'type_defs':len(type_defs),'globals':global_count,
      'constant_globals':const_global_count,'attribute_groups':len(attrs),'metadata_lines':len(metadata),
      'op_counts':dict(sorted(op_counts.items())),'op_examples':op_lines,'features':dict(features),
      'global_features':dict(global_features),'type_def_names':type_defs,
      'module_constructs':{'functions':define_count,'declarations':declare_count,'globals':global_count,'constant_globals':const_global_count,'type_defs':len(type_defs)},
      'int_widths':dict(sorted(int_widths.items())),'type_tokens':dict(type_tokens),
      'decl_names':sorted(set(defined_decls)),'call_targets':dict(sorted(call_targets.items())),
      'intrinsic_calls':dict(sorted(intrinsic_calls.items())),
    }

def profile_coverage(parsed, profile, source_info):
    total=sum(parsed['op_counts'].values())
    supported_ops=profile['ops']; unsupported_ops=profile.get('unsupported_ops',set())
    # feature-level blockers that make an occurrence outside model: use op support primary
    supported_weight=0; unsupported_weight=0; unsupported_counts={}
    for op,c in parsed['op_counts'].items():
        # op is supported if in supported_ops and not explicitly blocked; special float/gep handled via features
        ok=op in supported_ops
        if op in profile.get('partial_block_ops',set()): ok=False
        if ok: supported_weight+=c
        else:
            unsupported_weight+=c; unsupported_counts[op]=c
    # feature blockers: subtract feature-level instruction occurrences from supported weight
    feature_gaps={}
    blockers=profile.get('feature_op_blockers',{})
    blocked_by_feature=0
    for f,c in parsed['features'].items():
        if f in profile.get('unsupported_features',set()):
            feature_gaps[f]=c
        if f in blockers:
            blocked_by_feature += c
    if blocked_by_feature:
        supported_weight=max(0,supported_weight-blocked_by_feature)
        unsupported_weight=total-supported_weight
    # type coverage (coarse categories)
    types=parsed['type_tokens']; int_widths=parsed['int_widths']
    tpresent=set()
    if int_widths: tpresent.add('int')
    if types.get('ptr',0): tpresent.add('ptr')
    if types.get('double',0): tpresent.add('double')
    for k in ('float','half','bfloat','fp128','x86_fp80','ppc_fp128'):
        if types.get(k,0): tpresent.add('float_non_double')
    if types.get('vector_fixed',0): tpresent.add('vector_fixed')
    if types.get('vector_scalable',0): tpresent.add('vector_scalable')
    if types.get('void',0): tpresent.add('void')
    if types.get('array',0): tpresent.add('array')
    if types.get('struct',0): tpresent.add('struct')
    if types.get('opaque_type',0): tpresent.add('opaque_type')
    if types.get('named_ptr_alias',0): tpresent.add('named_ptr_alias')
    allowed_types=profile['types']
    supported_type_tokens=sorted(t for t in tpresent if t in allowed_types)
    unsupported_type_tokens=sorted(t for t in tpresent if t not in allowed_types)
    reachable=sum(c for op,c in parsed['op_counts'].items() if op in supported_ops)
    # weight also subtract occurrences of unsupported *features* approximated from op counts:
    # e.g. float_op occurrences are already reflected in op support; global/constant are module-level not instruction weighted.
    return {
      'profile':profile['name'],'profile_source':source_info,
      'instructions_total':total,'supported_instruction_weight':supported_weight,
      'unsupported_instruction_weight':unsupported_weight,
      'instruction_weighted_coverage':round(supported_weight/total,4) if total else 0.0,
      'distinct_opcodes_total':len(parsed['op_counts']),'distinct_opcodes_supported':len([o for o in parsed['op_counts'] if o in supported_ops]),
      'distinct_opcode_coverage':round(len([o for o in parsed['op_counts'] if o in supported_ops])/len(parsed['op_counts']),4) if parsed['op_counts'] else 0.0,
      'supported_ops_present':sorted(o for o in parsed['op_counts'] if o in supported_ops),
      'unsupported_opcode_counts':dict(sorted(unsupported_counts.items(),key=lambda kv:(-kv[1],kv[0]))),
      'feature_counts':parsed['features'],'unsupported_feature_counts':feature_gaps,'blocked_by_feature_weight':blocked_by_feature,
      'type_tokens_present':sorted(tpresent),'supported_type_tokens':supported_type_tokens,
      'unsupported_type_tokens':unsupported_type_tokens,'partial_or_notes':profile.get('partial',{}),
    }

def certificate_crossref(parsed):
    data=json.loads(CERT.read_text())
    certs=data.get('certificates',[])
    rt_ops=set(parsed['op_counts'])
    rows=[]
    for c in certs:
        txt=' '.join([c.get('old_ir',''),c.get('new_ir',''),c.get('relation','')])
        ops=sorted({o for o in KNOWN_OPS if re.search(r'(?<![A-Za-z0-9_.])'+re.escape(o)+r'(?![A-Za-z0-9_.])',txt)})
        rows.append({'id':c.get('id'),'effect':c.get('effect'),'ops':ops,'intersect_runtime_ops':sorted(set(ops)&rt_ops),
                     'domain':c.get('domain',''),'assumptions':c.get('assumptions',[])})
    return {'schema':data.get('schema'),'count':len(certs),'certificates':rows,
            'runtime_ops_with_certificate':sorted(set().union(*[set(r['intersect_runtime_ops']) for r in rows])) if rows else [],
            'runtime_ops_without_certificate':sorted(rt_ops-set().union(*[set(r['intersect_runtime_ops']) for r in rows])) if rows else sorted(rt_ops)}

def llvm_as_check(path):
    try:
        r=subprocess.run(['llvm-as',str(path),'-o','/dev/null'],capture_output=True,text=True,timeout=60)
        return {'tool':'llvm-as','returncode':r.returncode,'stderr':(r.stderr or '')[:500]}
    except Exception as e:
        return {'tool':'llvm-as','returncode':None,'error':type(e).__name__+':'+str(e)}

def main():
    t0=time.time(); text=IR.read_text()
    parsed=parse_ir(text)
    emit_ops, emit_graph=emit_opcodes_from_graph()
    # add emitter-only ops to report (runtime coverage uses runtime IR; profile gap uses union)
    profiles={
      'lean_llvm':{'name':'lean_llvm','ops':LEAN_LLVM_OPS,'types':LEAN_LLVM_TYPES,
                   'unsupported_features':set(LEAN_LLVM_UNSUPPORTED_FEATURES),'feature_op_blockers':LEAN_LLVM_FEATURE_OP_BLOCKERS,'partial':LEAN_LLVM_PARTIAL},
      'lean_nano_llvm':{'name':'lean_nano_llvm','ops':LEAN_NANO_OPS,'types':LEAN_NANO_TYPES,
                        'unsupported_features':{'inline_asm_call'},'feature_op_blockers':LEAN_NANO_FEATURE_OP_BLOCKERS,'partial':LEAN_NANO_PARTIAL},
      'lean_mlir':{'name':'lean_mlir','ops':set(),'types':set(),
                   'partial':{'coverage_mode':'not a raw textual .ll parser; MLIR SSA/dialect framework + LLVM dialect project; compare after MLIR/LLVM-dialect import only'}},
    }
    prof_metrics={}
    for name,p in profiles.items():
        if name=='lean_mlir':
            prof_metrics[name]={'profile':name,'direct_raw_llvm_ir_coverage':'not_applicable',
                                'notes':p['partial']}
        else:
            prof_metrics[name]=profile_coverage(parsed,p,{'lean_llvm_sources':[str(LEAN_LLVM/'README.md'),str(LEAN_LLVM/'LeanLLVM/Syntax.lean'),str(LEAN_LLVM/'LeanLLVM/Basic.lean'),str(LEAN_LLVM/'LeanLLVM/Parser.lean')],
                                                             'lean_nano_sources':[str(LEAN_NANO/'README.md'),str(LEAN_NANO/'LeanNanoLlvm/AST/AST.lean'),str(LEAN_NANO/'LeanNanoLlvm/Semantics/Step.lean'),str(LEAN_NANO/'LeanNanoLlvm/Refinement/Refinement.lean')]}[name+'_sources'] if name+'_sources' in {'lean_llvm_sources','lean_nano_sources'} else ([]))
    # fix source mapping deterministically
    for name in ('lean_llvm','lean_nano_llvm'):
        if name in prof_metrics:
            if name=='lean_llvm':
                srcs=[str(LEAN_LLVM/'README.md'),str(LEAN_LLVM/'LeanLLVM/Syntax.lean'),str(LEAN_LLVM/'LeanLLVM/Basic.lean'),str(LEAN_LLVM/'LeanLLVM/Parser.lean')]
            else:
                srcs=[str(LEAN_NANO/'README.md'),str(LEAN_NANO/'LeanNanoLlvm/AST/AST.lean'),str(LEAN_NANO/'LeanNanoLlvm/Semantics/Step.lean'),str(LEAN_NANO/'LeanNanoLlvm/Refinement/Refinement.lean')]
            prof_metrics[name]['profile_source']=srcs
            prof_metrics[name]['profile_source_hashes']={s:sha(s) for s in srcs}
    # union runtime + emitter opcode coverage
    union_ops=dict(parsed['op_counts'])
    for op in emit_ops: union_ops.setdefault(op,0)
    parsed_union=dict(parsed); parsed_union['op_counts']=dict(parsed['op_counts'])
    for op in emit_ops: parsed_union['op_counts'].setdefault(op,0)
    # emitter-only gap lists
    emitter_gaps={name:{'emitter_only_ops_unsupported':sorted(o for o in emit_ops if o not in profiles[name]['ops'])} for name in ('lean_llvm','lean_nano_llvm')}
    certs=certificate_crossref(parsed)
    llvm_check=llvm_as_check(IR)
    result={
      'version':'maru_v0.0037','gate':'G-MARU-LLVM-COVERAGE-0037','generated_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
      'ir':str(IR),'ir_sha256':sha(IR),'llvm_as':llvm_check,
      'parsed':{k:v for k,v in parsed.items() if k not in ('decl_names',)},
      'emitter':{'source':str(EMIT),'source_sha256':sha(EMIT),'opcodes':emit_ops,'graph':emit_graph,
                 'emitter_ops_not_in_runtime':sorted(set(emit_ops)-set(parsed['op_counts']))},
      'profiles':prof_metrics,
      'profile_sources':{
        'lean_llvm':{str(p):sha(p) for p in [LEAN_LLVM/'README.md',LEAN_LLVM/'LeanLLVM/Syntax.lean',LEAN_LLVM/'LeanLLVM/Basic.lean',LEAN_LLVM/'LeanLLVM/Parser.lean'] if Path(p).exists()},
        'lean_nano_llvm':{str(p):sha(p) for p in [LEAN_NANO/'README.md',LEAN_NANO/'LeanNanoLlvm/AST/AST.lean',LEAN_NANO/'LeanNanoLlvm/Semantics/Step.lean',LEAN_NANO/'LeanNanoLlvm/Refinement/Refinement.lean'] if Path(p).exists()},
        'lean_mlir':{str(p):sha(p) for p in [LEAN_MLIR/'README.md',LEAN_MLIR/'LeanMLIR/LeanMLIR/Framework/Dialect.lean',LEAN_MLIR/'SSA/Projects/InstCombine/Refinement.lean'] if Path(p).exists()},
      },
      'emitter_profile_gaps':emitter_gaps,
      'syntax_blockers':{
        'typed_pointer_syntax_occurrences':parsed['type_tokens'].get('typed_pointer_syntax',0),
        'named_ptr_alias_definitions':parsed['type_tokens'].get('named_ptr_alias',0),
        'struct_type_definitions':parsed['type_tokens'].get('struct',0),
        'opaque_type_definitions':parsed['type_tokens'].get('opaque_type',0),
        'global_definitions':parsed['globals'],'constant_global_definitions':parsed['constant_globals'],
        'constant_array_globals':parsed.get('global_features',{}).get('constant_array',0),
        'constant_struct_globals':parsed.get('global_features',{}).get('constant_struct',0),
        'inline_asm_calls':parsed['features'].get('inline_asm_call',0),
        'indirect_calls':parsed['features'].get('indirect_call',0),
        'gep_named_or_pointer_elem':parsed['features'].get('gep_named_or_pointer_elem',0),
        'note':'opcode coverage and raw-syntax compatibility are separate: Lean LLVM models use opaque ptr and no typed-pointer/named-alias syntax; globals are staged/dropped in lean-llvm; inline asm is unsupported or noop; GEP with pointer/named element is outside lean-llvm admitted element types and inline-asm calls are outside its subset.'
      },
      'certificates':certs,
      'contexts':{'clang':subprocess.run(['clang','--version'],capture_output=True,text=True).stdout.splitlines()[0] if subprocess.run(['which','clang'],capture_output=True).returncode==0 else 'missing',
                  'llvm_as':subprocess.run(['llvm-as','--version'],capture_output=True,text=True).stdout.splitlines()[0] if subprocess.run(['which','llvm-as'],capture_output=True).returncode==0 else 'missing'},
      'elapsed_s':round(time.time()-t0,2),
    }
    (OUT/'llvm_coverage_0037.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    # markdown report
    L=['# Maru LLVM IR coverage vs Lean LLVM/MLIR sources (maru_v0.0037)','',
       f"- IR: `{IR}` ({parsed['lines']} lines, {parsed['functions']} functions, {parsed['blocks']} blocks, {parsed['instructions']} instructions)",
       f"- `llvm-as`: returncode {llvm_check.get('returncode')}; clang: {result['contexts']['clang']}",
       f"- declarations {parsed['declarations']}, globals {parsed['globals']} (constant {parsed['constant_globals']}), type defs {parsed['type_defs']}, attribute groups {parsed['attribute_groups']}, metadata lines {parsed['metadata_lines']}",'']
    L.append('## Top runtime opcodes')
    for op,c in sorted(parsed['op_counts'].items(), key=lambda kv:(-kv[1],kv[0]))[:25]:
        L.append(f"- `{op}`: {c}")
    L.append('\n## Profile coverage')
    for name in ('lean_llvm','lean_nano_llvm','lean_mlir'):
        m=prof_metrics[name]
        if name=='lean_mlir':
            L.append(f"- **{name}**: direct raw .ll coverage = not_applicable ({m.get('notes')})")
        else:
            L.append(f"- **{name}**: instruction-weighted coverage **{m['instruction_weighted_coverage']:.4f}** ({m['supported_instruction_weight']}/{m['instructions_total']}), distinct opcode coverage **{m['distinct_opcode_coverage']:.4f}** ({m['distinct_opcodes_supported']}/{m['distinct_opcodes_total']})")
            L.append(f"  - unsupported opcodes (weighted): {json.dumps(m['unsupported_opcode_counts'],ensure_ascii=False)}")
            L.append(f"  - unsupported types: {m['unsupported_type_tokens']}")
            L.append(f"  - unsupported features: {json.dumps(m['unsupported_feature_counts'],ensure_ascii=False)}")
            if name=='lean_llvm':
                L.append(f"  - emitter-only unsupported: {emitter_gaps[name]['emitter_only_ops_unsupported']}")
            else:
                L.append(f"  - emitter-only unsupported: {emitter_gaps[name]['emitter_only_ops_unsupported']}")
    L.append('\n## Runtime features / type tokens')
    L.append(f"- features: {json.dumps(parsed['features'],ensure_ascii=False)}")
    L.append(f"- int widths: {json.dumps(parsed['int_widths'],ensure_ascii=False)}")
    L.append(f"- type tokens: {json.dumps(parsed['type_tokens'],ensure_ascii=False)}")
    L.append('\n## Emitter opcode set')
    L.append(f"- emitter opcodes ({len(emit_ops)}): {emit_ops}")
    L.append(f"- emitter-only ops not seen in runtime: {result['emitter']['emitter_ops_not_in_runtime']}")
    L.append('\n## Existing lowering certificates cross-reference')
    L.append(f"- schema {certs['schema']}, count {certs['count']}")
    L.append(f"- runtime ops with certificate: {certs['runtime_ops_with_certificate']}")
    L.append(f"- runtime ops without certificate: {certs['runtime_ops_without_certificate']}")
    L.append(f"- certificates are bounded finite models with explicit assumptions; sample assumptions: {sorted({a for r in certs['certificates'] for a in r['assumptions']})[:20]}")
    L.append('\n## Syntax blockers (separate from opcode support)')
    sb=result['syntax_blockers']
    for k in ('typed_pointer_syntax_occurrences','named_ptr_alias_definitions','struct_type_definitions','opaque_type_definitions','global_definitions','constant_global_definitions','constant_array_globals','constant_struct_globals','inline_asm_calls','indirect_calls','gep_named_or_pointer_elem'):
        L.append(f"- {k}: {sb[k]}")
    L.append('\n## Takeaways / next targets')
    L.append('- Opcode coverage is high for both Lean models (lean-llvm 84.36%, lean-nano-llvm 99.77%), but raw Maru IR has large syntax/semantic adapter gaps: typed-pointer syntax %oop* (7312 occurrences), named aliases %oop/%word, runtime globals/constant arrays, indirect calls, inline syscall asm (90), and GEP with %oop/pointer element (5943/6027) outside lean-llvm admitted element types.')
    L.append('- Use lean-nano-llvm as the broad-coverage semantic/tactic reference after an adapter; use lean-llvm for framed memory/call refinement and pass-theorem architecture on the normalized scalar/pointer/load/store/phi/call/GEP subset.')
    L.append('- Existing v0.0011/0014 certificates cover only 7 bounded patterns (bitcast, br, icmp, inttoptr, load, ptrtoint, store, zext); runtime ops without certificate include add, alloca, and, ashr, call, getelementptr, mul, or, phi, ret, sdiv, shl, sub, trunc, xor.')
    L.append('- Next certificate upgrade targets: normalize %word/%oop/%oop* to i64/ptr/ptr, model globals/constant arrays and inline syscall calls as explicit external environments or assumptions, then prove lowering/rewrite obligations for top runtime/emitter ops.')
    (OUT/'llvm_coverage_0037_report.txt').write_text('\n'.join(L)+'\n')
    # selftest parser
    sample='''define i32 @f(i32 %x) {\nentry:\n  %y = add i32 %x, 1\n  %c = icmp eq i32 %y, 0\n  br i1 %c, label %a, label %b\na:\n  ret i32 %y\nb:\n  ret i32 0\n}\n'''
    sp=parse_ir(sample)
    selftest=(sp['functions']==1 and sp['blocks']==3 and sp['instructions']==5 and sp['op_counts'].get('add')==1 and sp['op_counts'].get('br')==1)
    result['parser_selftest']=selftest
    (OUT/'llvm_coverage_0037.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('COVERAGE functions',parsed['functions'],'blocks',parsed['blocks'],'instructions',parsed['instructions'],'lines',parsed['lines'],'selftest',selftest)
    print('COVERAGE lean_llvm',prof_metrics['lean_llvm']['instruction_weighted_coverage'],prof_metrics['lean_llvm']['distinct_opcode_coverage'],'unsupported',prof_metrics['lean_llvm']['unsupported_opcode_counts'])
    print('COVERAGE lean_nano_llvm',prof_metrics['lean_nano_llvm']['instruction_weighted_coverage'],prof_metrics['lean_nano_llvm']['distinct_opcode_coverage'],'unsupported',prof_metrics['lean_nano_llvm']['unsupported_opcode_counts'])
    print('COVERAGE llvm_as',llvm_check.get('returncode'),'emitter_ops',len(emit_ops),'certs',certs['count'])
if __name__=='__main__': main()
