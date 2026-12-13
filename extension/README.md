# Librarian extension (milestone 1)

Build: `node extension/build.mjs` (needs `bun`) -> `extension/dist/`
Test build: `node extension/build.mjs --test` -> `extension/dist-test/` (adds host access to 127.0.0.1 and writes the result into the page DOM so Playwright can read it; never ship it).

Install in Chrome: `chrome://extensions` -> Developer mode -> Load unpacked -> `extension/dist`.
Use: open a patient's chart in the EMR, click the toolbar button "ספרן". Click it again to re-read (a reset).

Permissions: `activeTab` + `scripting` only. No host permissions, no network calls of its own, nothing stored.

Test: `.venv/bin/python eval/panel_check.py --ext "$PWD/extension/dist-test" --cells A:3:3,B:3:3,C:3:3 --pids P001,P003`
