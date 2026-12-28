import Game.Levels.Behavior.L08_TheMachineInsideTheProgram

World "Behavior"
Title "Understand Program Behavior"

Introduction
"
Before you can say what a program *should* do, you need a way to say what it *does*.

This world introduces the vocabulary: **states**, **transitions**, **runs**, **reachability**,
**invariants** and **abstraction**. You start with a deterministic automaton from CSlib, small
enough to hold in your head. First you run it on a single input, then you prove properties that
hold for every possible input. Finally, a second machine shows how to prove that something can
never happen, however long the machine runs.

The first machine reads bits and tracks parity. It is a toy, but the move you make in this
world is the one you will make for the rest of the game: replace “I ran it and it looked
right” with “here is an argument that covers every run”.

The last level connects machines to programs. A state machine is a model of a program, not a
replacement for one, and from World 2 onwards you prove things about ordinary Lean functions.
"

/- The world picture uses the language-neutral variant on purpose: a world-level `Image`
path is written straight into the generated game data and never reaches `Game.pot`, so it
cannot follow the player's language. Its labels are Lean values and identifiers, which stay
in English in every locale. The `en`/`zh` variants of this figure are embedded as Markdown
inside the level introduction, where they *are* translatable. -/
Image "images/parity-automaton.svg"
