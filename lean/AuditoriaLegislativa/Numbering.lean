import AuditoriaLegislativa.Kernel

namespace AuditoriaLegislativa.Numbering

/-!
Article-number faults inside one numbering body.

A revoked article is still a row, so it occupies its number. A gap is a missing
integer strictly between the lowest and highest stored numbers, not a hole
before the first article and not a ``(Revogado.)`` line.
The suffix ``-A`` does not open a numeric gap. A suffix is one letter A–Z.
Document order must follow ``(number, suffix)``, and the bare article comes
before ``-A``. This is the same function as ``article_faults`` in
``src/legiaudit/detect/numbering_rules.py``. ``decide`` checks a frozen list.
-/

structure Row where
  n : Nat
  suf : String
  rev : Bool
deriving Repr, DecidableEq, Inhabited

def rowBefore (a b : Row) : Bool :=
  a.n < b.n || (a.n == b.n && compare a.suf b.suf == Ordering.lt)

def orderLabel (r : Row) : String :=
  if r.suf.isEmpty then s!"order:{r.n}" else s!"order:{r.n}-{r.suf}"

def orderFaults : List Row → Option Row → List String
  | [], _ => []
  | r :: rs, none => orderFaults rs (some r)
  | r :: rs, some prev =>
      let here := if rowBefore r prev then [orderLabel r] else []
      here ++ orderFaults rs (some r)

def isLetter (s : String) : Bool :=
  s.length == 1 && 'A' ≤ s.front && s.front ≤ 'Z'

def malformed (rows : List Row) : List String :=
  rows.filterMap fun r =>
    if r.suf.isEmpty || isLetter r.suf then none else some s!"suffix-malformed:{r.n}-{r.suf}"

def maxN : List Row → Nat
  | [] => 0
  | r :: rs => max r.n (maxN rs)

/-- Lowest stored number. `0` means the list is empty. -/
def minN : List Row → Nat
  | [] => 0
  | r :: rs =>
      match minN rs with
      | 0 => r.n
      | m => min r.n m

def hasN (rows : List Row) (k : Nat) : Bool :=
  rows.any fun r => r.n == k

/-- Missing numbers strictly above `lo` and up to `hi`, highest first. -/
def gapFaults (rows : List Row) (lo : Nat) : Nat → List String
  | 0 => []
  | n + 1 =>
      let rest := gapFaults rows lo n
      if n + 1 ≤ lo || hasN rows (n + 1) then rest else s!"gap:{n + 1}" :: rest

def countKey (rows : List Row) (n : Nat) (suf : String) : Nat :=
  rows.foldl (fun acc r => if r.n == n && r.suf == suf then acc + 1 else acc) 0

def dupLabel (n : Nat) (suf : String) : String :=
  if suf.isEmpty then s!"duplicate:{n}" else s!"duplicate:{n}-{suf}"

def dupFaults : List Row → List String
  | [] => []
  | r :: rs =>
      let rest := dupFaults rs
      if countKey (r :: rs) r.n r.suf > 1 && !rest.contains (dupLabel r.n r.suf)
        then dupLabel r.n r.suf :: rest
        else rest

def insertChar (c : Char) : List Char → List Char
  | [] => [c]
  | d :: ds => if c ≤ d then c :: d :: ds else d :: insertChar c ds

def sortChars : List Char → List Char
  | [] => []
  | c :: cs => insertChar c (sortChars cs)

def lettersAt (rows : List Row) (k : Nat) : List Char :=
  sortChars ((rows.filter fun r => r.n == k && isLetter r.suf).map fun r => r.suf.front)

/-- K, W and Y are not used as suffixes. A series that starts at C, E or F did not lose A. -/
def adjustExpected (expected got : Nat) : Nat :=
  let c := Char.ofNat expected
  if expected != got && (c == 'K' || c == 'W' || c == 'Y') then expected + 1 else expected

def skipWalk (k : Nat) (expected : Nat) : List Char → List String
  | [] => []
  | c :: cs =>
      let exp := adjustExpected expected c.toNat
      if c.toNat == exp then skipWalk k (exp + 1) cs
      else [s!"suffix-skip:{k}-{Char.ofNat exp}"]

def seriesStart (letters : List Char) : Nat :=
  match letters with
  | [] => ('A').toNat
  | c :: _ => if c == 'C' || c == 'E' || c == 'F' then c.toNat else ('A').toNat

def skipFrom (k : Nat) (letters : List Char) : List String :=
  match letters with
  | [] => []
  | _ => skipWalk k (seriesStart letters) letters

def skipFaults (rows : List Row) : Nat → List String
  | 0 => []
  | n + 1 => skipFrom (n + 1) (lettersAt rows (n + 1)) ++ skipFaults rows n

def insertString (x : String) : List String → List String
  | [] => [x]
  | y :: ys => if x ≤ y then x :: y :: ys else y :: insertString x ys

def sortStrings : List String → List String
  | [] => []
  | x :: xs => insertString x (sortStrings xs)

def eraseDupSorted : List String → List String
  | [] => []
  | [x] => [x]
  | x :: y :: ys => if x == y then eraseDupSorted (y :: ys) else x :: eraseDupSorted (y :: ys)

def faultsOf (rows : List Row) : List String :=
  let hi := maxN rows
  let lo := minN rows
  let raw := orderFaults rows none ++ malformed rows ++ gapFaults rows lo hi ++ dupFaults rows ++ skipFaults rows hi
  eraseDupSorted (sortStrings raw)

end AuditoriaLegislativa.Numbering
