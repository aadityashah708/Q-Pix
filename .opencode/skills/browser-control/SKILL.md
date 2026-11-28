---
name: browser-control
description: Operate a real browser like a human using the Playwright MCP server. Navigate pages, click elements, type into fields, take page screenshots, and extract content. Use when the user wants you to browse the web, fill forms, click through websites, or take screenshots of pages.
---

# Browser Control (via Playwright MCP)

A Playwright MCP server is wired into this project's `opencode.jsonc`. It exposes
tools like `browser_navigate`, `browser_click`, `browser_type`, `browser_snapshot`
and `browser_take_screenshot`. Open the tools in this session to see the exact
names and parameters.

## How to behave
- Open pages with `browser_navigate` (you can pass a `url`, and optionally
  `viewport` like `{"width": 1280, "height": 800}` for a human-sized window).
- After navigating, call `browser_snapshot` to see the interactive elements, or
  `browser_take_screenshot` to see the rendered page as an image.
- Click and type with `browser_click` / `browser_type`, passing textbox selectors
  from the snapshot.
- Press one action at a time and verify after each step — do not fire many clicks
  blindly. Nothing is visible until you take a snapshot or screenshot.

## First run note
The browser binaries are preinstalled via Playwright (`%LOCALAPPDATA%\ms-playwright`);
if `browser_navigate` ever reports the browser is missing, run
`npx playwright install chromium` once in this project.