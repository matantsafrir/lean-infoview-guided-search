import Mathlib.Data.Set.Basic

namespace InfoviewFixtures

theorem and_swap {p q : Prop} (h : p ∧ q) : q ∧ p := by
  rcases h with ⟨hp, hq⟩
  constructor
  · exact hq
  · exact hp

theorem not_of_imp_not {p q : Prop} (h : p → q) (hnq : ¬q) : ¬p := by
  intro hp
  apply hnq
  exact h hp

theorem subset_trans {α : Type*} {s t u : Set α}
    (hst : s ⊆ t) (htu : t ⊆ u) : s ⊆ u := by
  intro x hx
  exact htu (hst hx)

theorem inter_comm {α : Type*} {s t : Set α} : s ∩ t = t ∩ s := by
  ext x
  constructor
  · intro hx
    exact ⟨hx.2, hx.1⟩
  · intro hx
    exact ⟨hx.2, hx.1⟩

end InfoviewFixtures
