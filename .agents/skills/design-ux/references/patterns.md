# UI patterns

Concrete patterns to adapt, not templates to paste blindly.

## Dense tool shell

```text
┌ top bar 56–64px ────────────────────────────────┐
│ identity   context / breadcrumb   status  action│
├────────────── canvas / table ───────────┬─ inspector 300–340px ─┤
│                                        │ sticky object header   │
│  primary work surface                  │ selected object props  │
│                                        │ advanced (collapsed)   │
├────────────────────────────────────────┴────────────────────────┤
│ status / save state / errors                                  │
└────────────────────────────────────────────────────────────────┘
```

- Canvas must remain the largest region. On desktop, inspector ≤ 22% width.
- Inspector is **object-first**: select the object, show only its properties.
- Use a sticky inspector header and 2–4 collapsible groups. Avoid 8+ permanent sections.
- Put global context (project, document, paper size) in the top bar or a fixed block.
- On ≤980px, turn the inspector into a right drawer: overlay, focus trap, Escape, return focus.

## Object-first inspector

```text
[Title card] [Legend] [Footer] [Attribution]
───────────────────────────────────────────
Title card
  Content        Title / coordinates
  Typography     size / font / tracking
  Geometry       X / Y / width / height
  Fit            reflow / shrink / clip
```

- Selecting on canvas highlights the object and switches the inspector.
- Keep the selected object’s name and type visible.
- Put destructive/reset actions at the bottom, separated.
- Show computed values (measured height, effective columns) next to editable ones.

## Forms

- Label above control; unit in the label (`Width (mm)`).
- 2-column rows only for naturally paired values (X/Y, min/max, width/height).
- Controls 32–36px high; 40–44px touch.
- Use `inputmode="decimal"` for numeric mobile inputs.
- “Auto” is a real state: empty field + `placeholder="auto"`, never a magic `0`.
- Validate on blur/change, not on every keystroke; show errors inline.
- Sliders always pair with a numeric value; never make a slider the only control.
- Color inputs pair with a text hex value for precision.

## Save / apply state machine

Use one visible model:

```text
saved ──edit──▶ dirty ──preview──▶ previewing
  ▲                                  │
  │                                  ├─ cheap edit: preview latest
  │                                  └─ expensive: pending-apply
  └──────── save (applies pending first) ────────┘
```

Rules:

- Cheap edits: text, position, width, visibility → immediate preview.
- Expensive edits: theme, palette, POI levels, label overrides → explicit “Apply” with duration.
- Save applies pending work before writing, or warns that the preview is stale.
- Export applies everything, then runs the build and verifies.
- Show a state pill in the top bar: `Saved · preview current`, `Unsaved · 2 pending`, `Rebuilding 12s`, `Error`.
- Warn on close/reload/switch when dirty.
- Keep a draft snapshot if the user reloads accidentally.

## Loading and errors

- Initial load > 1s: skeleton or step list, not a spinner alone.
- Long rebuild: show current step and elapsed time; allow cancel if safe.
- Errors: summary in the status bar, details in a dismissible panel; keep the failed input intact.
- Distinguish “nothing here” (empty) from “could not load” (error) from “still loading”.
- After success, say what changed and where it was saved.

## Canvas / label editing

- 41 overlapping labels are not clickable by hand. Provide a searchable list.
- Selecting a label should dim the others and keep the selected one on top.
- Dragging on canvas is a shortcut; the list is the reliable path.
- Show a small badge for manual overrides and a “restore automatic” action.
- Batch operations by type (show/hide category) beat multi-select for v1.
- When a label is moved, distinguish “preview moved” from “applied to basemap”.
- Provide Escape to exit the mode and a visible mode label.

## Marketing page

- One idea per viewport; real product evidence over abstract feature cards.
- Hero: display type + one strong image/artifact, not a gradient blob.
- Max width 1200–1440px; equal left/right edges.
- One distinctive move: editorial type, a drawn object, a strong grid break, a real photograph.
- Motion: one entrance, one or two moments; no ambient loops.
- Footer is a closing section, not a link dump.
- Do not fake UI screenshots; build a real small UI or use a real product capture.

## Mobile

- Tools: inspector drawer, canvas first, primary action in the top bar.
- Marketing: single column, hero image after the promise, tap targets 44px.
- Avoid two-line buttons; shorten labels at breakpoints instead of letting them wrap.
- Test 390px, not just 768px.
- Do not hide critical actions behind hover.

## Anti-patterns

- Purple gradient + white cards + Inter as the default “AI design”.
- Every section in the same card grid.
- A giant hero inside a productivity tool.
- Three save/apply buttons with no state model.
- Icon-only controls with no label or tooltip.
- Text over a busy image without a contrast strategy.
- Placeholder dashboards and invented metrics.
- Motion on every hover; glassmorphism everywhere.
- A mobile layout that is only a squeezed desktop.
- Hiding the primary action in a “more” menu without a reason.
