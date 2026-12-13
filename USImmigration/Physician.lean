/-
[INPUT]: EB2, INA 203(b)(2)(B)(ii), 8 CFR 204.12, and Schneider v. Chertoff
[OUTPUT]: Physician NIW eligibility, service-completion, and circuit-limited holding predicates
[POS]: Separate statutory physician route from the general Dhanasar route and adjustment procedure
[PROTOCOL]: Update this header on change, then check AGENTS.md
-/
import USImmigration.NIW

namespace Immigration

/-- The statutory service undertaking. It records facts; it does not calculate clinical hours. -/
structure PhysicianService where
  isPhysician : Prop
  agreesFullTimeClinicalPractice : Prop
  qualifyingAreaOrVAFacility : Prop
  publicInterestDetermination : Prop
  completedQualifyingYears : Nat
  excludedJ1Years : Nat
  classificationPetitionFiled : Prop

/-- INA 203(b)(2)(B)(ii)(I): conditions for the physician-specific waiver. -/
def physicianWaiverEligible (p : Petition) (s : PhysicianService) : Prop :=
  (base p ∧ s.classificationPetitionFiled) ∧ s.isPhysician ∧ s.agreesFullTimeClinicalPractice ∧
    s.qualifyingAreaOrVAFacility ∧ s.publicInterestDetermination

/-- INA 203(b)(2)(B)(ii)(II), (IV): the applicable aggregate service duration. -/
inductive ServiceTerm where
  | ordinaryFiveYears
  | grandfatheredThreeYears
  deriving DecidableEq, Repr

def ServiceTerm.requiredYears : ServiceTerm → Nat
  | .ordinaryFiveYears => 5
  | .grandfatheredThreeYears => 3

/-- A completed period excludes service while in J-1 status under the statute. -/
def serviceComplete (term : ServiceTerm) (s : PhysicianService) : Prop :=
  term.requiredYears ≤ s.completedQualifyingYears

/-- The input is the reviewed filing date relative to November 1, 1998. -/
def applicableTerm (filedBeforeCutoff : Bool) : ServiceTerm :=
  if filedBeforeCutoff then .grandfatheredThreeYears else .ordinaryFiveYears

theorem cutoff_day_uses_five_years : (applicableTerm false).requiredYears = 5 := rfl

theorem five_years_complete (s : PhysicianService) (h : s.completedQualifyingYears = 5) :
    serviceComplete .ordinaryFiveYears s := by
  simp [serviceComplete, ServiceTerm.requiredYears, h]

theorem physician_waiver_requires_classification (p : Petition) (s : PhysicianService)
    (h : physicianWaiverEligible p s) : statutoryClass p := base_implies_class p h.1.1

theorem physician_waiver_requires_public_interest (p : Petition) (s : PhysicianService)
    (h : physicianWaiverEligible p s) : s.publicInterestDetermination := h.2.2.2.2

theorem physician_waiver_requires_undertaking (p : Petition) (s : PhysicianService)
    (h : physicianWaiverEligible p s) : s.agreesFullTimeClinicalPractice := h.2.2.1

theorem missing_public_interest_blocks_waiver (p : Petition) (s : PhysicianService)
    (h : ¬ s.publicInterestDetermination) : ¬ physicianWaiverEligible p s := by
  intro eligible
  exact h (physician_waiver_requires_public_interest p s eligible)

theorem three_years_complete (s : PhysicianService)
    (years : s.completedQualifyingYears = 3) : serviceComplete .grandfatheredThreeYears s := by
  simp [serviceComplete, ServiceTerm.requiredYears, years]

theorem fewer_than_five_incomplete (s : PhysicianService) (n : Nat)
    (years : s.completedQualifyingYears = n) (short : n < 5) :
    ¬ serviceComplete .ordinaryFiveYears s := by
  intro complete
  apply Nat.not_le_of_gt short
  simpa [serviceComplete, ServiceTerm.requiredYears, years] using complete

theorem j1_years_do_not_count (term : ServiceTerm) (s : PhysicianService) (n : Nat) :
    serviceComplete term {s with excludedJ1Years := n} ↔ serviceComplete term s := Iff.rfl

theorem j1_only_insufficient (term : ServiceTerm) (s : PhysicianService)
    (h : s.completedQualifyingYears = 0) : ¬ serviceComplete term s := by
  cases term <;> simp [serviceComplete, ServiceTerm.requiredYears, h]

/-- This records final-adjudication inputs without asserting extra substantive conditions. -/
structure PhysicianAdjustment where
  service : PhysicianService
  filedBeforeCutoff : Bool
  admissibility : Assessment
  visaAvailable : Assessment
  proceduralAdmissibility : Assessment

def eligibleForResidence (p : Petition) (a : PhysicianAdjustment) : Prop :=
  physicianWaiverEligible p a.service ∧ serviceComplete (applicableTerm a.filedBeforeCutoff) a.service ∧
    a.admissibility = .satisfied ∧ a.visaAvailable = .satisfied ∧
      a.proceduralAdmissibility = .satisfied

theorem residence_requires_completed_service (p : Petition) (a : PhysicianAdjustment)
    (h : eligibleForResidence p a) : serviceComplete (applicableTerm a.filedBeforeCutoff) a.service := h.2.1

theorem residence_requires_admissibility (p : Petition) (a : PhysicianAdjustment)
    (h : eligibleForResidence p a) : a.admissibility = .satisfied := h.2.2.1

theorem waiver_does_not_establish_residence (p : Petition) (s : PhysicianService) :
    ∃ a : PhysicianAdjustment, a.service = s ∧ ¬ eligibleForResidence p a := by
  refine ⟨⟨s, false, .undetermined, .undetermined, .undetermined⟩, rfl, ?_⟩
  simp [eligibleForResidence]

/-- The settled portions of Schneider are circuit-limited holdings, not nationwide predicates. -/
inductive SchneiderInvalidLimit where
  | excludesPreapprovalService
  | imposesFourOrSixYearDeadline
  | excludesPre1998FiledRequestAfterDenial
  deriving DecidableEq, Repr

def schneiderBindingForum (forum : String) : Prop :=
  forum = "US Court of Appeals for the Ninth Circuit"

def schneiderHolding (forum : String) (limit : SchneiderInvalidLimit) : Prop :=
  schneiderBindingForum forum ∧
    (limit = .excludesPreapprovalService ∨ limit = .imposesFourOrSixYearDeadline ∨
      limit = .excludesPre1998FiledRequestAfterDenial)

theorem schneider_requires_ninth_circuit (forum : String) (limit : SchneiderInvalidLimit)
    (h : schneiderHolding forum limit) : schneiderBindingForum forum := h.1

theorem schneider_deadline_holding :
    schneiderHolding "US Court of Appeals for the Ninth Circuit" .imposesFourOrSixYearDeadline :=
  ⟨rfl, Or.inr (Or.inl rfl)⟩

theorem other_forum_has_no_schneider_holding (forum : String) (notNinth : ¬ schneiderBindingForum forum)
    (limit : SchneiderInvalidLimit) : ¬ schneiderHolding forum limit := by
  intro holding
  exact notNinth (schneider_requires_ninth_circuit forum limit holding)

end Immigration
