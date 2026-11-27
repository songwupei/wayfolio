---
name: design-ux
description: Use when designing, redesigning, or reviewing a web interface; when choosing typography, color, spacing, motion, or responsive behavior; when a dense tool UI needs clearer hierarchy and states; or when a marketing page needs a distinct visual direction. Not for generating images, print PDFs, or backend architecture.
---

# Design UX

Design the **decision**, not the pixels. A good interface makes the next action obvious, shows what changed, and feels like one system.

Load only the references needed:

- `references/audit-checklist.md` — audit an existing page.
- `references/patterns.md` — dense tool / marketing / state patterns.
- `references/wayfolio-case.md` — a worked case study.
- `references/tokens.css` — starter token sheet.

## 0. Classify before styling

| Type | Primary goal | Default density |
| --- | --- | --- |
| Marketing / brand | desire, trust, differentiation | airy |
| Product / tool | speed, clarity, low error | compact |
| Content / docs | reading rhythm, findability | medium |
| Hybrid | one clear primary job | medium |

Do not apply marketing-page rules (huge hero, one section per screen, floating nav) to a tool. Do not apply tool rules (dense forms, inspector panels) to a brand page.

## 1. Write a one-screen brief

Before code, state:

1. **Who** uses it and in what context.
2. **The one job** of this screen.
3. **Primary action** (only one).
4. **Three adjectives** for the feel.
5. **Anti-goals** (what it must not become).
6. **One distinctive move** (type, color, spatial, or motion).

If these cannot be stated in six lines, the page is not ready to style.

## 2. Audit the current state

Capture 390 / 768 / 1440 widths. For each, list:

- What draws the eye first; is it the primary action?
- Where does the user hesitate or scroll unnecessarily?
- Which states are missing: loading, empty, error, dirty, saved?
- Which controls are below 24px targets or lack focus rings?
- Which text fails 4.5:1 contrast?
- Which sections repeat the same hierarchy?

Use `references/audit-checklist.md` for the full pass.

## 3. Build the system before the page

### Typography

- Pick a **display**, **body**, and **mono** role. Do not default to Inter/Roboto/system-only unless the brand is deliberately neutral.
- Use 3–5 sizes, not ten. Tool body 13–15px; marketing body 16–18px.
- Numbers in tables, coordinates, and units use `font-variant-numeric: tabular-nums`.
- CJK: prefer a real CJK face; never let Latin fallback decide the line height.

### Spacing

- Use a 4/8 scale: 4, 8, 12, 16, 24, 32, 48.
- Tool controls 32–36px high; touch surfaces 40–44px.
- Group with proximity first, borders second. Do not put a card around everything.

### Color

- Define roles, not hex soup: `bg`, `surface`, `ink`, `muted`, `line`, `accent`, `success`, `warning`, `danger`.
- 60% background, 30% surface/ink, 10% accent.
- One accent for action; a second warm color only for emphasis.
- Verify contrast in the actual surface, not against white.

### Shape and depth

- One radius family: 6–8px controls, 10–14px panels, pills only for status.
- Two shadows maximum: raised and overlay. Do not combine glow, blur, and gradient on every card.

## 4. Choose the layout

### Dense tool

```text
top bar: identity · context · status · primary action
main: canvas / table (flex) + inspector (300–340px)
footer: status, errors, save state
```

- Inspector is object-first: select an object, show only its properties.
- Sticky inspector header; collapsible groups; no 8-section endless scroll.
- Keep the canvas dominant; panel width must not exceed ~22% on desktop.
- Mobile: inspector becomes a drawer with focus trap and Escape to close.

### Marketing

- One idea per viewport; real product evidence over abstract cards.
- Max content width 1200–1440px; equal left/right edges.
- Type and one strong image can carry the page; do not fill every slot.
- Motion: one entrance and one or two deliberate moments, not ambient noise.

## 5. Design states, not screens

Every interactive surface needs:

`default · hover · focus-visible · active · disabled · loading · empty · error · success`

For editors, also model:

`dirty · previewing · pending-apply · applied · saved`

Rules:

- Cheap edits preview immediately.
- Expensive edits (rebuild, export, remote save) are explicit and show progress.
- “Save” and “Apply” must have a stated relationship. Prefer: save applies pending work first, so YAML/state and preview cannot diverge silently.
- Never hide unsaved work behind a single small footer number.

## 6. Motion

- 120–240ms for feedback and continuity; 300–400ms for overlays.
- Animate transform/opacity, not layout.
- Springs only for physical/playful products; tools get eased fades and slides.
- Respect `prefers-reduced-motion`.
- No looping decorative animation behind text.

## 7. Accessibility is part of the design

- WCAG AA contrast: 4.5:1 body, 3:1 large text and UI boundaries.
- Visible `:focus-visible` ring on every control.
- Label every input; placeholder is not a label.
- Keyboard: Escape exits mode, Tab order follows visual order, dialogs trap focus and restore it.
- Do not encode meaning with color alone.
- Target sizes: 24px minimum, 40–44px for touch.
- Use `aria-live` for status, `aria-expanded` for drawers, and `aria-hidden` for decorative layers.

## 8. My defaults (adapt, don’t blindly copy)

- Prefer paper/ink warmth over blue-white SaaS defaults.
- Prefer a serif/display face for identity, a clean CJK sans for UI, mono for data.
- Generous outer margins, compact inner controls: contrast between calm frame and dense work area.
- Gold/ochre as the action accent; teal/green as structure; avoid purple gradients.
- Shadows should feel like paper lift, not neon glow.
- One strong spatial idea beats ten small decorations.

## 9. Never ship

- Purple gradient + white cards + Inter as the default “AI design”.
- Every section in an identical card grid.
- A huge hero inside a productivity tool.
- Three different apply/save buttons with no state model.
- Icon-only controls without labels or tooltips.
- Text over a busy image without a real contrast strategy.
- Placeholder lorem, fake dashboards, or invented metrics.
- Animation on every hover; blur/glass everywhere.
- A mobile layout that is only a squeezed desktop.

## 10. Review rubric

Score 0–2 each; ship at 16/20 or above.

1. Primary action obvious in 3 seconds.
2. Hierarchy: one H1, clear sections, no competing accents.
3. Type: roles, scale, line length, CJK/Latin pairing.
4. Color: roles, contrast, restraint.
5. Spacing: 4/8 rhythm, grouping by proximity.
6. States: loading, empty, error, disabled, dirty/saved.
7. Accessibility: focus, labels, keyboard, targets.
8. Responsive: 390/768/1440, no horizontal overflow.
9. Motion: purposeful, reduced-motion safe.
10. Distinctiveness: one memorable move, no template smell.

## 11. Verify before handoff

- Screenshots at 390, 768, 1440.
- Keyboard-only pass: Tab, Shift+Tab, Enter, Escape.
- Contrast check on the real surfaces.
- No console errors, no horizontal scroll, no clipped text.
- Loading and error states tested with real latency/failure.
- If it is a tool: verify the save/apply state after every expensive action.

## Output format

When asked to design or review, return:

1. **Brief** (who / job / action / adjectives / anti-goals).
2. **Audit** (top 5 issues, evidence).
3. **Direction** (tokens + layout + one distinctive move).
4. **Changes** (prioritized P0/P1/P2).
5. **Verification** (what was checked).

Keep opinions tied to user tasks; “looks better” is not a reason.

## Reuse

This skill lives at `.agents/skills/design-ux/` in the project.

For personal reuse across projects:

```bash
mkdir -p ~/.dsh/skills
cp -r .agents/skills/design-ux ~/.dsh/skills/
```

For Claude Code / Codex, copy the same folder into that agent’s skills directory; the frontmatter uses the standard `name` + `description` fields.
