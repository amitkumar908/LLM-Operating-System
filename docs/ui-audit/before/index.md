# Current application screenshot index

27 December 2026 · Chrome on Windows · Phase 6 checkpoint 544295d75f39. Every numbered frame comes from the running application. The seven viewport captures show the same restored saved session. [Visual contact sheet](contact-sheet.png) · [Measured geometry and timings](observations.json) · [Additional interaction results](interactions.json).

| Frame | Screen or state | What to look for |
|---|---|---|
| [01 · Initial startup and pairing](01-startup-pairing.png) | Initial startup and pairing | Empty password field is obscured. Obtain the code from the local server terminal. |
| [02 · Desktop, taskbar and empty quick assistant](02-desktop.png) | Desktop, taskbar and empty quick assistant | The composer accepts a first prompt. The reply panel opens after sending. |
| [03 · Apps & Files](03-launcher.png) | Apps & Files | Terminal, Settings and entries from the synthetic workspace share a launcher. |
| [04 · Folder view](04-file-explorer.png) | Folder view | Field notes contains Meeting.txt. |
| [05 · Text preview](05-file-preview.png) | Text preview | Opening a text file creates a separate window. |
| [06 · Empty directory](06-empty-folder.png) | Empty directory | Actual empty-state message. |
| [07 · Temporary assistant waiting](07-quick-chat-loading.png) | Temporary assistant waiting | Fixture response deliberately delayed. |
| [08 · Temporary conversation](08-quick-chat.png) | Temporary conversation | Same request with its completed answer. |
| [09 · Terminal in temporary mode](09-terminal-temporary.png) | Terminal in temporary mode | The terminal is a prompt interface. |
| [10 · New saved conversation](10-saved-empty.png) | New saved conversation | Harbor survey before its first durable request. |
| [11 · Running task](11-run-progress.png) | Running task | Progress events and cancel action available. |
| [12 · Cancelled task](12-cancelled.png) | Cancelled task | Terminal state after a real cancellation. |
| [13 · Document Q&A](13-grounded-answer.png) | Document Q&A | Index and query executed through the saved conversation. |
| [14 · Verified source excerpt](14-source.png) | Verified source excerpt | Open source returns the synthetic Schedule.txt passage. |
| [15 · Saved history and recent run](15-restored-history.png) | Saved history and recent run | After reload, re-pairing and reopening Terminal. |
| [16 · Unavailable settings](16-read-only-settings-error.png) | Unavailable settings | Runtime profile with no config administration. |
| [17 · Window stacking](17-multiple-windows.png) | Window stacking | Settings and Terminal open together. |
| [18 · Rehearsal operations](18-actions.png) | Rehearsal operations | Separate disposable rehearsal profile. |
| [19 · Pending creation](19-approval-preview.png) | Pending creation | Bounded preview and expiry before deciding. |
| [20 · Creation approved](20-approved.png) | Creation approved | Backend returned the applied result. |
| [21 · Proposed edit](21-edit-before-after.png) | Proposed edit | Inspect both versions of the synthetic checklist. |
| [22 · Edit rejected](22-rejected.png) | Edit rejected | The harness checked that the original text survived. |
| [23 · Model and limits](23-model-settings.png) | Model and limits | Configured disposable profile with an offline fixture model string. |
| [24 · Save and reload](24-saved-settings.png) | Save and reload | Changed the temporary token limit. |
| [25 · Provider settings](25-provider.png) | Provider settings | Empty credential field obscured. |
| [26 · Tool permissions](26-tools.png) | Tool permissions | Read-only workspace and shell restrictions explained. |
| [27 · Connector guidance](27-connectors.png) | Connector guidance | Points to authenticated preview. |
| [28 · Fresh phone-sized session](28-cold-mobile-terminal.png) | Fresh phone-sized session | 720px Terminal opens in a 390px viewport. |

| Paired viewport | Controls extending outside the viewport |
|---|---:|
| [1920x1080](layout-1920x1080.png) | 0 |
| [1536x864](layout-1536x864.png) | 0 |
| [1366x768](layout-1366x768.png) | 0 |
| [1280x720](layout-1280x720.png) | 0 |
| [1024x768](layout-1024x768.png) | 2 |
| [768x1024](layout-768x1024.png) | 5 |
| [390x844](layout-390x844.png) | 13 |

**Missing surfaces.** No standalone document-search screen, memory editor, cross-run task history, approval inbox or notification center. Frame 15 shows persisted conversation history and the latest associated run. Frame 14 shows a citation lookup. Neither provides a library-wide search. Frame 02 is the existing empty assistant entry. The native new-conversation title prompt and the populated pairing field were omitted from capture.

**Capture conditions.** Frames 01–17 and the seven restored sizes use the documented Vite development origin. Frames 18–28 use the built frontend served with the API. Distinct profiles exercise read-only, disposable rehearsal and configured capabilities. A denied wallpaper request in the built configuration accounts for its different appearance. Password boxes are covered for these captures. Browser automation used the real pairing endpoint, fixture model answers and temporary local storage.

**Reproduction on Windows.** From the repository root, use the installed frontend dependencies to build with npm run build in os_frontend. With the project Python environment and installed Chrome, run docs/ui-audit/capture.py, docs/ui-audit/inspect_layout.py and docs/ui-audit/render.py in that order. Ports 5173 and 8000 must be free for the development pair. These scripts generate local artifacts in this directory and the sibling concepts directory. Keep screenshot evidence uncommitted.
