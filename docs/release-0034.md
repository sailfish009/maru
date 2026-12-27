# maru v0.0034 — VeIR Language Dialect v0 (typed semantic frames)

Base `maru_v0.0033`; reference untouched; core `veir-ir.l` byte-identical to v0.0029. New `src/maru/source/veir-lang.l` loaded after `veir-meta.l` in `channel.lst` and compiler-image build.

## Components

- **Language op registry**: `define-lang-op` macro -> `ln-op-put`; registered `ln.frame`, `ln.parse`, `ln.bind`, `ln.check`, `ln.slot-write`, `ln.slot-read`, `ln.emit`, `ln.retract` (8 ops).
- **Token -> typed semantic frame**: `ln-words` normalization + `ln-parse-tokens` extracting intent (statement/query/request/greeting/recall), actor (user/agent), verb, object, time (past/present/future/none), negation (0/1), bindings. Example `"i ate toast yesterday"` -> `(ln-frame 1 statement user eat toast past 0 ((obj toast)))`; `"i did not eat toast yesterday"` -> neg=1; `"what did i eat"` -> query/object=any.
- **Total frame verifier** `ln-check-frame`: validates tag/arity/id/intent/actor/verb/object/time/neg/binding types; reasons `bad_arity`, `bad_id`, `bad_intent`, `bad_actor`, `bad_verb`, `bad_object`, `bad_time`, `bad_neg`, `bad_binding`.
- **Certified lowering**: `ln-cert` + independent `ln-verify-cert`; `ln-emit` returns `action` string containing intent/actor/verb/object/time/neg/cert=cert-ok or `abstain` with reason; tampered certificate -> `cert-error|field_mismatch`.
- **Slot memory**: `ln-slot-put`/`ln-slot-read`/`ln-slot-retract` with latest-wins overwrite/correction and deterministic missing->`none`.

## Gate `G-MARU-VEIR-LANG-0034`: 38/38 PASS

Command `./verify.sh`; manifest `5e66c155435e468fca89903087a91766a57d01cc3a54cf3059aaaf6d93d3ce5a`; suite `V0034-MARU-LANG-ALL-PASS`. Runtime built and self-host fixed point generation 2 PASS (`out/selfhost_0034.log`).

Observed: 8 ops listed; frame1/2/3 check and emit/cert/cert-tamper; badintent/badverb/badneg/badarity reasons; slot write toast -> read toast -> overwrite rice -> read rice -> retract -> read none; v0033 meta3 regression and v0029 core regression pass; deterministic replay/manifest hashes pass.

## Limits

- v0 token parser is deterministic keyword/pattern based, not full NL parser; object extraction and intent taxonomy are small.
- Frames are Maru Lisp records, not yet first-class VeIR core scalar values or lowered to DLM grammar profile; DLM integration/response planner linkage is future work.
- Slot memory is flat name->value with latest-wins/retract; no multi-turn temporal decay or general record types yet.
