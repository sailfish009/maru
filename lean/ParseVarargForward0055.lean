import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "declare i64 @ext_var(i64, ...)\n@alias_var = alias i64 (i64, ...), ptr @ext_var\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let defs : List LeanNanoLlvm.AST.Definition := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d
        | _ => none
      let names := defs.map fun d =>
        let p := LeanNanoLlvm.AST.Definition.prototype d
        LeanNanoLlvm.AST.RawId.toString (LeanNanoLlvm.AST.Declaration.name p)
      let vararg := defs.any fun d =>
        let p := LeanNanoLlvm.AST.Definition.prototype d
        match LeanNanoLlvm.AST.Declaration.type p with
        | .function _ _ true => true
        | _ => false
      IO.println s!"VARARG_FORWARD alias_var={names.contains "alias_var"} defs={names.length} vararg_type={vararg}"
  | .error e => IO.println s!"PARSE_ERR {e}"
