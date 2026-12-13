/-
  [INPUT]: imports the project root module and Lean's trusted axiom collector.
  [OUTPUT]: provides the `#audit_us_immigration_axioms` command.
  [POS]: executable proof-trust boundary for public USImmigration theorems.
  [PROTOCOL]: Update this header on change, then check AGENTS.md
-/

import USImmigration
import Lean.Elab.Command
import Lean.Util.CollectAxioms

open Lean Elab

namespace USImmigration.AxiomAudit

/-- The three axioms accepted by Lean's standard trusted kernel model. -/
private def allowedAxiomNames : Array String :=
  #["propext", "Classical.choice", "Quot.sound"]

private def projectModule? (env : Lean.Environment) (name : Lean.Name) : Option Lean.Name :=
  env.getModuleIdxFor? name |>.map fun index => env.header.moduleNames[index.toNat]!

private def isProjectDeclaration (env : Lean.Environment) (name : Lean.Name) : Bool :=
  match projectModule? env name with
  | some moduleName => moduleName.getRoot.toString == "USImmigration"
  | none => false

private def isAllowedAxiom (name : Lean.Name) : Bool :=
  allowedAxiomNames.contains name.toString

/-- Fails compilation when a public project theorem uses a nonstandard axiom. -/
elab "#audit_us_immigration_axioms" : command => do
  let env ← getEnv
  let theoremNames := env.constants.fold (fun names name info =>
    if isProjectDeclaration env name && info.isTheorem then names.push name else names) #[]
  if theoremNames.isEmpty then
    throwError "Axiom audit found no USImmigration theorems. Refusing to report a pass."
  let mut violations : Array (Lean.Name × Array Lean.Name) := #[]
  for theoremName in theoremNames do
    let axioms ← collectAxioms theoremName
    let disallowed := axioms.filter fun axiomName => !isAllowedAxiom axiomName
    if !disallowed.isEmpty then
      violations := violations.push (theoremName, disallowed)
  if !violations.isEmpty then
    let details := violations.foldl (init := m!"") fun output violation =>
      output ++ m!"\n  {violation.1}: {violation.2.toList}"
    throwError m!"Axiom audit failed. Nonstandard axioms reached public theorems:{details}"
  logInfo m!"Axiom audit passed: {theoremNames.size} public USImmigration theorem(s); only standard logical axioms were reachable."

end USImmigration.AxiomAudit

#audit_us_immigration_axioms
