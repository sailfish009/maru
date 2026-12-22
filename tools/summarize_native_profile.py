#!/usr/bin/env python3
"""Summarize native PC samples (SIGPROF 1ms) by symbol category."""
import bisect, collections, struct, subprocess, sys
binp, samples_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
data = open(samples_p, 'rb').read()
addrs = struct.unpack('<%dQ' % (len(data)//8), data)
out = subprocess.check_output(['nm', '-n', binp], text=True)
syms = []
for l in out.splitlines():
    p = l.split()
    if len(p) >= 3 and p[1] in 'Tt':
        syms.append((int(p[0], 16), p[2]))
syms.sort()
addresses = [x[0] for x in syms]
c = collections.Counter()
for a in addrs:
    i = bisect.bisect_right(addresses, a) - 1
    c[syms[i][1] if i >= 0 else '?'] += 1
tot = len(addrs)
def cat(n):
    if n.startswith('m_gc/'): return 'GC'
    if n in ('m_eval.code','m_eval-all.code','m_eval/with-call-frame.code',
             'm_%new-call-frame.code','m_apply.code','m_apply/expr.code',
             'm_type-of.code','m_base-context.code') or n.startswith('m_expand') or n.startswith('m_encode'):
        return 'eval_core_and_frames'
    if n.endswith('/evaluator-stub.code'): return 'primitive_eval_stubs'
    if n.startswith('m_run-program') or n == 'memset': return 'io_and_memset'
    if n.startswith('m_fn'): return 'lambdas'
    return 'other_compiled_helpers'
cats = collections.Counter()
for k, v in c.items(): cats[cat(k)] += v
lines = ['PROFILE-NATIVE total_samples %d interval_us 1000' % tot]
for k, v in cats.most_common():
    lines.append('PROFILE-CAT %s %d %.2fpct' % (k, v, 100.0*v/tot))
for k, v in c.most_common(30):
    lines.append('PROFILE-TOP %s %d %.2fpct' % (k, v, 100.0*v/tot))
open(out_p, 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines[:12]))
