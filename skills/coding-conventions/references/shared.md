# Shared rules

Read this file only for a conflict, a mixed-language task, or a language that has no file. Language files are self-contained, so ordinary single-language work doesn't need it.

## Precedence

When two sources disagree, the higher one wins:

1. What the user asks for in the current conversation.
2. The project's own written rules: agent instruction files, contributing guides, and compiler, linter and formatter config.
3. The language file.
4. The cross-language rules at the end of this file.

Existing code with no written rule behind it is not on that list. Write new files to the conventions. When editing an existing file, keep its pattern where switching would leave the file inconsistent with itself, and don't restyle code the task doesn't touch.

If a conflict changes what you deliver, tell the user in one line which source you followed.

## Conflicts inside a language file

- A rule stated in prose beats a code example that contradicts it. Examples illustrate one rule at a time and may not follow the others.
- Between two prose rules, the more specific one wins.
- If neither settles it, check the file's "Open questions" section. If the point is still undecided, choose what fits the project, and tell the user you had to choose.

## Mixed-language tasks

- Apply each language file only to code in that language. Don't carry a rule across because the two look similar.
- At a boundary, such as generated bindings or a shared schema, each side follows its own file.

## Languages with no file

No conventions are recorded for the language, so follow the project's rules and the language's own norms. Don't adapt rules from another language file: the user has not said they apply. The cross-language rules below do apply. If the user will keep using the language, offer once to add a file for it.

Treat a file marked as a placeholder the same way.

## Cross-language rules

None recorded yet. Add a rule here only when the user says it applies to every language. If existing language files don't already state it, add it to them as well, so that they stay self-contained.
