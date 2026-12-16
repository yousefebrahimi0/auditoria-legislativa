namespace AuditoriaLegislativa.Kernel

/-- Claimed fault ids equal the ids derived from the extracted model. -/
def faultListExact (claimed actual : List String) : Prop :=
  claimed = actual

instance {claimed actual : List String} : Decidable (faultListExact claimed actual) :=
  decidable_of_iff (claimed = actual) Iff.rfl

end AuditoriaLegislativa.Kernel
