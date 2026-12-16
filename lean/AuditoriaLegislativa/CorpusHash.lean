namespace AuditoriaLegislativa.Kernel

/-- Tag of the frozen corpus this Lean build is allowed to speak for. -/
def frozenCorpusTag : String := "prototype-3acts"

/-- sha256 of data/manifests/prototype-3acts.jsonl. A mismatch means the result is stale. -/
def frozenManifestSha256 : String := "d9eb0ac12af5e7627294ba63517a88fc4727896772ae54231123b61503cfd0eb"

end AuditoriaLegislativa.Kernel
