# Changelog

## 1.2.0 — 2026-12-18 — Right-click and browser navigation

- Add `rclick` and validate input arguments before activating Citrix.
- Select the browser address with Ctrl+L. Require an explicit option for a
  second Return and save captures in a private directory.

## 1.1.0 — 2026-12-07

Field fixes from a blind read of nested GitLab modules inside the VDI:

- Browser may be Chrome, not Firefox: session-specific omnibox/tab
  coordinates, the "Google 搜索" Enter pitfall, and Cmd+F → native Save As
  dialog (Escape ineffective; click Cancel) documented.
- GitLab raw/tree recipe: tree API before raw for nested module paths; omit
  `ref=master`; `[]` blob search is evidence; long raw pages navigated with
  focus → PageDown/PageUp/End (tail-first scan for "missing" methods).

## 1.0.0 — 2026-12-07

Initial release, distilled from a multi-day blind-OCR audit of an internal
GitLab reachable only inside a Citrix VDI:

- Window capture (`vdiwinid` + `screencapture -l`), Vision OCR with positional
  sorting (`ocr`), CGEvent input injection with focus guards (`vdiact`).
- Address-bar navigation recipe (Escape → focus → clear → `?nc=N` → Return →
  verify) with the autocomplete-merge and tab-misclick pitfalls documented.
- Coordinate math for Retina captures and `Read`-rendered images.
- Login-state probes (`/api/v4/user`, GraphQL/REST counts) and the
  hostname+marker pairing that eliminates watcher false positives.
- Background/timeout rules: 25 s auto-backgrounding, 600 s background kill,
  persistent event-only watchers, turn-budget stretching via chained short sleeps.
