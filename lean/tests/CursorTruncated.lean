import Mathlib.Data.Set.Basic

example {p q : Prop} (h : p ∧ q) : q ∧ p := by
  rcases h with ⟨hp, hq⟩
  constructor
  ·
 --^ goals
