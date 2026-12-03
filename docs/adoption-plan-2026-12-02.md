# Adoption Plan

> **Generated**: 2026-12-02
> **Project phase**: Concept (recorded); code is at Production level (63 Python files, 444 passing tests)
> **Engine**: Python 3.13 + pico2d 1.5.1 (PySDL2 0.9.17) — outside the engine table, `engine.name` intentionally unset
> **Template version**: v1.3.0
> **Workflow tier**: minimal (review mode resolves to `solo` from `modes.rigor`)

Work through these steps in order. Check off each item as you complete it.
Re-run `/adopt` anytime to check remaining gaps.

---

## Step 1: Fix Blocking Gaps

None.

---

## Step 2: Fix High-Priority Gaps

### 2a. No game brief

**Problem**: `design/game-brief.md` does not exist. The design lives in `PRD.md`
and `plans/`, but minimal-tier skills (`/create-stories`, `/dev-story`) read only
the brief format.
**Fix**: `/reverse-document design game` — writes the brief from the code;
use `PRD.md` as the requirements reference while reviewing the draft.
**Time**: 1 session
- [ ] `design/game-brief.md` written and approved

---

## Step 3: Bootstrap Infrastructure

Not on the minimal path — the brief's build order is the plan. Next:
`/create-stories` (or `/dev-story` once stories exist).

---

## Step 4: Medium-Priority Gaps

### 4a. Naming conventions not set

**Problem**: `naming.*` is unset in `project.yaml`, so code review has no naming rule to check.
**Fix**: `/project-settings naming.*` — record the existing Python style (snake_case
modules and functions, PascalCase classes, `test_*.py` under `game/tests/`).
**Time**: 5 min
- [ ] `naming.*` recorded

### 4b. Performance budgets not set

**Problem**: `performance.*` is unset, so `/perf-profile` has no target frame time.
**Fix**: `/project-settings performance.*` — set the target FPS the game already runs at.
**Time**: 5 min
- [ ] `performance.*` recorded

---

## Step 5: Optional Improvements

None.

---

## Accepted Deviation: No Engine Name

The game must use pico2d (course requirement). The engine table supports only
Godot, Unity, Unreal and Web, so `engine.name` stays unset by decision. Instead:

- `engine.code_root: game`, `engine.test_root: game/tests`
- `commands.run`, `commands.test` (unittest, 444 tests pass on 2026-12-02)
- `CLAUDE.md` Technology Stack written by hand

Consequence: engine reference docs and engine-specific checks report NOT ASSESSED.
Use `lead-programmer` / `gameplay-programmer` instead of an engine specialist.

---

## What to Expect from Existing Stories

No stories exist yet. Stories created later from the brief use the current format.

---

## Re-run

Run `/adopt` again after Step 2 to verify the high gap is resolved.
