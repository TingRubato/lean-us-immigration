/-
[INPUT]: EB2 and Matter of Dhanasar, 26 I&N Dec. 884, 889–891
[OUTPUT]: General waiver framework and independence witnesses
[POS]: Separates findings on an endeavor from a recorded decision
[PROTOCOL]: Update this header on change, then check AGENTS.md
-/
import USImmigration.EB2
namespace Immigration

structure Endeavor where
  merit : Assessment
  importance : Assessment

structure Inquiry where
  proposal : Endeavor
  positioned : Assessment
  waiverBenefitsUSOnBalance : Assessment

def first (q : Inquiry) : Prop :=
  q.proposal.merit = .satisfied ∧ q.proposal.importance = .satisfied

def prongs (q : Inquiry) : Prop :=
  first q ∧ q.positioned = .satisfied ∧ q.waiverBenefitsUSOnBalance = .satisfied

def framework (p : Petition) (q : Inquiry) : Prop := base p ∧ prongs q

theorem first_required (q : Inquiry) (h : prongs q) : first q := h.1
theorem second_required (q : Inquiry) (h : prongs q) : q.positioned = .satisfied := h.2.1
theorem third_required (q : Inquiry) (h : prongs q) :
    q.waiverBenefitsUSOnBalance = .satisfied := h.2.2

theorem unresolved_importance (q : Inquiry) (h : q.proposal.importance = .undetermined) :
    ¬ prongs q := by simp [prongs, first, h]

theorem merit_alone : ∃ e : Endeavor, e.merit = .satisfied ∧ e.importance = .notSatisfied :=
  ⟨⟨.satisfied, .notSatisfied⟩, rfl, rfl⟩

theorem importance_alone : ∃ e : Endeavor, e.importance = .satisfied ∧ e.merit = .notSatisfied :=
  ⟨⟨.notSatisfied, .satisfied⟩, rfl, rfl⟩

theorem classification_required (p : Petition) (q : Inquiry) (h : framework p q) :
    statutoryClass p := base_implies_class p h.1

theorem prongs_cannot_replace_base (p : Petition) (h : ¬ base p) :
    ∃ q, prongs q ∧ ¬ framework p q :=
  ⟨⟨⟨.satisfied, .satisfied⟩, .satisfied, .satisfied⟩, ⟨⟨rfl, rfl⟩, rfl, rfl⟩, fun f => h f.1⟩

-- Synthetic observations do not constrain reviewers' independent assessments.
structure Signals where
  citations : Nat
  stem : Bool
  employerSupport : Bool

def counterInquiry : Inquiry := ⟨⟨.satisfied, .notSatisfied⟩, .notSatisfied, .notSatisfied⟩

theorem doctorate_counterexample :
    ∃ e : Education, ∃ q : Inquiry, e.qualifyingDoctorate ∧ advanced e ∧
      q.proposal.importance ≠ .satisfied :=
  ⟨⟨True, True, False, none, True, True, ⟨"petitioner", .preponderance, .supported⟩⟩,
   counterInquiry, trivial, ⟨trivial, .inl trivial, fun _ => trivial⟩, by decide⟩

theorem citations_counterexample (n : Nat) :
    ∃ s : Signals, ∃ q : Inquiry, s.citations ≥ n ∧ q.positioned ≠ .satisfied :=
  ⟨⟨n, false, false⟩, counterInquiry, Nat.le_refl _, by decide⟩

theorem stem_counterexample (p : Petition) :
    ∃ s : Signals, ∃ q, s.stem = true ∧ ¬ framework p q :=
  ⟨⟨0, true, false⟩, counterInquiry, rfl, fun h => by cases h.2.1.2⟩

theorem support_counterexample :
    ∃ s : Signals, ∃ q : Inquiry, s.employerSupport = true ∧
      q.waiverBenefitsUSOnBalance ≠ .satisfied :=
  ⟨⟨0, false, true⟩, counterInquiry, rfl, by decide⟩

theorem framework_allows_denial (p : Petition) (q : Inquiry) :
    framework p q → ∃ d, consistent (framework p q) d ∧ d.outcome = .notSatisfied :=
  fun _ => ⟨_, denial_consistent _, rfl⟩

theorem all_categories_no_guarantee (p : Petition) (q : Inquiry) :
    ∃ c : Categories, c.count = 6 ∧ minimum c ∧
      ∃ d, consistent (framework {p with ability := {p.ability with evidence := c}} q) d ∧
        d.outcome = .notSatisfied :=
  ⟨⟨.satisfied, .satisfied, .satisfied, .satisfied, .satisfied, .satisfied⟩,
   by decide, by unfold minimum; decide, _, denial_consistent _, rfl⟩

end Immigration
