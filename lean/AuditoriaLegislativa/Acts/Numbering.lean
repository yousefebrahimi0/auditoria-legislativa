import AuditoriaLegislativa.Numbering

namespace AuditoriaLegislativa.Acts.Numbering

/-!
Generated from frozen corpus release sha256 b6d82b4cf31ad4b3a1343c0a051f90df98b0a867fc89cd8b814cdb2bb6644bbe.
Do not edit by hand. Regenerate with ``legiaudit detect --emit-lean``.
Each row is ``(number, suffix, revoked)``. Revoked rows still occupy the number.
Each body is proved on its own. One `decide` over every body at once exceeds
the reducer. `proven in Lean` means this list matches the kernel.
-/

def body0Name : String := "eli/dec-lei/1/2007/p|dec"

def body0 : List AuditoriaLegislativa.Numbering.Row := [⟨1, "", false⟩, ⟨1, "A", false⟩, ⟨5, "", false⟩, ⟨9, "", false⟩, ⟨10, "", false⟩, ⟨11, "", false⟩, ⟨12, "", false⟩, ⟨13, "", false⟩]

def body1Name : String := "eli/dec-lei/160/1980/p|anx"

def body1 : List AuditoriaLegislativa.Numbering.Row := [⟨1, "", false⟩, ⟨3, "A", false⟩]

def body2Name : String := "eli/dec-lei/265/1999/p|anx_2"

def body2 : List AuditoriaLegislativa.Numbering.Row := [⟨6, "", false⟩, ⟨8, "", false⟩]

def body3Name : String := "eli/dec-lei/51/2024/p|dec"

def body3 : List AuditoriaLegislativa.Numbering.Row := [⟨3, "", false⟩, ⟨4, "A", false⟩, ⟨8, "", false⟩, ⟨11, "", false⟩, ⟨12, "", false⟩]

def body4Name : String := "eli/declegreg/22/2018/m|anx_2"

def body4 : List AuditoriaLegislativa.Numbering.Row := [⟨4, "", false⟩, ⟨5, "", false⟩, ⟨8, "", false⟩, ⟨9, "", false⟩]

def body5Name : String := "eli/lei/46/2020/p|anx"

def body5 : List AuditoriaLegislativa.Numbering.Row := [⟨1, "", false⟩, ⟨2, "", false⟩, ⟨3, "", false⟩, ⟨4, "", false⟩, ⟨5, "", false⟩, ⟨6, "", false⟩, ⟨7, "", false⟩, ⟨8, "", false⟩, ⟨9, "", false⟩, ⟨10, "", false⟩, ⟨11, "", false⟩, ⟨12, "", false⟩, ⟨13, "", false⟩, ⟨14, "", false⟩, ⟨15, "", false⟩, ⟨16, "", false⟩, ⟨16, "A", false⟩, ⟨18, "", false⟩, ⟨19, "", false⟩, ⟨20, "", false⟩, ⟨21, "", false⟩, ⟨22, "", false⟩]

def body6Name : String := "eli/port/172-a/2015/p|anx_3"

def body6 : List AuditoriaLegislativa.Numbering.Row := [⟨8, "", false⟩, ⟨11, "", false⟩]

def body7Name : String := "eli/port/441/2009/p|anx_3"

def body7 : List AuditoriaLegislativa.Numbering.Row := [⟨15, "", false⟩, ⟨17, "", false⟩]

def body8Name : String := "eli/avbdp/1/2002/p|dec"

def body8 : List AuditoriaLegislativa.Numbering.Row := [⟨1, "", false⟩, ⟨2, "", false⟩, ⟨3, "", false⟩, ⟨4, "", false⟩, ⟨5, "", false⟩, ⟨6, "", false⟩]

def body9Name : String := "eli/avbdp/11/2005/p|anx"

def body9 : List AuditoriaLegislativa.Numbering.Row := [⟨1, "", true⟩, ⟨2, "", true⟩, ⟨3, "", true⟩]

def body10Name : String := "eli/avbdp/11/2005/p|anx_2"

def body10 : List AuditoriaLegislativa.Numbering.Row := [⟨4, "", true⟩, ⟨5, "", true⟩, ⟨6, "", true⟩, ⟨7, "", true⟩, ⟨8, "", true⟩, ⟨9, "", true⟩, ⟨10, "", true⟩, ⟨11, "", true⟩, ⟨12, "", true⟩]

def body11Name : String := "eli/avbdp/11/2005/p|anx_3"

def body11 : List AuditoriaLegislativa.Numbering.Row := [⟨13, "", true⟩, ⟨14, "", true⟩, ⟨15, "", true⟩, ⟨16, "", true⟩, ⟨17, "", true⟩, ⟨18, "", true⟩]

theorem body0_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:2",
  "gap:3",
  "gap:4",
  "gap:6",
  "gap:7",
  "gap:8"
] (AuditoriaLegislativa.Numbering.faultsOf body0) := by
  decide

theorem body1_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:2"
] (AuditoriaLegislativa.Numbering.faultsOf body1) := by
  decide

theorem body2_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:7"
] (AuditoriaLegislativa.Numbering.faultsOf body2) := by
  decide

theorem body3_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:10",
  "gap:5",
  "gap:6",
  "gap:7",
  "gap:9"
] (AuditoriaLegislativa.Numbering.faultsOf body3) := by
  decide

theorem body4_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:6",
  "gap:7"
] (AuditoriaLegislativa.Numbering.faultsOf body4) := by
  decide

theorem body5_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:17"
] (AuditoriaLegislativa.Numbering.faultsOf body5) := by
  decide

theorem body6_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:10",
  "gap:9"
] (AuditoriaLegislativa.Numbering.faultsOf body6) := by
  decide

theorem body7_exact :
    AuditoriaLegislativa.Kernel.faultListExact [
  "gap:16"
] (AuditoriaLegislativa.Numbering.faultsOf body7) := by
  decide

theorem body8_exact :
    AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body8) := by
  decide

theorem body9_exact :
    AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body9) := by
  decide

theorem body10_exact :
    AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body10) := by
  decide

theorem body11_exact :
    AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body11) := by
  decide

theorem numbering_faults_exact : (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:2",
  "gap:3",
  "gap:4",
  "gap:6",
  "gap:7",
  "gap:8"
] (AuditoriaLegislativa.Numbering.faultsOf body0)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:2"
] (AuditoriaLegislativa.Numbering.faultsOf body1)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:7"
] (AuditoriaLegislativa.Numbering.faultsOf body2)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:10",
  "gap:5",
  "gap:6",
  "gap:7",
  "gap:9"
] (AuditoriaLegislativa.Numbering.faultsOf body3)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:6",
  "gap:7"
] (AuditoriaLegislativa.Numbering.faultsOf body4)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:17"
] (AuditoriaLegislativa.Numbering.faultsOf body5)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:10",
  "gap:9"
] (AuditoriaLegislativa.Numbering.faultsOf body6)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [
  "gap:16"
] (AuditoriaLegislativa.Numbering.faultsOf body7)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body8)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body9)) ∧ (AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body10)) ∧ AuditoriaLegislativa.Kernel.faultListExact [] (AuditoriaLegislativa.Numbering.faultsOf body11) := And.intro body0_exact (And.intro body1_exact (And.intro body2_exact (And.intro body3_exact (And.intro body4_exact (And.intro body5_exact (And.intro body6_exact (And.intro body7_exact (And.intro body8_exact (And.intro body9_exact (And.intro body10_exact (body11_exact)))))))))))

end AuditoriaLegislativa.Acts.Numbering
