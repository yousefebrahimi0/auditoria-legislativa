# Methodology

Phase 2 records the corpus and the checks around it. Detectors and the review protocol are not built yet.

Python is the source of truth for collection and normalisation. Lean checks a frozen extract of that corpus. It proves that the declared fault list matches the extracted model (today the list is empty, because no detector has run). It does not prove that a statute is wrong, and it does not prove that the parser read the Diário da República correctly.

The corpus is the current consolidated text of each act. There is no point-in-time version history. Relations (amendments, rectifications, republications, repeals and their effective dates, DRE amendment notes, and Constitutional Court rulings with força obrigatória geral as published in the DR) are stored beside the text.

A numbering body is one article sequence. The approving decree and an annexed code are different bodies, so artigo 1.º of each is a different provision.

Public findings, when they exist, will be labelled AI-reviewed, not lawyer-reviewed. Only status `published` will count in headline numbers. Corrections go in `CORRECTIONS.md`.
