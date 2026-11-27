# Case study: Wayfolio layout editor

A worked example of applying this skill to a dense, canvas-based tool.

## Context

- A local web editor for map-poster YAML.
- Users adjust a title card, legend, labels, theme, and export a PDF.
- The map preview is the primary content; the right panel is the inspector.
- Export/rebuild can take 5–30 seconds; cheap text edits take 0.3–1.5s.

## Problems found in the first audit

1. The right panel was a single 380px column of eight sections; settings were hard to find.
2. Three different “apply” paths: auto-preview, explicit apply for labels/theme, save to YAML. The footer only said “pending: N”.
3. Label mode drew 41 overlapping boxes on the canvas; selecting the intended label was unreliable.
4. The mobile header overflowed and shortened labels only at 720px.
5. A stale CSS file + new HTML produced a broken layout; asset versioning was missing.
6. The legend column formula counted data items but not the “metro station” cell, so transit always wrapped to two rows.

## Design decisions

### Frame and density

- Paper/ink warmth instead of blue-white SaaS.
- Display face for identity, CJK sans for UI, mono for coordinates/status.
- Compact controls (32–36px), generous outer margins; the canvas stays dominant.
- Inspector width 320px desktop, 300px at ≤1200px; drawer at ≤980px.

### Information architecture

- Inspector header with a single “Properties” focus.
- Sections are cards, not one endless rule-separated list.
- Global context (place/paper) stays at the top.
- Expensive operations use a separate apply/rebuild step.

### States

- Dirty/pending is visible, not only a number.
- Expensive actions show duration.
- Drawer focus trap and Escape.
- Exact overflow detection via PDF text bounds; red box + status message.

### Typography and tokens

```css
--bg: #e8e3d6;
--surface: #fffdf8;
--ink: #18231b;
--muted: #61705f;
--line: #d8d1c0;
--accent: #0b5d6b;
--gold: #d9900a;
--radius-control: 8px;
--radius-panel: 12px;
```

- Contrast measured: labels 5.18:1, section titles 7.4:1, status bar 9.9:1.
- Breakpoints verified: 390, 430, 600, 720/721, 768, 820/821, 900, 980, 1024, 1100, 1200, 1366, 1500.
- No horizontal overflow at any of those widths.

## What was deliberately not done

- No marketing hero, floating nav, or spring animation inside the tool.
- No full visual rewrite of the map canvas.
- No multi-select labels in v1; batch by type first.
- No autosave by default; explicit save + dirty warning is safer for a YAML source of truth.

## Transferable lessons

1. Fix the **state model** before the palette. Users forgive plain visuals, not “did my change save?”.
2. Count **real layout cells**, not data items. The metro station cell caused a two-row bug that width could never fix.
3. Measure, don’t guess: Typst `measure`/PDF text bounds beat width-to-column magic numbers.
4. Use one asset version query after CSS/JS edits; stale assets can look like a catastrophic layout bug.
5. The first screen a user sees after a redesign is often a cached mix of old and new. Verify with a hard refresh and a version query.
6. Dense tools need **one object at a time** in the inspector, not every property at once.
