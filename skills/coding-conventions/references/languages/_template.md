<!--
HOW TO ADD A LANGUAGE (delete this block in the new file)

1. Copy this file to `references/languages/<language>.md`, using a lowercase name such as `python.md`.
2. Fill it in with the rules the user gave. Keep their wording. Don't fill gaps with common practice:
   list gaps and contradictions under "Open questions" instead.
3. Add one row to the language table in `SKILL.md`:

   | <Language> | <file extensions, manifest files, config files> | `references/languages/<language>.md` |

   Choose signals that only this language produces. If another language shares one, say in the
   row what tells them apart.

Nothing else needs to change. The skill's description names no languages, so it stays valid.

If there are no rules yet, replace everything below the title with this line, and still add the row:

   > Placeholder: no conventions recorded for this language yet.

HOW TO CHANGE A RULE

Edit the language file, update "Contents" if a heading changed, and delete any open question the
change settles. An installed skill may be read-only: if so, change a copy of the whole folder and
give the user the repackaged skill.

IF A FILE GETS TOO LONG

Keep `<language>.md` as a short index and move its sections into `references/languages/<language>/`.
The row in `SKILL.md` stays the same.
-->

# <Language> Code Conventions

<One or two sentences: what these rules are based on, and what any markers such as "Recommended:" mean.>

## Contents

<!-- One line per section, matching the headings exactly. -->

- 1. Naming Conventions
- 2. <Topic>
- Open questions

---

## 1. Naming Conventions

### <What the rule covers>

- <The rule, as an instruction. Add the reason if there is one.>

```<language>
// ✅ Do
<example>

// ❌ Don't
<counter-example>
```

---

## 2. <Topic>

<!--
Use whichever topics have rules, and leave out the rest. The existing files cover:
naming, type system, strictness and lints, data types and classes, generics, functions,
modules and imports, error handling, absent values, collections, async and concurrency,
comments and documentation, project structure, formatting, testing.
-->

---

## Open questions

These are notes for the user, not rules: contradictions, ambiguities and gaps found while recording the conventions.

- <Section numbers, then what is unclear.>
