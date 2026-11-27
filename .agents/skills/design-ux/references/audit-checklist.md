# UI / UX audit checklist

Use this before changing a page. Capture screenshots at 390, 768, and 1440 first; audit the real content, not a lorem mock.

## 0. Context

- [ ] Who is the user and what are they trying to finish?
- [ ] What is the one primary action on this screen?
- [ ] What can wait until a second screen?
- [ ] Is this a tool, a marketing page, a document, or a hybrid?
- [ ] What is the current failure mode: slow, confusing, ugly, or untrustworthy?

## 1. First impression

- [ ] In 3 seconds, can you tell what this page is for?
- [ ] Does the eye land on the primary action, or on decoration?
- [ ] Is there one clear H1?
- [ ] Does the page look like a specific product, or a template?
- [ ] Is the density appropriate for the task?

## 2. Information architecture

- [ ] Are sections named by user goals, not internal data models?
- [ ] Is the primary object selectable (card, row, label, block)?
- [ ] Does selecting an object reveal only relevant properties?
- [ ] Are advanced options behind progressive disclosure?
- [ ] Is there a persistent place for global context (project, document, account)?

## 3. Hierarchy and layout

- [ ] Is there one dominant element per region?
- [ ] Are related controls grouped by proximity before borders?
- [ ] Is the canvas/content area dominant in a tool?
- [ ] Are margins and gutters consistent (4/8 rhythm)?
- [ ] Does the page avoid a wall of identical cards?
- [ ] Is the reading measure under ~75 characters for prose?

## 4. Typography

- [ ] Are there distinct display/body/mono roles?
- [ ] Are there 3–5 sizes rather than many one-off sizes?
- [ ] Are numbers tabular where they align?
- [ ] Is CJK paired with a real CJK face, not fallback?
- [ ] Are line heights comfortable for the density?
- [ ] Are labels distinguishable from values?

## 5. Color and contrast

- [ ] Are colors defined as roles (`bg`, `surface`, `ink`, `muted`, `line`, `accent`)?
- [ ] Does body text reach 4.5:1 on its actual surface?
- [ ] Do large text and UI boundaries reach 3:1?
- [ ] Is the accent reserved for action/emphasis?
- [ ] Is meaning conveyed by more than color?
- [ ] Does the dark/light theme preserve hierarchy, not just invert colors?

## 6. Controls and forms

- [ ] Does every input have a visible label?
- [ ] Are units and constraints visible next to the field?
- [ ] Are defaults and “auto” states explicit?
- [ ] Are errors placed next to the field and summarized?
- [ ] Are disabled states obviously disabled, with a reason where useful?
- [ ] Are targets at least 24px, and 40–44px on touch?
- [ ] Is there a visible focus ring on every control?

## 7. States

- [ ] Default, hover, focus, active, disabled.
- [ ] Loading with progress for slow operations.
- [ ] Empty state with a next action.
- [ ] Error state with recovery, not just “failed”.
- [ ] Success state that says what changed.
- [ ] Dirty / saved / pending-apply for editors.
- [ ] Offline/timeout/retry where relevant.

## 8. Save and apply semantics

- [ ] Is “save” different from “apply”? If yes, is the difference visible?
- [ ] Can YAML/state and preview diverge silently?
- [ ] Does leaving the page warn about unsaved work?
- [ ] Do expensive operations show duration and allow cancellation?
- [ ] Does exporting apply pending work first?
- [ ] Is undo/redo scoped to the current document?

## 9. Keyboard and accessibility

- [ ] Tab order follows visual order.
- [ ] Escape exits modes, dialogs, and drawers.
- [ ] Dialogs trap focus and restore it on close.
- [ ] Drawers announce `aria-expanded` and return focus.
- [ ] Status updates use `aria-live`.
- [ ] Icons have accessible names.
- [ ] `prefers-reduced-motion` is respected.
- [ ] No keyboard trap without an escape.

## 10. Responsive

- [ ] 390: no horizontal scroll; primary action reachable.
- [ ] 768: panels become drawers or stack; canvas still usable.
- [ ] 1440: no over-stretched text; content width capped.
- [ ] Controls do not wrap into unreadable two-line buttons.
- [ ] Touch targets remain adequate.
- [ ] Sticky headers do not consume most of the viewport.

## 11. Motion

- [ ] Motion explains a change (enter, expand, reorder), not decorates.
- [ ] 120–240ms for feedback; 300–400ms for overlays.
- [ ] Only transform/opacity animate.
- [ ] No infinite background animation behind text.
- [ ] Reduced-motion fallback exists.

## 12. Content

- [ ] Real names, real numbers, real edge cases.
- [ ] No lorem ipsum or invented metrics in a shipped screen.
- [ ] Microcopy says what happened and what to do next.
- [ ] Units are visible and consistent.
- [ ] Chinese/English terminology is consistent.

## Output

Return:

1. **Top 5 issues** with screenshot/selector evidence.
2. **What is working** (do not rewrite it).
3. **Direction** (tokens, layout, one distinctive move).
4. **P0/P1/P2 changes**.
5. **Verification plan** (widths, states, keyboard, contrast).
