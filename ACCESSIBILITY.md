# Desktop accessibility

The desktop targets WCAG 2.2 Level AA. Keyboard, browser accessibility-tree, contrast, zoom and reflow checks run on the actual production bundle. Human speech output and physical touch have separate acceptance records. [Qualification and limitations](docs/ui-audit/phase-7.13/README.md)

## Using the desktop

- Press Tab at the start of the page to reach **Skip to application**. Enter moves focus into the active main region. Use **Applications** on wide layouts and **Open navigation** on small ones. Both expose the same destinations. The selected destination has a text-weight and edge marker.
- Tab and Shift+Tab move between controls. Buttons accept Enter and Space. The browser handles selects and checkboxes. In the command palette, type to filter, use arrow keys to choose, Enter to open and Escape to return. The shortcut is shown on the palette button. During text entry the editor retains its normal shortcuts.
- In a saved chat, Enter submits and Shift+Enter inserts a newline. Composition Enter accepts the candidate. A status describes the run while the response stays in conversation history. Open a named file-and-line citation to inspect its excerpt. Escape returns to the citation. On a narrow screen the source opens as a dialog.
- On Desktop, focus a floating window title bar and press arrows to move or Shift+arrows to resize. Snap, maximize, restore, minimize and close have buttons. A minimized window has a taskbar control. Quick Chat has a **Move panel** select for placement. The tab sequence stays inside native modal dialogs while they are open.
- Memory editing moves focus to the content. A successful removal returns focus to **Add memory**. Approval previews move focus to the operation and file heading. Inspect the consequence and full change before choosing a decision. Escape leaves it pending. The rejection and history workflows are covered by the Approval Center suite.

## How the layout works

The workbench reserves space for the header and gives the active app the remaining height. Grid and flex children can shrink below their content's preferred width. Text wraps, while a wide code sample or table scrolls inside its own container. At narrow widths the rail becomes a drawer. At narrow widths or short heights, File Explorer wraps its controls and lets the whole file view scroll vertically. This lets a user move from the search tools to a result even when the tools fill the visible area.

The conversation composer stays in its own layout row. Window bounds are calculated from their actual host. Quick Chat uses viewport-constrained CSS placement. Native dialogs provide focus containment and browser-managed return focus. When a DOM control disappears as a result of an operation, the component explicitly restores focus to a meaningful surviving control. Background data updates should leave the user's focus alone.

## Manual Windows and touch qualification

From the repository root with the installed project dependencies, run the following in PowerShell. The helper mounts the local production build, creates disposable history and a rehearsal directory, and supplies a deterministic provider. Close the private browser window and press Enter in the terminal when finished.

```powershell
Push-Location os_frontend
npm.cmd run build
Pop-Location
.\llm-os\.venv\Scripts\python.exe -I -X utf8 docs/ui-audit/phase-7.13/verify.py --manual
```

1. Open the printed loopback URL in a private Chrome window. Use **Windows+Ctrl+Enter** to start Narrator (or start installed NVDA). Record Windows, Chrome and reader versions. Pair using the terminal code and verify the password stays masked. First try an incorrect synthetic code and verify that the error and field are associated. Record what was actually spoken. Do not record the code.
2. Use Tab and Shift+Tab through the header, sidebar and skip link. With the reader in scan/browse mode, use H for headings and D for landmarks. On the compact layout open and close the drawer. Verify a named main region, conversation selector, selected app, and the ability to return to the trigger. With the palette open, search for Files, navigate its results and return with Escape.
3. Create a chat. Index the fixture `west.md` from **Index a document**. Ask “What is the Spruce audit deadline?” Open its citation. Check the file, line and excerpt are spoken and focus returns to the citation. Open Getting started, change step, return, then open Notification Center. Record duplicate, missing or interrupted announcements and whether the result stole focus. Read the completed task in Tasks. Check that individual progress events can be inspected without a spoken announcement on every poll.
4. In Memory add “Review Friday”, correct it, then forget and explicitly confirm. Verify focus and spoken status. In Approvals open Actions and preview creation of `sample.txt`. Check the preview heading, consequence and full proposed text before the decision buttons. Press Escape, reopen the pending change and reject it. Verify rejection and absence of the file in Files. In Windows Settings > Accessibility > Contrast themes, temporarily apply a contrast theme, check focus and selected navigation, and restore the original theme.
5. On a physical touch-capable Windows device with the local project, run the same fixture. Alternatively, for a connected Android device already configured for USB debugging, use Chrome's **chrome://inspect/#devices → Port forwarding** to map the printed port on the device to the same port at `127.0.0.1` on the host. Open the printed loopback URL on that device in a private tab. Keep the server bound to loopback. Enter, dismiss and reopen the actual software keyboard in the composer. Type Hindi with its candidate picker, accept a candidate, add a second line and submit once. Rotate with a draft, open the drawer, inspect a citation, scroll a table and a long approval preview, dismiss and return to the input. Record actual device, keyboard, orientation, overlap and tap results.
6. Record examiner, date, versions, workflow, expected and observed results in the phase acceptance record. Any inaccessible action needs reproduction steps. The automated suite's forced-colors media emulation and viewport resize are independently reproducible.

## Engineering interview questions

| Question | Answer |
|---|---|
| What makes a layout responsive? | Its children can wrap, shrink or move into a separate surface. A 320px File Explorer wraps filters and scrolls vertically. |
| Why use semantic HTML? | A native button exposes its role and name and already handles keyboard activation. A clickable div needs those behaviours implemented separately. |
| Why inspect the accessibility tree? | It shows the role, name and state the browser exposes to assistive tools. A screen reader interprets that tree and also has its own navigation and speech behaviour. |
| Where should focus go after deletion? | Put it on a useful control that survives the operation. Memory Manager returns it to Add memory. |
| How does event propagation affect IME? | A composition keydown bubbles like other key events. The form checks composition before treating Enter as a submit shortcut. |
| When should a React effect move focus? | When a user action changes the interaction, such as opening a new editor. Depending on each keystroke or poll can repeatedly interrupt reading. |
| What is the difference between layout and repaint? | Layout computes positions and sizes. Paint draws pixels using those positions. A viewport resize may require both. The audit counts layouts and renderer time separately. |
| How is state preserved when a screen shrinks? | A CSS layout change leaves the current React conversation and draft mounted. Window geometry is constrained to the new work area. |
| What needs cleanup on unmount? | Release subscriptions, timers and observers and cancel pending reads. Otherwise closed windows can keep doing work. |
| How do you judge a performance change? | Compare the same fixture, browser and build mode. Record bytes and request counts alongside timing, heap and listener counts. Repeat under quiet conditions before attributing a timing change. |

## Final manual release qualification

The owner authorized the integrated Phase 7.14 run before the manual Windows and device checks. P07.13 #37 and #38 remain partially verified. Replay task progress and notification delivery with a human listening to Narrator or NVDA. Record repeated or missing speech, recovery after reconnect, device, browser and reader versions. Exercise physical touch, the native software keyboard and an actual Windows contrast theme using the manual procedure above. The integrated audit repeated the browser zoom ladder, keyboard, DOM and reflow checks. [Integrated evidence](docs/ui-audit/phase-7.14/README.md) · [Phase 10 release checklist](PROJECT_MASTER_PLAN.md)
