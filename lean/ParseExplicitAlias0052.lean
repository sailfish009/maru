import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "declare ptr @ext(ptr)\n@alias_ext = alias ptr (ptr), ptr @ext\ndefine ptr @alias_ext(ptr %a0) {\nentry:\n  %r = call ptr @ext(ptr %a0)\n  ret ptr %r\n}\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let defNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (LeanNanoLlvm.AST.RawId.toString d.prototype.name)
        | _ => none
      let cnt := defNames.count "alias_ext"
      IO.println s!"EXPLICIT_ALIAS_DEFS alias_ext_count={cnt} total_defs={defNames.length}"
  | .error e => IO.println s!"PARSE_ERR {e}"
