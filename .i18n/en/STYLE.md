# Notes for the English text

What to keep in mind when writing or revising text a player reads: introductions, statements,
hints, conclusions and inventory entries. The Chinese translation has its own notes in
`.i18n/zh/STYLE.md`.

## Terms

- Define a term before relying on it, in bold where it is introduced: "Its input is a
  **word**, a finite sequence of symbols".
- Use one term for one thing. The input of a machine is a word, even though it is a `List` in
  Lean.
- Add a new term to `glossary.csv`, so the translation renders it the same way everywhere.

## Code in prose

- Put in backticks everything Lean reads: names, tactics, values and expressions.
- Write a Lean value as Lean writes it, in backticks: `false`, `[true, false, true]`. Where
  the text means the idea rather than the value, write prose: the word 101, an odd number of
  1s. Say once how the two correspond, where the input is introduced.

## Hints

- Give the reason for a step, then the tactic that takes it, in the same hint.
- Where finding a statement is the point of a level, such as an invariant to prove by
  induction, a hint may give the idea and leave the statement to a hidden hint.
- Write names the player chooses as placeholders such as `{h}`, see the Game Server's
  [notes on hints](https://github.com/leanprover-community/lean4game/blob/main/doc/game/hints.md).
- The server reads a player's proof state only between top-level steps, so it shows no hint
  inside a `·` block or a `with` case. Teach plain `induction` and `cases` with focus dots, and
  where a hint sits deeper inside a case, repeat its advice as a hidden hint at the start of
  the case. `test/check_hints.py` checks both.

## Editing

- A translation is found by its English text, with code in backticks replaced by `§0`, `§1`,
  … (see the [translators' guide](https://github.com/leanprover-community/lean4game/blob/main/doc/game/translation-guide-for-game-translators.md)).
  Changing the prose of a string, re-wrapping included, means retranslating it; `merge_po.py`
  lists those strings. Changing only code in backticks does not, because the translation
  shows the current code in its slots.
- To read a world's texts next to their translation, run
  `python3 test/review_texts.py --world <World>`.
