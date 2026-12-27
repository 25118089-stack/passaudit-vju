module

public import Mathlib

open Finset

public section

variable {α : Type*} [Fintype α] [DecidableEq α]

/-- Số xâu độ dài `l` trên `α` không dùng ký tự nào trong `B`. -/
theorem card_avoid (B : Finset α) (l : ℕ) :
    (Fintype.piFinset (fun _ : Fin l => Bᶜ)).card =
      (Fintype.card α - B.card) ^ l := by
  simp [Fintype.card_piFinset, card_compl]

/-- Các xâu độ dài `l` chứa ít nhất một ký tự của mỗi lớp `C j`. -/
noncomputable def goodStrings {m : ℕ} (C : Fin m → Finset α) (l : ℕ) :
    Finset (Fin l → α) := by
  classical
  exact Finset.univ.filter fun w => ∀ j : Fin m, ∃ i : Fin l, w i ∈ C j

@[simp]
lemma mem_goodStrings {m : ℕ} {C : Fin m → Finset α} {l : ℕ} {w : Fin l → α} :
    w ∈ goodStrings C l ↔ ∀ j : Fin m, ∃ i : Fin l, w i ∈ C j := by
  classical
  simp [goodStrings]

/-- Các xâu độ dài `l` không chứa ký tự nào của lớp `C j`. -/
def missingClass {m : ℕ} (C : Fin m → Finset α) (j : Fin m) (l : ℕ) :
    Finset (Fin l → α) :=
  Fintype.piFinset fun _ : Fin l => (C j)ᶜ

lemma goodStrings_eq_inf {m : ℕ} (C : Fin m → Finset α) (l : ℕ) :
    goodStrings C l =
      Finset.univ.inf fun j : Fin m => (missingClass C j l)ᶜ := by
  classical
  ext w
  rw [mem_goodStrings, Finset.mem_inf]
  simp [missingClass]

/-- Giao của các tập "thiếu lớp `j`" với `j ∈ t` là tập xâu tránh hợp
`⋃ j ∈ t, C j`; do các lớp đôi một rời nhau, cỡ hợp bằng tổng cỡ. -/
lemma inter_missingClass_card {m : ℕ} (C : Fin m → Finset α)
    (hC : ∀ i j : Fin m, i ≠ j → Disjoint (C i) (C j))
    (t : Finset (Fin m)) (l : ℕ) :
    (t.inf fun j : Fin m => missingClass C j l).card =
      (Fintype.card α - ∑ j ∈ t, (C j).card) ^ l := by
  classical
  have hset : (t.inf fun j : Fin m => missingClass C j l) =
      Fintype.piFinset (fun _ : Fin l => (t.biUnion C)ᶜ) := by
    ext w
    simp only [mem_inf, missingClass, Fintype.mem_piFinset, mem_compl,
      mem_biUnion]
    constructor
    · intro h i ⟨j, hj, hwi⟩
      exact h j hj i hwi
    · intro h j hj i hi
      exact h i ⟨j, hj, hi⟩
  have hcard : (t.biUnion C).card = ∑ j ∈ t, (C j).card := by
    refine Finset.card_biUnion ?_
    intro i hi j hj hij
    exact hC i j hij
  rw [hset, card_avoid (t.biUnion C) l, hcard]

/-- Định lý bù trừ cho `m` lớp ký tự đôi một rời nhau:
số xâu độ dài `l` chứa đủ mọi lớp là
`∑_{t ⊆ Fin m} (-1)^{|t|} (|Σ| - ∑_{j ∈ t} |C j|)^l`. -/
theorem card_all_classes_disjoint {m : ℕ} (C : Fin m → Finset α)
    (hC : ∀ i j : Fin m, i ≠ j → Disjoint (C i) (C j)) (l : ℕ) :
    ((goodStrings C l).card : ℤ) =
      ∑ t ∈ (Finset.univ : Finset (Fin m)).powerset,
        (-1 : ℤ) ^ t.card *
          (((Fintype.card α - ∑ j ∈ t, (C j).card) ^ l : ℕ) : ℤ) := by
  classical
  rw [goodStrings_eq_inf]
  have h := inclusion_exclusion_card_inf_compl (Finset.univ : Finset (Fin m))
    (fun j : Fin m => missingClass C j l)
  rw [h]
  refine Finset.sum_congr rfl ?_
  intro t ht
  rw [inter_missingClass_card C hC t l]

/-- Dạng tổng quát của nguyên lý bù trừ trên họ tập bất kỳ. -/
theorem card_all_classes {m l : ℕ} (S : Fin m → Finset (Fin l → α)) :
    ((univ.inf fun i => (S i)ᶜ).card : ℤ)
      = ∑ t ∈ (univ : Finset (Fin m)).powerset,
          (-1 : ℤ) ^ t.card * (t.inf S).card :=
  inclusion_exclusion_card_inf_compl univ S

/-- Trường hợp dễ của T1: có một lớp vừa khác rỗng vừa khác toàn bộ `Σ`.
Khi đó xâu hằng bằng một ký tự ngoài lớp đó là phản ví dụ, nên tập xâu tốt
là tập con thực sự của toàn bộ `|Σ|^l` xâu. -/
theorem card_all_classes_disjoint_lt_of_proper {m : ℕ} (C : Fin m → Finset α)
    (l : ℕ)
    (_hC : ∀ i j : Fin m, i ≠ j → Disjoint (C i) (C j))
    (_hm : 1 ≤ m) (_hl : 1 ≤ l)
    (hproper : ∃ i : Fin m, (C i).Nonempty ∧ C i ≠ Finset.univ) :
    (goodStrings C l).card < (Fintype.card α) ^ l := by
  classical
  obtain ⟨i, ⟨a, ha⟩, hne⟩ := hproper
  have hnotuniv : ∃ b : α, b ∉ C i := by
    by_contra hcon
    push Not at hcon
    exact hne (Finset.eq_univ_of_forall hcon)
  obtain ⟨b, hb⟩ := hnotuniv
  let w : Fin l → α := fun _ => b
  have hw : w ∉ goodStrings C l := by
    rw [mem_goodStrings]
    intro H
    obtain ⟨k, hk⟩ := H i
    exact hb hk
  have hsub : goodStrings C l ⊆ (Finset.univ : Finset (Fin l → α)) :=
    Finset.subset_univ _
  have hne_univ : goodStrings C l ≠ Finset.univ := by
    intro heq
    apply hw
    rw [heq]
    exact Finset.mem_univ w
  have hssub : goodStrings C l ⊂ (Finset.univ : Finset (Fin l → α)) :=
    (Finset.ssubset_iff_subset_ne).mpr ⟨hsub, hne_univ⟩
  have hlt := Finset.card_lt_card hssub
  simpa using hlt

/-- Mệnh đề giảm số lượng (T1): với `m ≥ 1`, `l ≥ 1`, các lớp đôi một rời
nhau, nếu có một lớp khác rỗng và không phải mọi lớp đều bằng `univ` (tức có
một lớp thực sự nằm trong `Σ`), thì `N(l) < |Σ|^l`.

Ghi chú về điều kiện thứ hai: chỉ có "`∃ i, C i ≠ ∅`" là chưa đủ cho trường
hợp suy biến `m = 1` và `C 0 = univ` (mọi xâu đều thỏa nên `N(l) = |Σ|^l`).
Với lớp ký tự thực tế (chữ thường, chữ số, ... là tập con thực sự của bảng
chữ cái), điều kiện này luôn thỏa mãn. Trường hợp `C i = univ` còn lại được
xử lý: hoặc có lớp rỗng (thì `N(l) = 0 < |Σ|^l`), hoặc có lớp khác rỗng thực
sự (áp dụng bổ đề trên). -/
theorem card_all_classes_disjoint_lt {m : ℕ} (C : Fin m → Finset α) (l : ℕ)
    (hC : ∀ i j : Fin m, i ≠ j → Disjoint (C i) (C j))
    (hm : 1 ≤ m) (hl : 1 ≤ l)
    (hne : ∃ i : Fin m, (C i).Nonempty)
    (hnot : ∃ i : Fin m, C i ≠ Finset.univ) :
    (goodStrings C l).card < (Fintype.card α) ^ l := by
  classical
  obtain ⟨i, hi⟩ := hne
  by_cases hiU : C i = Finset.univ
  · obtain ⟨j, hjne⟩ := hnot
    by_cases hj : (C j).Nonempty
    · exact card_all_classes_disjoint_lt_of_proper C l hC hm hl ⟨j, hj, hjne⟩
    · have hempty : C j = ∅ := Finset.not_nonempty_iff_eq_empty.mp hj
      have hzero : (goodStrings C l).card = 0 := by
        rw [Finset.card_eq_zero, Finset.eq_empty_iff_forall_notMem]
        intro w hw
        rw [mem_goodStrings] at hw
        obtain ⟨k, hk⟩ := hw j
        rw [hempty] at hk
        exact Finset.notMem_empty _ hk
      have hα : Nonempty α := by
        obtain ⟨a, _⟩ := hi
        exact ⟨a⟩
      have hpos : 0 < Fintype.card α := Fintype.card_pos_iff.mpr hα
      rw [hzero]
      exact pow_pos hpos l
  · exact card_all_classes_disjoint_lt_of_proper C l hC hm hl ⟨i, hi, hiU⟩

end
