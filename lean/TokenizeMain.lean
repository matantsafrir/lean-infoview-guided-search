import Lean

open Lean

structure TokenRange where
  startByte : Nat
  endByte : Nat
  deriving BEq, ToJson

partial def tokenRanges (stx : Syntax) : Array TokenRange := Id.run do
  let mut ranges := #[]
  for child in stx.topDown do
    match child with
    | .atom info _ | .ident info _ _ _ =>
      if let some range := info.getRange? (canonicalOnly := true) then
        if range.start < range.stop then
          ranges := ranges.push {
            startByte := range.start.byteIdx
            endByte := range.stop.byteIdx
          }
    | _ => pure ()
  return (ranges.qsort fun left right =>
    left.startByte < right.startByte ||
      (left.startByte == right.startByte && left.endByte < right.endByte)
  ).toList.eraseDups.toArray

unsafe def main : IO UInt32 := do
  Lean.enableInitializersExecution
  Lean.initSearchPath (← Lean.findSysroot)
  let environment ← Lean.importModules
    #[{ module := `Mathlib.Data.Set.Basic }]
    {}
    (trustLevel := 1024)
    (loadExts := true)
  let stdin ← IO.getStdin
  let payload ← stdin.readToEnd
  let sources : Array String ← IO.ofExcept do
    fromJson? (← Json.parse payload)
  let mut results := #[]
  for source in sources do
    match Lean.Parser.runParserCategory environment `term source with
    | .error message =>
      IO.eprintln message
      return 1
    | .ok stx =>
      results := results.push (tokenRanges stx)
  IO.println (toJson results).compress
  return 0
