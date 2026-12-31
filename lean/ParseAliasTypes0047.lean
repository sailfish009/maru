import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s ← IO.FS.readFile "/research/maru_v0.0071/out/maru_socket_normalized_0039.ll"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d.prototype.name
        | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some d.name
        | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.global g => some g.name
        | _ => none
      let als := pm.aliasRecords.map fun (a,b) => (LeanNanoLlvm.AST.RawId.toString a, LeanNanoLlvm.AST.RawId.toString b)
      let pairStr := String.intercalate "," (als.map fun (a,b) => a ++ ":" ++ b)
      IO.println s!"FULL_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} aliases={pm.aliasRecords.length} alias_types={pm.aliasTypes.length} tokens={pm.tokens.size} alias_pairs={pairStr}"
      let defs2 : List (RawId × LlvmType) := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (d.prototype.name, d.prototype.type)
        | _ => none
      let rows := pm.aliasTypes.map fun (a, ty) =>
        match pm.aliasRecords.find? (fun (p : RawId × RawId) => p.1 == a) with
        | some (_, tgt) =>
          match defs2.find? (fun (p : RawId × LlvmType) => p.1 == tgt) with
          | some (_, tty) => (a, tgt, ty == tty)
          | none => (a, tgt, false)
        | none => (a, a, false)
      let sigOk := rows.all fun (r : RawId × RawId × Bool) => r.2.2
      let conns := rows.map fun (r : RawId × RawId × Bool) =>
        LeanNanoLlvm.AST.RawId.toString r.1 ++ ":" ++ LeanNanoLlvm.AST.RawId.toString r.2.1 ++ ":" ++ toString r.2.2
      IO.println s!"ALIAS_SIG sig_ok={sigOk} details={String.intercalate "," conns}"
  | .error e => IO.println s!"FULL_PARSE_ERR {e}"
