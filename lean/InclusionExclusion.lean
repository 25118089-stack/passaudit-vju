-- CHƯA BIÊN DỊCH. Cần Mathlib.
import Mathlib

open Finset

variable {α : Type*} [Fintype α] [DecidableEq α] {m l : ℕ}

/-- Số xâu độ dài l không dùng ký tự nào trong B. -/
theorem card_avoid (B : Finset α) :
    (Fintype.piFinset fun _ : Fin l => Bᶜ).card = (Fintype.card α - B.card) ^ l := by
  simp [Fintype.card_piFinset, card_compl]

/-- Bù trừ: S i là tập xâu "thiếu lớp i". -/
theorem card_all_classes (S : Fin m → Finset (Fin l → α)) :
    ((univ.inf fun i => (S i)ᶜ).card : ℤ)
      = ∑ t ∈ (univ : Finset (Fin m)).powerset, (-1 : ℤ) ^ t.card * (t.inf S).card :=
  inclusion_exclusion_card_inf_compl univ S
