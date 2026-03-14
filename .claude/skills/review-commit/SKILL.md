---
name: review-commit
description: Review a commit message against the Conventional Commits specification. Use when the user wants to check, validate, or improve a commit message.
argument-hint: "[commit message]"
---

Review the commit message provided in $ARGUMENTS (or ask the user for one if none given) against the [Conventional Commits](https://www.conventionalcommits.org/) specification.

## Conventional Commits format

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Valid types

| Type | When to use |
|------|-------------|
| `feat` | A new feature |
| `fix` | A bug fix |
| `docs` | Documentation only |
| `style` | Formatting, whitespace — no logic change |
| `refactor` | Code restructure — no feature or fix |
| `perf` | Performance improvement |
| `test` | Adding or fixing tests |
| `chore` | Build process, tooling, dependencies |
| `ci` | CI/CD configuration |
| `build` | Build system changes |
| `revert` | Reverts a previous commit |

### Rules to enforce

1. **Type is required** and must be one of the valid types above
2. **Scope** (if present) must be in parentheses: `feat(auth): ...`
3. **Breaking change** is marked with `!` before the colon: `feat!: ...` or in the footer as `BREAKING CHANGE: ...`
4. **Description** must:
   - Be present and non-empty
   - Start with a lowercase letter
   - Not end with a period
   - Be 72 characters or fewer (including type and scope)
5. **Body** (if present) must be separated from the description by a blank line
6. **Footer** (if present) must be separated from the body by a blank line

## Your response

1. **State clearly**: PASS or FAIL
2. **If FAIL**: list each violation with a short explanation
3. **Always**: suggest an improved version of the message
4. Keep the review concise — one short paragraph maximum per issue
