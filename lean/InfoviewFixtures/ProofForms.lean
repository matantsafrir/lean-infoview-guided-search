namespace InfoviewFixtures.ProofForms

theorem tacticProof : True := by
  trivial

theorem directTermProof : True := True.intro

theorem equationProof : ∀ n : Nat, n = n
  | _ => rfl

theorem whereBodyProof : True ∧ True where
  left := True.intro
  right := True.intro

end InfoviewFixtures.ProofForms
