import Corpus.Frontend
import Corpus.SourceSyntax

open Lean Lean.Elab

namespace Inventory

structure InputFile where
  path : String
  module : Name
  deriving FromJson

structure DeclarationRecord where
  name : Option String
  kind : String
  startByte : Nat
  endByte : Nat
  proofStartByte : Option Nat
  proofEndByte : Option Nat
  proofSource : Option String
  tokenCount : Option Nat
  deriving ToJson

structure FileRecord where
  path : String
  module : String
  hasErrors : Bool
  errors : Array String
  declarations : Array DeclarationRecord
  deriving ToJson

structure TokenRange where
  startByte : Nat
  endByte : Nat
  deriving BEq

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

def declarationRecord? (source : String) (stx : Syntax) : Option DeclarationRecord := do
  let range ← stx.getRange?
  let name := (Corpus.SourceSyntax.declarationId? stx).map fun declarationId =>
    declarationId[0].getId.toString
  let kind :=
    if stx.getKind == ``Lean.Parser.Command.declaration then
      (Corpus.SourceSyntax.innerDeclarationSyntax stx).getKind.toString
    else
      stx.getKind.toString
  let proofRange := (Corpus.SourceSyntax.proofReplacementRange? stx).map (·.2)
  let proofSyntax := (Corpus.SourceSyntax.declarationValue? stx).map (·.2)
  return {
    name
    kind
    startByte := range.start.byteIdx
    endByte := range.stop.byteIdx
    proofStartByte := proofRange.map (·.start.byteIdx)
    proofEndByte := proofRange.map (·.stop.byteIdx)
    proofSource := proofRange.map fun proofRange =>
      String.Pos.Raw.extract source proofRange.start proofRange.stop
    tokenCount := match proofSyntax, proofRange with
      | some proofSyntax, some proofRange => some <|
        (tokenRanges proofSyntax |>.filter fun token =>
          proofRange.start.byteIdx ≤ token.startByte &&
            token.endByte ≤ proofRange.stop.byteIdx).size
      | _, _ => none
  }

def declarationRecords (source : String) (stx : Syntax) : Array DeclarationRecord := Id.run do
  let mut declarations :=
    Corpus.SourceSyntax.declarationNodes stx |>.filterMap (declarationRecord? source)
  if declarations.isEmpty &&
      (Corpus.SourceSyntax.declarationId? stx).isSome &&
      (Corpus.SourceSyntax.proofRange? stx).isSome then
    if let some declaration := declarationRecord? source stx then
      declarations := #[declaration]
  return declarations

unsafe def processFile
    (importLock : Corpus.Frontend.ImportLock)
    (input : InputFile) : IO FileRecord := do
  let absolutePath ← IO.FS.realPath input.path
  let source ← IO.FS.readFile absolutePath
  -- Mathlib's module system expects normal asynchronous declaration elaboration.
  -- The inventory only consumes the parsed command syntax returned after Lean has
  -- processed the file; it does not use the final environment or proof terms.
  let opts := Elab.async.set ({} : Options) true
  let inputCtx := Parser.mkInputContext source absolutePath.toString
  let (header, parserState, headerMessages) ← Parser.parseHeader inputCtx
  let (env, messages) ← importLock.atomically do
    Lean.enableInitializersExecution
    processHeader (header := header) (opts := opts) (messages := headerMessages)
      (inputCtx := inputCtx) (trustLevel := 1024) (mainModule := input.module)
  let commandState := Command.mkState env messages opts
  let result ← IO.processCommands inputCtx parserState commandState
  let mut errors := #[]
  for message in result.commandState.messages.reportedPlusUnreported do
    if message.severity matches .error then
      errors := errors.push (← message.toString)
  return {
    path := absolutePath.toString
    module := input.module.toString
    hasErrors := !errors.isEmpty
    errors
    declarations := result.commands.flatMap (declarationRecords source)
  }

unsafe def runMain : IO UInt32 := do
  let stdin ← IO.getStdin
  let payload ← stdin.readToEnd
  let inputs : Array InputFile ← IO.ofExcept do
    fromJson? (← Json.parse payload)
  Corpus.Frontend.initFrontend
  let importLock : Corpus.Frontend.ImportLock ← Std.Mutex.new ()
  for input in inputs do
    let record ← processFile importLock input
    IO.println (toJson record).compress
  return 0

end Inventory

unsafe def main : IO UInt32 := Inventory.runMain
