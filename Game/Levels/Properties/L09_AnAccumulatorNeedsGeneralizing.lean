import Game.Levels.Properties.L08_SortednessSurvivesAnInsertion

open Cslib

World "Properties"
Level 9

Title "An Accumulator Needs Generalizing"

Introduction
"
Two programs, one answer. `total` recurses and adds on the way back out; `totalTR` carries a
running accumulator and returns it at the end — which is what a loop compiles to:

```
def totalTR : List ℕ → ℕ → ℕ
  | [], acc => acc
  | x :: xs, acc => totalTR xs (acc + x)
```

Prove they agree: `totalTR xs 0 = total xs`.

Try it directly and the induction fails, for the same reason World 1 had to prove `parity_mtr`
for every starting state. The recursive call is `totalTR xs (acc + x)`, not `totalTR xs 0`, so
an induction hypothesis about the accumulator `0` is useless — you need one about *every*
accumulator.

So prove the general statement first:

```
totalTR xs acc = acc + total xs
```

and read the answer off at `acc = 0`. This is the same manoeuvre as World 1, in a setting with
no machine in sight: the accumulator is the state, and a statement about one starting state
does not induct.
"

/--
`totalTR_eq : totalTR xs 0 = total xs`

The accumulator version of the sum computes the same answer as the recursive one.
-/
TheoremDoc totalTR_eq as "totalTR_eq" in "Algorithms & Data"

/-- Prove that the accumulator version of the sum agrees with the recursive one. -/
Statement totalTR_eq (xs : List ℕ) : totalTR xs 0 = total xs := by
  Hint "State the general version, for every list and every accumulator, and first say how
  it gives the case you want:

  `suffices key : ∀ (ys : List ℕ) (acc : ℕ), totalTR ys acc = acc + total ys by simpa using key xs 0`"
  suffices key : ∀ (ys : List ℕ) (acc : ℕ), totalTR ys acc = acc + total ys by
    simpa using key xs 0
  Hint "Introduce the list, then induct on it. The accumulator must stay quantified, so do
  not introduce it before the induction: `intro ys`, then `induction ys`. Take the two cases in
  turn, each after a focus dot `·`."
  intro ys
  induction ys with
  | nil =>
    Hint "Both sides are the accumulator: `intro acc` and `simp [totalTR, total]`."
    intro acc
    simp [totalTR, total]
  | cons x xs ih =>
    Hint "Now introduce the accumulator for *this* case, unfold one step of each function,
    and rewrite with `{ih}` — which applies at the new accumulator `acc + {x}`, not at the old
    one. `intro acc`, then `simp [totalTR, total, {ih}]`, then `omega` for the bracketing."
    intro acc
    simp [totalTR, total, ih]
    omega

Conclusion
"
The loop and the recursion agree, for every list.

This is **functional equivalence**: two programs that compute the same function. You met a
version of it in World 1, where a machine agreed with a recursive function. World 5 is entirely
about this question, in settings where the two programs do not even have the same type.

The technique is worth naming, because you have now used it three times: in World 1 for the
automaton's starting state, in World 1 again for the traffic light, and here for an
accumulator. Whenever a recursive call changes something the statement mentions, the statement
must quantify over that thing before the induction, not after.
"

NewDefinition totalTR
TheoremTab "Algorithms & Data"
