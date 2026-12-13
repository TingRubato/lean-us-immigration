/-
[INPUT]: Kernel, INA 203(b)(2)(A), 8 CFR 204.5(k)(2)–(3)
[OUTPUT]: Classification predicates and evidence boundaries
[POS]: Base classification before the general waiver inquiry
[PROTOCOL]: Update this header on change, then check AGENTS.md
-/
import USImmigration.Kernel
namespace Immigration

structure Education where
  profession : Prop
  aboveBachelor : Prop
  bachelor : Prop
  progressiveSpecialtyYearsAfterDegree : Option Nat
  doctorateCustomary : Prop
  qualifyingDoctorate : Prop
  documents : EvidenceReview

def equivalent (e : Education) : Prop :=
  e.bachelor ∧ ∃ years, e.progressiveSpecialtyYearsAfterDegree = some years ∧ 5 ≤ years

def advanced (e : Education) : Prop :=
  e.profession ∧ (e.aboveBachelor ∨ equivalent e) ∧
  (e.doctorateCustomary → e.qualifyingDoctorate)

theorem five_suffices (e : Education) (b : e.bachelor)
    (y : e.progressiveSpecialtyYearsAfterDegree = some 5) : equivalent e :=
  ⟨b, 5, y, Nat.le_refl _⟩

theorem short_experience (e : Education) (n : Nat)
    (y : e.progressiveSpecialtyYearsAfterDegree = some n) (h : n < 5) : ¬ equivalent e := by
  simp [equivalent, y, Nat.not_le_of_gt h]

theorem missing_years_unproven (e : Education)
    (h : e.progressiveSpecialtyYearsAfterDegree = none) : ¬ equivalent e := by
  simp [equivalent, h]

theorem bachelor_needed (e : Education) (h : equivalent e) : e.bachelor := h.1

theorem profession_needed (e : Education) (h : advanced e) : e.profession := h.1

theorem doctorate_guard (e : Education) (h : advanced e) (c : e.doctorateCustomary) :
    e.qualifyingDoctorate := h.2.2 c

theorem direct_degree (e : Education) (p : e.profession) (a : e.aboveBachelor)
    (d : ¬ e.doctorateCustomary) : advanced e := ⟨p, .inl a, fun h => (d h).elim⟩

-- One finding per regulatory category, independent of exhibit count.
structure Categories where
  academic : Assessment
  tenYears : Assessment
  license : Assessment
  remuneration : Assessment
  membership : Assessment
  recognition : Assessment

def Categories.count (c : Categories) : Nat :=
  [c.academic, c.tenYears, c.license, c.remuneration, c.membership, c.recognition].count .satisfied

def minimum (c : Categories) : Prop := 3 ≤ c.count

theorem two_short (c : Categories) (h : c.count ≤ 2) : ¬ minimum c :=
  fun m => Nat.not_lt_of_ge h m

theorem three_enough (c : Categories) (h : c.count = 3) : minimum c := by
  unfold minimum
  rw [h]
  exact Nat.le_refl _

theorem empty_unproven : ¬ minimum
    ⟨.undetermined, .undetermined, .undetermined, .undetermined, .undetermined, .undetermined⟩ := by
  unfold minimum Categories.count
  decide

structure Ability where
  evidence : Categories
  criteriaDoNotReadilyApply : Prop
  comparableShowingAccepted : Prop
  significantlyAboveOrdinary : Prop
  relatedToEndeavor : Prop
  finalMerits : EvidenceReview

def initial (a : Ability) : Prop :=
  minimum a.evidence ∨ (a.criteriaDoNotReadilyApply ∧ a.comparableShowingAccepted)

def exceptional (a : Ability) : Prop :=
  initial a ∧ a.significantlyAboveOrdinary ∧ a.relatedToEndeavor ∧ established a.finalMerits

theorem comparable_route (a : Ability) (i : initial a) (h : ¬ minimum a.evidence) :
    a.criteriaDoNotReadilyApply ∧ a.comparableShowingAccepted := i.resolve_left h

theorem merits_required (a : Ability) (h : exceptional a) :
    established a.finalMerits := h.2.2.2

theorem minimum_without_merits (c : Categories) (h : minimum c) :
    ∃ a : Ability, a.evidence = c ∧ initial a ∧ ¬ exceptional a := by
  exact ⟨⟨c, False, False, False, True, ⟨"petitioner", .preponderance, .insufficient⟩⟩,
    rfl, .inl h, fun x => x.2.1⟩

structure Petition where
  education : Education
  ability : Ability
  sciencesArtsOrBusiness : Prop
  prospectiveSubstantialBenefit : Prop

def statutoryClass (p : Petition) : Prop :=
  advanced p.education ∨
  (p.sciencesArtsOrBusiness ∧ p.ability.significantlyAboveOrdinary ∧ p.prospectiveSubstantialBenefit)

def degreeRoute (p : Petition) : Prop := advanced p.education ∧ established p.education.documents

def abilityRoute (p : Petition) : Prop :=
  p.sciencesArtsOrBusiness ∧ exceptional p.ability ∧ p.prospectiveSubstantialBenefit

def base (p : Petition) : Prop := degreeRoute p ∨ abilityRoute p

theorem base_implies_class (p : Petition) (h : base p) : statutoryClass p := by
  rcases h with d | a
  · exact .inl d.1
  · exact .inr ⟨a.1, a.2.1.2.1, a.2.2⟩

theorem alternative_required (p : Petition) (h : base p) (d : ¬ degreeRoute p) :
    abilityRoute p := h.resolve_left d

theorem neither_route (p : Petition) (d : ¬ degreeRoute p) (a : ¬ abilityRoute p) :
    ¬ base p := fun h => a (alternative_required p h d)

end Immigration
