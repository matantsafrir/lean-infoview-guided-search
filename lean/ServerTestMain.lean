import Lean.Server.Test.Runner

unsafe def main (args : List String) : IO Unit :=
  Lean.Server.Test.Runner.main args
