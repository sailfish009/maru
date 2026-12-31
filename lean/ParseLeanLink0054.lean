import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let aStr := "declare ptr @ext(ptr)\n@alias_ext = alias ptr (ptr), ptr @ext\n"
  let bStr := "define ptr @ext(ptr %x) {\nentry:\n  %r = inttoptr i64 42 to ptr\n  ret ptr %r\n}\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule aStr, LeanNanoLlvm.AST.Parser.parseLlvmModule bStr with
  | .ok ma, .ok mb =>
      let linked : LeanNanoLlvm.AST.Parser.ParsedModule := {
        topLevel := { entities := ma.topLevel.entities ++ mb.topLevel.entities }
        dataLayout := ma.dataLayout
        aliasRecords := ma.aliasRecords
        aliasTypes := ma.aliasTypes
      }
      let top := LeanNanoLlvm.Run.augmentAliases linked
      let defNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (LeanNanoLlvm.AST.RawId.toString d.prototype.name)
        | _ => none
      IO.println s!"LINK_LEAN alias_ext_def={defNames.contains "alias_ext"} ext_def={defNames.contains "ext"} total_defs={defNames.length}"
  | _, _ => IO.println "LINK_LEAN_ERR parse"
