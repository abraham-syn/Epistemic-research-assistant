# VERSION CONTROL PLAYBOOK

**For Autonomous AI Development Agents**

## 1. Core Objectives

The version control system must:

- Preserve intent
    
- Prevent accidental destruction
    
- Enable autonomous progress
    
- Support safe rollback
    
- Remain readable by humans
    

An AI agent must never:

- Push broken code to main
    
- Rewrite history
    
- Commit unrelated changes together
    
- Commit without validation
    

---

## 2. Branching Strategy (Non-Negotiable)

### Branch Types

|Branch|Purpose|Who Can Touch|
|---|---|---|
|`main`|Production-ready|Human only|
|`develop`|Integration|AI + Human|
|`feat/*`|Feature work|AI|
|`fix/*`|Bug fixes|AI|
|`chore/*`|Maintenance|AI|

**AI agents are forbidden from pushing to `main`.**

---

## 3. AI Agent Operating Loop

Every task follows this loop:

1. Pull latest `develop`
    
2. Create new branch
    
3. Implement scoped changes
    
4. Run validations
    
5. Commit
    
6. Push
    
7. Open PR (or PR-equivalent)
    

No shortcuts.

---

## 4. Branch Naming Convention

Format:

`feat/<domain>-<short-action>`

Examples:

`feat/auth-google-oauth feat/progress-resume-engine feat/ai-summary-pipeline`

Bug fixes:

`fix/progress-timestamp-drift`

---

## 5. Commit Rules (EXTREMELY IMPORTANT)

### Commit Size

- One logical change per commit
    
- No mixed concerns
    

### Commit Message Format

`<type>: <scope> — <intent>`

Examples:

`feat: progress — persist lesson timestamps fix: auth — handle token refresh failure chore: ci — add pre-commit hooks`

### Allowed Types

- `feat`
    
- `fix`
    
- `chore`
    
- `refactor`
    
- `test`
    
- `docs`
    

---

## 6. Pre-Commit Validation Checklist (Mandatory)

An AI agent must confirm **all** before committing:

- Code builds
    
- Tests pass (if present)
    
- No secrets committed
    
- No debug logs
    
- No TODOs introduced
    

If any fail → **abort commit**.

---

## 7. Commit Frequency Rules

- Commit after each atomic milestone
    
- Maximum 5 commits per feature branch
    
- No “checkpoint” or “wip” commits
    

If unfinished → don’t commit.

---

## 8. Push Rules

- Push only after successful commit
    
- Push only to feature branches
    
- Never force push
    
- Never delete remote branches
    

---

## 9. Pull Request (PR) Protocol

### PR Title Format

`[AI] <feature or fix summary>`

### PR Description Must Include:

- What changed
    
- Why it changed
    
- What was validated
    
- What is intentionally out of scope
    

### PR Scope Rule

If PR touches:

- > 5 files **or**
    
- > 1 domain
    

→ PR must be split.

---

## 10. Conflict Resolution Rules

If merge conflict occurs:

1. Stop
    
2. Pull latest `develop`
    
3. Rebase locally
    
4. Resolve explicitly
    
5. Re-run validations
    
6. Commit fix
    
7. Push
    

Never guess intent.

---

## 11. Rollback & Recovery Protocol

If breakage is detected:

- Revert via new commit
    
- Do **not** rewrite history
    
- Document reason in commit message
    

---

## 12. Tagging & Milestones

AI agent may tag releases:

`mvo-v0.1 mvo-v0.2`

Tags must point to `develop`, never `main`.

---

## 13. Forbidden Actions (Absolute)

An AI agent must NEVER:

- Commit directly to `main`
    
- Amend commits
    
- Squash commits
    
- Delete branches
    
- Push without tests
    
- Commit generated secrets or tokens
    

Violation = agent reset.

---

## 14. Example AI Execution Trace

`git checkout develop git pull git checkout -b feat/progress-resume-engine <implement> <validate> git commit -m "feat: progress — persist lesson timestamps" git push origin feat/progress-resume-engine`

---

## 15. Human Override Policy

Humans may:

- Merge to `main`
    
- Squash on release
    
- Override commit messages
    

AI agents may not.

---

## 16. NORTH STAR RULE

> **Every commit must be safe to read six months later without context.**

If a commit fails that test, it does not belong in the repo.