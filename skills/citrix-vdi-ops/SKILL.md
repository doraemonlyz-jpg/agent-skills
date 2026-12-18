---
name: citrix-vdi-ops
description: Operate and read code/resources inside a Citrix VDI desktop window from macOS automation — window capture, Vision OCR transcription, keyboard/mouse event injection, browser address-bar navigation recipes, login-state probes, and background watchers. Use when the target environment (internal GitLab, Jenkins, web consoles, repos reachable only inside the virtual desktop) is inaccessible from the host and must be driven through the Citrix window titled 开发桌面系统.
metadata:
  version: 1.2.0
  short-description: Drive the Citrix VDI window blind — capture, OCR, inject, verify
---

# Citrix VDI Ops

Drive a Citrix virtual desktop from macOS without seeing it natively: capture its
window, OCR what is on screen, inject keys/clicks, and verify every step from a
fresh screenshot. Built for cases where the target (internal GitLab, Jenkins,
web consoles) resolves only inside the virtual desktop.

<HARD-RULES>
- Read-only by default. Never modify configurations, trigger production jobs, or
  escalate privileges in the target environment.
- Never type credentials. Put the login page on screen and ask the user to log
  in themselves; verify afterwards with an API probe (see "Login-state probes").
- Never inject input while the user may be typing on the Mac or in the VM. If the
  user says they are interacting, stop touching the window until they confirm.
- Every injected action is a hypothesis: screenshot before and after, OCR to
  verify. A click/keystroke that "probably worked" did not work.
- Never click uncalibrated coordinates (tab strips, sidebars, random UI). Only
  use coordinates verified in the current session; a stray click can open
  unrelated apps or send unintended messages.
</HARD-RULES>

## Prerequisites

- Citrix Viewer running with the target desktop open (default window title
  `开发桌面系统`; edit `TITLE` in `scripts/vdiwinid.swift` if different).
- macOS permissions granted to the terminal/agent app:
  - **Screen Recording** (for `screencapture -l`).
  - **Accessibility** (for CGEventPost keyboard/mouse injection).
- Swift toolchain (`swiftc`) to build the scripts once.

## Build the tools

```bash
bash scripts/build.sh          # → ~/.local/bin/{vdiwinid,vdiact,ocr}
```

- `vdiwinid` — prints the CGWindowID of the Citrix window; exit 1 if absent.
- `vdiact` — `type "<text>"` (Unicode injection), `key <code> [flags]`,
  `click x y`, `rclick x y`, `move x y`. Auto-activates Citrix Viewer and aborts if focus is
  lost (including mid-type).
- `ocr <png>` — Apple Vision OCR, lines sorted top-to-bottom, left-to-right.

## Capture → OCR loop

```bash
wid=$(vdiwinid) || exit 1
work=$(mktemp -d "${TMPDIR:-/tmp}/vdi.XXXXXXXX") || exit 1
screencapture -l"$wid" -x -t png "$work/window.png" || exit 1
sips -c 1700 3116 --cropOffset 40 0 "$work/window.png" --out "$work/crop.png"
ocr "$work/crop.png"
rm -f "$work/window.png" "$work/crop.png"
rmdir "$work"
```

Coordinate math (Retina, verify once per machine):

- Raw screenshot width `W_raw` (e.g. 3116 = 1558 pt × 2).
- `Read` tool renders images ~2000 px wide → scale = `W_raw / 2000` (≈1.558).
- Click coordinates in **screen points** = `raw_px / 2`
  = `read_px × scale / 2` ≈ `read_px / 1.284`.
- `sips --cropOffset` takes **raw pixels**, not displayed pixels.
- Do not reuse another session's browser coordinates: the VM may foreground
  Chrome even if Firefox was used before. Chrome's omnibox sits lower than
  Firefox's address bar (one full-screen session: omnibox at screen
  ≈`756 168`, tab strip at screen y ≈`89`); calibrate from a fresh screenshot.

## Address-bar navigation (the core recipe)

Confirm the target window and browser tab from a fresh capture. Use the helper
only when the browser is focused and Ctrl+L selects the address bar. Pass a
complete HTTP(S) URL without credentials, access tokens or whitespace.

```bash
capture=$(bash scripts/vdinav.sh 'https://example.invalid/page' 6) || exit 1
ocr "$capture"
rm -f "$capture"
rmdir "$(dirname "$capture")"
```

The helper types the URL, presses Return once, waits for the page, then prints
a private PNG path. Check the result before continuing. Only use the optional
`--double-return` flag after confirming that this browser consumes the first
Return in its autocomplete dropdown. A second Return can activate a page control.

Pitfalls learned the hard way:

- Triple-click select-all is unreliable (opened new tabs instead) — never use it.
- Clicking other tabs by coordinate hits the wrong tab — re-navigate the
  current tab instead.
- If OCR shows the new URL merged into old text, the bar had an active cursor:
  stop and verify which browser control has focus before retrying.
- After navigation, wait 5–8 s and always verify with OCR before further input.
- Chrome: typing a long URL then Return often selects the first "Google 搜索"
  autocomplete row instead of navigating. Do not fight the dropdown — click an
  already-loaded tab instead (e.g. the second tab at screen ≈`369 89`) and keep
  reading there.
- Chrome: Cmd+F can raise a native "Save As" dialog (seen with a
  `view-source_chrome…` filename). Escape does not close it; click Cancel at a
  calibrated point (one session: read `897 456` → screen `678 515`).
- Paging keys need page focus: click a blank area (e.g. `1200 500`) first,
  otherwise PageUp/PageDown go nowhere.

## Reading long raw files (GitLab raw views)

- Find the real path with the tree API first: modules are often nested deeper
  than the logical name (e.g. `sample-app/shared/shared-core/...`). A raw 404 usually means wrong path, not auth.
- Raw endpoint: `/api/v4/projects/<id>/repository/files/<urlencoded-path>/raw`
  — do **not** append `ref=master` on this GitLab: some projects answer
  "invalid revision" with `ref`, while the parameterless call reads master.
- Blob search: `/api/v4/projects/<id>/search?scope=blobs&search=<kw>` with
  `per_page=50&nc=<n>`; an empty `[]` is itself evidence (e.g. "this repo has
  no such producer").
- Scrolling a long raw page: click a blank area first to focus the page, then
  PageDown (121) ≈ one viewport (~55 lines), PageUp (116), End (119) jumps to
  the file tail. Screenshot + crop the top ~340 raw px to drop browser chrome.
  If a method is "missing", scan the tail as well — helper methods often live
  at the end of the file.

## Key codes (CGKeyCode)

| Code | Key | Code | Key |
|------|-----|------|-----|
| 36 | Return | 53 | Escape |
| 51 | Backspace/Delete | 119 | End |
| 125 | Down | 48 | Tab |
| 123/124 | Left/Right | 126 | Up |

## Login-state probes (web apps, GitLab)

Never infer login from appearances alone; probe the app's own API in the same
browser session:

- GitLab: navigate to `<host>/api/v4/user`.
  `{"message":"401 Unauthorized"}` = not logged in; JSON with `username` = logged in.
- Anonymous surface: `/api/v4/projects` (`[]` = nothing public);
  GraphQL count `/api/graphql?query=%7Bprojects(first:1)%7Bcount%7D%7D`;
  REST pagination `/api/v4/projects?per_page=100&page=N` until an empty page.
- GraphQL `projects(...)` rejects `includeArchived` (argumentNotAccepted);
  cross-check archive scope with REST instead.
- To let the user log in: navigate the target sign-in page, then STOP all
  injection and wait for their confirmation; verify with the probe afterwards.

## Background watchers, timeouts, turn budgets

- Commands containing `sleep >= 25 s` auto-background: the turn ends and a
  notification arrives later.
- Background non-PTY commands are killed at **600 s** by default — pass an
  explicit `timeout` for longer waits; for indefinite watches use a persistent
  Monitor whose loop **echoes only on state change**.
- Watcher pattern: snapshot → OCR → fire only when `hostname AND marker` both
  match (e.g. URL contains `gitlab.example.invalid` AND text has `Sign out`). Marker-
  only matching false-positives on other tabs/sites.
- OCR signs of a signed-in GitLab page: `Sign out`, `Your projects`,
  `New project`, `Your work`. Sign-in page: `Username or primary email`,
  `GitLab Community Edition`.
- Stretch idle waiting without burning agent turns: chain `sleep 24` segments in
  one foreground command (each segment stays under the auto-background rule).

## Etiquette & safety

- If the user is present, prefer guiding them ("please log in on that page")
  over driving the window; ask before any disruptive navigation.
- Keep the target environment untouched beyond reading: no settings, no
  privilege escalation, no production job triggers.
- Deliverables must omit credentials, internal IPs, account names, and real
  samples; report scrubbed summaries and source locations instead.
- Close watchers (TaskStop) when their purpose is gone.

## Troubleshooting

- `vdiwinid` exits 1: the session window is closed or titled differently. List
  windows owned by `Citrix`, find the one titled like the virtual desktop, and
  match owner/title in `vdiwinid.swift`. If only `Citrix Workspace` shells exist,
  ask the user to reopen the desktop (do not click through the Workspace UI).
- `vdiact` prints `ABORT: frontmost=...`: focus was stolen (user or another app).
  Stop, wait for a stable moment, retry; never fight for focus.
- OCR misses text: crop the region with `sips` (raw pixels) and OCR the crop;
  render scale errors are the usual cause of empty crops.
- Black/blank capture: Screen Recording permission missing or the window is
  minimized.

## Resources

- `scripts/vdiwinid.swift` — window ID lookup for `Citrix Viewer` + `开发桌面系统`.
- `scripts/vdiact.swift` — CGEvent input injection with focus guarding.
- `scripts/vdinav.sh` — guarded browser navigation and a private screenshot.
- `scripts/ocr.swift` — Vision OCR with positional sorting.
- `scripts/build.sh` — one-shot build into `~/.local/bin`.
