import AuditoriaLegislativa.Kernel

namespace AuditoriaLegislativa.Temporal

/-!
Date arithmetic for the Phase 4b temporal detectors.

`dia seguinte` is the publication day plus one. `N dias após` is the publication
day plus N. A period that runs `até` a date is spent only when the as-of day is
strictly after that date. The as-of day is the frozen release date 2026-12-17.

The two corpus examples are extracted dates, not a court reading of the articles.
-/

def isLeap (y : Nat) : Bool :=
  y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)

def daysBeforeYear (y : Nat) : Nat :=
  let y0 := y - 1
  y0 * 365 + y0 / 4 - y0 / 100 + y0 / 400

def monthOffset (y m : Nat) : Nat :=
  let base :=
    match m with
    | 1 => 0
    | 2 => 31
    | 3 => 59
    | 4 => 90
    | 5 => 120
    | 6 => 151
    | 7 => 181
    | 8 => 212
    | 9 => 243
    | 10 => 273
    | 11 => 304
    | 12 => 334
    | _ => 0
  let leap := if m > 2 && isLeap y then 1 else 0
  base + leap

def toDays (y m d : Nat) : Nat :=
  daysBeforeYear y + monthOffset y m + d

def addDays (y m d n : Nat) : Nat :=
  toDays y m d + n

/-- Publication plus one day, the `no dia seguinte` vacatio. -/
def nextDay (y m d : Nat) : Nat :=
  addDays y m d 1

/-- `N dias após a publicação`. -/
def vacatio (y m d n : Nat) : Nat :=
  addDays y m d n

/-- True when the as-of day is after the last day of the period. -/
def periodExpired (endY endM endD asY asM asD : Nat) : Bool :=
  toDays asY asM asD > toDays endY endM endD

def entryBeforePublication (ey em ed py pm pd : Nat) : Bool :=
  toDays ey em ed < toDays py pm pd

theorem release_next_day :
    nextDay 2026 12 17 = toDays 2026 12 18 := by
  decide

theorem thirty_days_after_1_january :
    vacatio 2026 1 1 30 = toDays 2026 1 31 := by
  decide

theorem until_31_december_2015_is_spent :
    periodExpired 2015 12 31 2026 12 17 = true := by
  decide

theorem as_of_day_is_not_expired :
    periodExpired 2026 12 17 2026 12 17 = false := by
  decide

/-- Entry on 1 January 2020 cannot follow a publication on 2 May 2024. -/
theorem entry_before_publication :
    entryBeforePublication 2020 1 1 2024 5 2 = true := by
  decide

/-- Decreto-Lei n.º 106-A/2010, artigo 9.º: old prescription forms may be used until 28 February 2011. -/
theorem dl_106a_2010_art_9_spent :
    periodExpired 2011 2 28 2026 12 17 = true := by
  decide

/-- Decreto-Lei n.º 84/2017, artigo 8.º states entry on 1 July 2017. The act was published on 21 July 2017. -/
theorem dl_84_2017_art_8_entry_before_publication :
    entryBeforePublication 2017 7 1 2017 7 21 = true := by
  decide

end AuditoriaLegislativa.Temporal
