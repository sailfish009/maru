import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "declare ptr @ext(ptr)\n@alias_ext = alias ptr (ptr), ptr @ext\n@alias_ext2 = alias ptr (ptr), ptr @alias_ext\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let defNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (LeanNanoLlvm.AST.RawId.toString d.prototype.name)
        | _ => none
      IO.println s!"AUTO_FORWARD_DEFS defs={defNames.length} names={String.intercalate "," defNames} alias_ext={defNames.contains "alias_ext"} alias_ext2={defNames.contains "alias_ext2"}"
  | .error e => IO.println s!"PARSE_ERR {e}"
