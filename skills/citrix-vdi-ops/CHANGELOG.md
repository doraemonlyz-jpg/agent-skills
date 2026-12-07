# Changelog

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
