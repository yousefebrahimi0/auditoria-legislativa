namespace AuditoriaLegislativa.Kernel

/-- Tag of the frozen corpus this Lean build is allowed to speak for. -/
def frozenCorpusTag : String := "prototype-3acts"

/-- sha256 of data/manifests/prototype-3acts.jsonl. A mismatch means the result is stale. -/
def frozenManifestSha256 : String := "5f325eeca05743fbb07579f33ee06f43c928e386127f9e8f1d662487b9d5f941"

end AuditoriaLegislativa.Kernel
