import Corpus.Frontend
import Corpus.SourceSyntax

open Lean Lean.Elab

namespace ContextCommands

structure InputFile where
  path : String
  module : Name
  deriving FromJson

structure TokenRange where
  startByte : Nat
  endByte : Nat
  deriving BEq, ToJson

structure DeclarationRecord where
  name : Option String
  kind : String
  startByte : Nat
  endByte : Nat
  proofKind : Option String
  proofStartByte : Option Nat
  proofEndByte : Option Nat
  proofSource : Option String
  proofTokens : Array TokenRange
  deriving ToJson

structure CommandRecord where
  kind : String
  startByte : Nat
  endByte : Nat
  source : String
  declarations : Array DeclarationRecord
  deriving ToJson

structure FileRecord where
  path : String
  module : String
  headerSource : String
  hasErrors : Bool
  errors : Array String
  commands : Array CommandRecord
  deriving ToJson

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

def proofKindName : Corpus.SourceSyntax.DeclValueKind → String
  | .simple => "simple"
  | .equations => "equations"
  | .whereBody => "where_body"

def declarationRecord? (source : String) (stx : Syntax) : Option DeclarationRecord := do
  let range ← stx.getRange?
  let name := (Corpus.SourceSyntax.declarationId? stx).map fun declarationId =>
    declarationId[0].getId.toString
  let proof := Corpus.SourceSyntax.proofReplacementRange? stx
  let proofRange := proof.map (·.2)
  let proofTokens := match proof, Corpus.SourceSyntax.declarationValue? stx with
    | some (_, proofRange), some (_, value) =>
      (tokenRanges value).filter fun token =>
        proofRange.start.byteIdx ≤ token.startByte &&
          token.endByte ≤ proofRange.stop.byteIdx
    | _, _ => #[]
  let kind :=
    if stx.getKind == ``Lean.Parser.Command.declaration then
      (Corpus.SourceSyntax.innerDeclarationSyntax stx).getKind.toString
    else
      stx.getKind.toString
  return {
    name
    kind
    startByte := range.start.byteIdx
    endByte := range.stop.byteIdx
    proofKind := proof.map fun (kind, _) => proofKindName kind
    proofStartByte := proofRange.map (·.start.byteIdx)
    proofEndByte := proofRange.map (·.stop.byteIdx)
    proofSource := proofRange.map fun proofRange =>
      String.Pos.Raw.extract source proofRange.start proofRange.stop
    proofTokens
  }

def commandRecord? (source : String) (stx : Syntax) : Option CommandRecord := do
  let range ← stx.getRange?
  let commandSource :=
    String.Pos.Raw.extract source range.start range.stop
  let mut declarations :=
    Corpus.SourceSyntax.declarationNodes stx |>.filterMap (declarationRecord? source)
  if declarations.isEmpty &&
      (Corpus.SourceSyntax.declarationId? stx).isSome &&
      (Corpus.SourceSyntax.proofRange? stx).isSome then
    if let some declaration := declarationRecord? source stx then
      declarations := #[declaration]
  return {
    kind := stx.getKind.toString
    startByte := range.start.byteIdx
    endByte := range.stop.byteIdx
    source := commandSource
    declarations
  }

unsafe def processFile
    (importLock : Corpus.Frontend.ImportLock)
    (input : InputFile) : IO FileRecord := do
  let absolutePath ← IO.FS.realPath input.path
  let source ← IO.FS.readFile absolutePath
  -- Mathlib expects asynchronous declaration elaboration. Keeping this path in
  -- sync with InventoryMain avoids false source errors in modules that rely on
  -- normal Mathlib frontend behavior.
  let opts := Elab.async.set ({} : Options) true
  let inputContext := Parser.mkInputContext source absolutePath.toString
  let (header, parserState, headerMessages) ← Parser.parseHeader inputContext
  let (env, messages) ← importLock.atomically do
    Lean.enableInitializersExecution
    processHeader (header := header) (opts := opts) (messages := headerMessages)
      (inputCtx := inputContext) (trustLevel := 1024) (mainModule := input.module)
  let commandState := Command.mkState env messages opts
  let result ← IO.processCommands inputContext parserState commandState
  let mut errors := #[]
  for message in result.commandState.messages.reportedPlusUnreported do
    if message.severity matches .error then
      errors := errors.push (← message.toString)
  return {
    path := absolutePath.toString
    module := input.module.toString
    headerSource := String.Pos.Raw.extract source 0 parserState.pos
    hasErrors := !errors.isEmpty
    errors
    commands := result.commands.filterMap (commandRecord? source)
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

end ContextCommands

unsafe def main : IO UInt32 := ContextCommands.runMain
