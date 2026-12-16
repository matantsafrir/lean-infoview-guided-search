import Lean.Server.Test.Runner

open Lean Lean.Lsp Lean.JsonRpc

namespace IncrementalPrefix

open Lean.Server.Test.Runner

structure Step where
  append : String
  position : Lsp.Position
  deriving FromJson, Inhabited

structure Document where
  path : String
  initialText : String
  steps : Array Step
  deriving FromJson, Inhabited

def collectDiagnostics : RunnerM (Array Lsp.Diagnostic) := do
  let state ← get
  let notification? ←
    Ipc.collectDiagnostics state.requestNo state.uri (state.versionNo - 1)
  advanceRequestNo
  return notification?.map (·.param.diagnostics) |>.getD #[]

def queryGoals : RunnerM Client.InteractiveGoals := do
  let state ← get
  let params : Lsp.PlainGoalParams := {
    textDocument := { uri := state.uri }
    position := state.pos
  }
  let goals? ← rpcRequest
    `Lean.Widget.getInteractiveGoals params (Option Client.InteractiveGoals)
  match goals? with
  | none => return { goals := #[] }
  | some goals => return Client.InteractiveGoals.normalize goals |>.run {}

def appendText (text : String) (newPosition : Lsp.Position) : RunnerM Unit := do
  let state ← get
  let params : DidChangeTextDocumentParams := {
    textDocument := {
      uri := state.uri
      version? := state.versionNo
    }
    contentChanges := #[
      TextDocumentContentChangeEvent.rangeChange {
        start := state.pos
        «end» := state.pos
      } text
    ]
  }
  Ipc.writeNotification ⟨"textDocument/didChange", toJson params⟩
  advanceVersionNo
  modify fun state => {
    state with
    pos := newPosition
    synced := false
    rpcSessionId := none
  }

def processDocuments (documents : Array Document) : RunnerM Unit := do
  let mut documentIndex := 0
  for document in documents do
    if document.steps.isEmpty then
      throw <| IO.userError "incremental document has no steps"
    let uri := System.Uri.pathToUri document.path
    let initialPosition := document.steps[0]!.position
    modify fun state => {
      state with
      uri
      synced := true
      rpcSessionId := none
      versionNo := 2
      pos := initialPosition
    }
    Ipc.writeNotification ⟨"textDocument/didOpen", {
      textDocument := {
        uri
        languageId := "lean"
        version := 1
        text := document.initialText
      } : DidOpenTextDocumentParams
    }⟩

    let mut stepIndex := 0
    for step in document.steps do
      if stepIndex > 0 then
        appendText step.append step.position
      let diagnostics ← collectDiagnostics
      setSynced
      let goals ← queryGoals
      let output := Json.mkObj [
        ("document", toJson documentIndex),
        ("step", toJson stepIndex),
        ("diagnostics", toJson diagnostics),
        ("goals", toJson goals.goals),
      ]
      IO.println output.compress
      stepIndex := stepIndex + 1

    Ipc.writeNotification ⟨"textDocument/didClose", {
      textDocument := { uri } : DidCloseTextDocumentParams
    }⟩
    documentIndex := documentIndex + 1

  Ipc.shutdown (← get).requestNo
  discard <| Ipc.waitForExit

unsafe def run (documents : Array Document) : IO Unit := do
  Ipc.runWith "lake" #["serve", "--", "-DstderrAsMessages=false", "-Dexperimental.module=true"] do
    let initializationOptions? := some {
      hasWidgets? := some true
      logCfg? := none
    }
    let capabilities := {
      textDocument? := some {
        completion? := some {
          completionItem? := some {
            insertReplaceSupport? := true
          }
        }
      }
      lean? := some {
        incrementalDiagnosticSupport? := some true
        silentDiagnosticSupport? := some true
        rpcWireFormat? := some .v1
      }
    }
    Ipc.writeRequest ⟨0, "initialize", {
      initializationOptions?
      capabilities
      : InitializeParams
    }⟩
    let _ ← Ipc.readResponseAs 0 InitializeResult
    Ipc.writeNotification ⟨"initialized", InitializedParams.mk⟩

    let firstUri := System.Uri.pathToUri documents[0]!.path
    let initialState : RunnerState := {
      uri := firstUri
      synced := true
      rpcSessionId := none
      lineNo := 0
      lastActualLineNo := 0
      pos := ⟨0, 0⟩
      method := ""
      params := ""
      versionNo := 2
      requestNo := 1
    }
    RunnerM.run (init := initialState) <| processDocuments documents

unsafe def runMain : IO UInt32 := do
  let stdin ← IO.getStdin
  let payload ← stdin.readToEnd
  let documents : Array Document ← IO.ofExcept do
    fromJson? (← Json.parse payload)
  if documents.isEmpty then
    IO.eprintln "incremental extraction requires at least one document"
    return 1
  run documents
  return 0

end IncrementalPrefix

unsafe def main : IO UInt32 := IncrementalPrefix.runMain
