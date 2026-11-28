---
name: desktop-control
description: Control the real Windows desktop like a human. Take and view screenshots, move and click the mouse, type text, press hotkeys, focus windows, and launch apps. Use when the user asks you to operate their actual desktop, screen, other programs, or click/type anywhere on the machine.
---

# Desktop Control (Windows)

You can operate the user's real Windows desktop like a human. Helper scripts live
in `scripts/`. Save all screenshots into `shots/`.

## Seeing the screen
Run `scripts/screenshot.ps1` (defaults to `shots/screen.png`). Then use the Read
tool on the PNG file to actually see the desktop. The screenshot is the whole
screen; focus a window first if you want one app on top.

## Mouse
`scripts/mouse.ps1 -X 500 -Y 300 -Action click`
- Actions: `click` (left), `right`, `double`
- Coordinates are pixels measured from the top-left corner of the screen.

## Typing text
`scripts/type.ps1 -Text "Hello there"` — types exact text into the focused field.
Uses clipboard + Ctrl+V so every character comes through safely.

## Hotkeys
`scripts/hotkey.ps1 -Keys "^{s}"` sends Ctrl+S. Common patterns:
- `%{TAB}` = Alt+Tab, `"^{c}"` = Ctrl+C, `"^v"` = paste, `"{ENTER}"`, `"%{F4}"` = Alt+F4

## Windows & apps
- List open windows: `scripts/list-windows.ps1`
- Bring a window to front: `scripts/focus-window.ps1 -TitleMatch "Notepad"`
- Launch an app: `scripts/open.ps1 -Target "notepad"` (any exe, folder, or `start:` URI)

## Workflow for any desktop task
1. Screenshot, then Read the PNG to see the current state.
2. Decide the next human action (click, type, hotkey, scroll).
3. Perform it via the matching script.
4. Screenshot again and verify the result visually.
5. Repeat until the task is done, then confirm success with a final screenshot.