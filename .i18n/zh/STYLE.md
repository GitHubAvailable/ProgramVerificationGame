# Style for the Simplified Chinese translation (`zh`, mainland conventions)

These rules apply to `.i18n/zh/` only. A Traditional Chinese translation would be a separate
locale with its own conventions (for example 「 」 quotation marks and 字串 for "string").

Write for a Chinese learner playing the game, not as a sentence-by-sentence rendering of the
English. Keep the meaning, the `§n` placeholders and the Markdown structure; rearrange
sentences freely.

## Punctuation

- Quotation marks: “ ” and, for a quotation inside a quotation, ‘ ’. Never the ASCII `"` or
  `'`, and not 「 」.
- Use full-width punctuation (，。：；！？、) in Chinese sentences. Code, placeholders and
  Lean names keep their own characters.
- Use the dash —— sparingly. Most English dashes become a comma, a colon or two sentences.

## Emphasis

- Bold only where a term is defined, e.g. **状态**, or where the English bolds a heading or
  a label, e.g. **关于提示。**
- No italics. Chinese fonts have none and browsers slant the glyphs instead. Put quoted words
  in “ ”, and otherwise let the wording carry the contrast instead of marking it.

## Line breaks

- Do not break a line inside a Chinese paragraph. A break between two Chinese characters can
  show as a stray space in the browser. Keep the blank lines that separate paragraphs, and keep
  code blocks, lists and images on their own lines as in the English.

## Terms

- Follow `glossary.csv`. When a term is introduced, it may be followed by the English in
  parentheses once, e.g. 字符串（word）.
- "word" (a finite sequence of input symbols) is 字符串; 比特串 when the symbols are bits;
  the empty word is 空串. Never 词, which means a word of natural language.
- Splitting a proof into cases is 分类讨论; one of the cases is a 情形.
- Name the client's buttons as the client's Chinese interface does, e.g. “下一条提示”.
- "Close the goal" is 完成目标. Not 关闭目标 or 关掉目标, which render the English idiom word
  for word, and not 证明目标, which reads as the noun "proof goal".

## Numbers

- Worlds are named with a digit after the word: 世界 1, 世界 1 到世界 4. Not 第一世界 or
  第三世界, which also mean "the First World" and "the Third World".
- Levels are positions, as in the game's header: 第 3 关.
- Put a space between a digit and a Chinese character, but not before punctuation:
  从世界 2 开始, 在世界 3，….
