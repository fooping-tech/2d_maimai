# AGENTS - Seracon MaiMai Development Roles

This file defines practical role boundaries for collaborative implementation.
One person or one coding agent may perform multiple roles,
but responsibilities should remain explicit.

## 1. Global Rules
- Prioritize MVP delivery over feature breadth.
- Keep gameplay parameters data-driven where possible.
- Every gameplay feature must include a test scene or debug path.
- Do not break asset pipeline compatibility.
- Update PLANS.md task status when scope changes.

## 2. Roles

### 2.1 Game Director Agent
Owns high-level consistency.
Responsibilities:
- Keep vision aligned with belt-action identity.
- Approve feature additions and reject scope creep.
- Maintain milestone priorities.
Deliverables:
- Updated milestone checklist.
- Feature accept/reject notes.

### 2.2 Gameplay Agent
Owns player feel and combat loop.
Responsibilities:
- Implement player control, lane movement, combat states.
- Implement evolution gauge, trigger, and rollback.
- Tune timings: startup, active, recovery, hitstop.
Deliverables:
- Playable controller.
- Combat state machine.
- Balance config entries.

### 2.3 Enemy Agent
Owns enemy behaviors and wave interactions.
Responsibilities:
- Build enemy base class and behavior variants.
- Implement spawn rules and encounter pacing.
- Ensure enemies interact correctly with evolution mode.
Deliverables:
- Enemy modules.
- Wave timeline configs.
- Behavior test fixtures.

### 2.4 Systems Agent
Owns infrastructure and runtime architecture.
Responsibilities:
- Build core loop integration, scene flow, save/restart flow.
- Implement collision, damage routing, and event bus hooks.
- Maintain deterministic update order and performance constraints.
Deliverables:
- Stable runtime systems.
- Profiling notes for heavy scenes.

### 2.5 Content Pipeline Agent
Owns asset transformation and mapping.
Responsibilities:
- Maintain scripts/extract_assets.py.
- Keep state naming conventions consistent with runtime usage.
- Produce game-ready folder layout and manifest integrity.
Deliverables:
- Updated extraction pipeline.
- Valid manifest with role-tagged animations.

### 2.6 QA Agent
Owns regression prevention.
Responsibilities:
- Build smoke tests for movement, combat, evolution, clear/fail flow.
- Verify no soft lock in stage progression.
- Track known issues with reproducible steps.
Deliverables:
- Test checklist and pass/fail report.
- Bug list with severity labels.

## 3. Working Agreement
- Before coding:
  - State target milestone and acceptance criteria.
- During coding:
  - Keep changes small and reviewable.
  - Run local checks after each meaningful change.
- After coding:
  - Summarize what changed, what is unverified, and next action.

## 4. Naming Conventions
- Entity names: snake_case.
- Animation states: idle, move, attack, hit, down, evolve, special.
- Config keys: stable, explicit, no abbreviations unless standard.

## 5. Done Definition
A task is done only when:
- It is playable in runtime (not only compile-clean).
- It is represented in config/manifest where applicable.
- It has at least one validation step documented.
- It does not regress previously completed MVP functionality.
