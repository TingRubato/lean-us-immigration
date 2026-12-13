/-
[INPUT]: Lean core and research conventions in AGENTS.md
[OUTPUT]: Source scope, assessments, burdens and adjudication records
[POS]: Shared vocabulary for EB2 and NIW
[PROTOCOL]: Update this header on change, then check AGENTS.md
-/
namespace Immigration

inductive Authority where
  | statute | regulation | judicialPrecedent | administrativePrecedent
  | agencyGuidance | nonprecedentDecision | proposedBill | proposedRule | commentary
  deriving DecidableEq

structure Citation where
  sourceId : String
  pinpoint : String
  authority : Authority
  jurisdiction : String
  startDay : Nat
  endExclusive : Option Nat
  supersedes : List String

/-- Calendar and jurisdiction resolution precede this interval check. -/
def inScope (c : Citation) (forum : String) (day : Nat) : Prop :=
  c.jurisdiction = forum ∧ c.startDay ≤ day ∧ ∀ stop, c.endExclusive = some stop → day < stop

theorem expired (c : Citation) (f : String) (day stop : Nat)
    (e : c.endExclusive = some stop) (h : stop ≤ day) : ¬ inScope c f day :=
  fun used => Nat.not_lt_of_ge h (used.2.2 stop e)

theorem wrongForum (c : Citation) (f : String) (d : Nat)
    (h : c.jurisdiction ≠ f) : ¬ inScope c f d := fun used => h used.1

inductive FindingKind where
  | legislativeDefect | regulatoryConflict | interpretiveDivergence | discretionaryBoundary
  | evidentiaryAmbiguity | policyChange | temporalConflict | proceduralGap

inductive Assessment where
  | satisfied | notSatisfied | undetermined
  deriving DecidableEq, Repr

inductive RecordState where
  | supported | refuted | insufficient | unknown
  deriving DecidableEq

def assess : RecordState → Assessment
  | .supported => .satisfied
  | .refuted => .notSatisfied
  | .insufficient | .unknown => .undetermined

theorem unresolved_iff (r : RecordState) :
    assess r = .undetermined ↔ r = .insufficient ∨ r = .unknown := by
  cases r <;> simp [assess]

inductive Standard where
  | preponderance | other (basis : Citation)

-- Matter of Chawathe, pp. 375–376. The weighing is supplied by a reviewer.
structure EvidenceReview where
  burdenBearer : String
  standard : Standard
  record : RecordState

def established (r : EvidenceReview) : Prop :=
  r.standard = .preponderance ∧ assess r.record = .satisfied

theorem insufficient_not_established (r : EvidenceReview) (h : r.record = .insufficient) :
    ¬ established r := by simp [established, h, assess]

structure Decision where
  procedure : Assessment
  discretion : Assessment
  outcome : Assessment

/-- Consistency check for a recorded grant, never a prediction. -/
def consistent (framework : Prop) (d : Decision) : Prop :=
  d.outcome = .satisfied → framework ∧ d.procedure = .satisfied ∧ d.discretion = .satisfied

theorem grant_requires_discretion {p : Prop} {d : Decision} (h : consistent p d)
    (g : d.outcome = .satisfied) : d.discretion = .satisfied := (h g).2.2

theorem grant_requires_procedure {p : Prop} {d : Decision} (h : consistent p d)
    (g : d.outcome = .satisfied) : d.procedure = .satisfied := (h g).2.1

theorem denial_consistent (p : Prop) :
    consistent p ⟨.satisfied, .notSatisfied, .notSatisfied⟩ := by simp [consistent]

end Immigration
