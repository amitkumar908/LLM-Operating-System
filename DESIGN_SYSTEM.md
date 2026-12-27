# Concept C design system

**Phase 7.02 • Windows desktop • 27 December 2026.** The owner selected Hybrid AI Operating Environment. The foundation is in the paired application and an isolated development showcase. The original P07.02 captures below show the launcher, floating windows and taskbar. P07.03 applies the foundation to the saved Assistant and persistent workspace rail. [Approved study](docs/ui-audit/concepts/c.png) · [Implemented desktop](PHASE7_DESKTOP_SHELL.md).

## Review the result

| Rendered evidence | What to inspect |
|---|---|
| [Light reference](docs/ui-audit/phase-7.02/showcase-light.png) · [Dark reference](docs/ui-audit/phase-7.02/showcase-dark.png) | Paper-like reading surface, navigation selection, typography, swatches and an actual source component in both themes. |
| [Original citation](docs/ui-audit/phase-7.02/citation-before.png) · [Current light](docs/ui-audit/phase-7.02/citation-after-light.png) · [Current dark](docs/ui-audit/phase-7.02/citation-after-dark.png) | Original stored audit frame and new paired responses from a real document-index, saved-run and citation lookup using the local fixture model. |
| [Desktop](docs/ui-audit/phase-7.02/desktop.png) · [Laptop application](docs/ui-audit/phase-7.02/application-laptop.png) | Actual application with shared styling. The relative source path and text come from the citation response. |
| [Laptop components](docs/ui-audit/phase-7.02/components-1366x768.png) · [Phone-width components](docs/ui-audit/phase-7.02/components-390x844.png) | Same reference at laptop density and in a single column. The narrow image is a full-page capture. |
| [Native dialog](docs/ui-audit/phase-7.02/dialog.png) · [Keyboard focus](docs/ui-audit/phase-7.02/keyboard-focus.png) · [Contact sheet](docs/ui-audit/phase-7.02/comparison.png) | Named dialog, labeled actions and tab focus. Synthetic showcase actions stay within the development page. |

## Tokens and themes

Use the semantic properties in [tokens.css](os_frontend/src/styles/tokens.css). Components inherit them through the root, including the native dialog top layer and the quick-chat portal. All paired values resolve through CSS light-dark() and the effective color scheme in current Chrome. The synchronous, local head script checks one allowlisted appearance preference before CSS and React render. System preference follows the browser live. Light and dark override it. Changing appearance propagates to other tabs on the same origin. If storage is unavailable, a selection still works for the open tab. Pairing and both settings profiles expose the chooser. Only the appearance value is stored under llmos.appearance.

| Role | Light | Dark |
|---|---|---|
| Canvas / primary paper / secondary surface / elevated | #E7EDF0 / #FFFFFF / #F3F6F8 / #FFFFFF | #101A23 / #172532 / #1C2D3B / #233645 |
| Navigation / navigation text / selected | #192B38 / #F0F6FA / #DAE8F2 | #12202B / #F0F6FA / #2A4459 |
| Primary / secondary / muted text | #1A2533 / #405467 / #526477 | #F0F5F8 / #C4D2DC / #AEC1CF |
| Action / on-action / hover / active | #245D86 / #FFFFFF / #194D72 / #123D5C | #A8CBED / #152633 / #C0DDF9 / #94BBDF |
| Disabled background / text | #E0E6EA / #475967 | #2B3C49 / #BDCEDA |
| Interactive border / divider / focus | #697F8E / #C7D2D9 / #155C9F | #829BAA / #405463 / #9DD4FF |
| Success / warning / error | #236345 / #805300 / #A52D39 | #91D8AE / #F1C66F / #FFADB5 |
| Information and citation / code surface / text selection | #245D86 / #EEF3F6 / #C1D9ED | #A8CBED / #11202C / #385A75 |

Opaque reading surfaces carry long text. Overlay scrims and one restrained elevation shadow are reserved for layered surfaces. A semantic badge includes a written state. A citation is underlined and has a book icon. Status never depends solely on a hue.

## Type, spacing and interaction

| Use | Specification |
|---|---|
| Application title / page heading / section | 28 / 22 / 18px at default browser settings, weight 600, line height 1.25. Title tracking −0.025em. |
| Conversation / form / navigation / metadata | 16px body and conversation, 14px controls, 13px labels, 12px captions. Body line height 1.5. Use the control scale for table labels and the body scale for readable table cells. |
| Local fonts | Segoe UI then Nirmala UI, system UI and Arial. Quotations use Georgia, with Nirmala UI and serif fallbacks. Technical paths, code and values use Consolas, Cascadia Mono and local script fallbacks. The reference includes Hindi text. |
| Geometry | Four-pixel base with steps of 4, 8, 12, 16, 24, 32 and 48px. Standard control height 36px, padding 8 × 12px, icons 18px on a 24-unit grid with 1.65-unit strokes. Control and panel radii are 6 and 12px. |
| Layout | Rail target 12rem, secondary panel target 20rem, dialog up to 30rem with viewport gutters. Fluid page margins 1–2rem. Thin scrollbars use border and secondary-surface colors. |
| Response | Immediate hover and active feedback. Menus and dialogs enter over 110ms. Focus is immediate. Only a pending operation uses a rotating loading mark. Reduced motion suppresses animations and transitions; text still identifies pending work. |

The development reference folds the rail below 1024px and stacks reading and control panels below 768px. Content can wrap long words and relative paths, and controls can shrink within the available panel. Built-in selects, text fields, textareas and checkboxes retain native keyboard and platform behavior. Theme CSS also covers future controls built from the same native elements.

## Component architecture and use

[controls.tsx](os_frontend/src/ui/controls.tsx) contains the typed components. [controls.css](os_frontend/src/styles/controls.css) provides shared presentation and states. [index.css](os_frontend/src/styles/index.css) places them within the existing shell. [Appearance.tsx](os_frontend/src/ui/Appearance.tsx) handles the local preference. The original single stylesheet included competing visual overrides. Its replacement retains window-store geometry and centralizes the rendering rules.

| Component | Contract and current use |
|---|---|
| Button / IconButton / Icon | Real buttons pass native event, disabled and form props. Button defaults to type button. Submit explicitly inside a form. IconButton requires a human-readable label. Local original line paths use currentColor and are hidden from assistive technology. Window, quick chat, launcher, Settings and Files share this family. |
| Dialog | Thin typed wrapper over native dialog with a generated heading ID. Caller owns its ref and decisions. Actions keeps showModal, Escape, focus containment, cancel and explicit approval handling. |
| SidebarItem | A labeled button with selected state exposed through aria-current. Used for Settings sections. |
| StatusBadge / LoadingIndicator / ErrorState | Badge displays the supplied semantic state. Loading includes text and a status role. Errors include text and an alert role. Used by saved answers, file preview, lazy app loading and configuration. |
| CitationLink / SourceExcerpt | An accessible button initiates the authenticated reference lookup. SourceExcerpt displays the returned relative path and verbatim excerpt as text. Switching source or scope aborts the previous lookup. |
| Appearance and native controls | Shared appearance select is available before pairing and in Settings. Native inputs, textareas, checkboxes and selects inherit the field system directly. |

~~~tsx
<Button type="submit" variant="primary" disabled={pending}>Send</Button>
<IconButton label="Close preview" icon="close" onClick={closePreview} />
<CitationLink onClick={openReturnedReference}>Open source 1</CitationLink>
{hit && <SourceExcerpt path={hit.path} excerpt={hit.excerpt} />}
~~~

Use a native select for short option lists and a native dialog for blocking decisions. Additional abstractions such as context menus, command lists and toasts should have a real workflow and independent keyboard tests when introduced.

## Verification

| Measurement | P07.01 | P07.02 | Interpretation |
|---|---:|---:|---|
| Initial JS, independently gzipped | 69,381 B | 69,423 B | +42 B, about 0.06%. |
| CSS, independently gzipped | 7,217 B | 3,914 B | −3,303 B, about 46% smaller. |
| First contentful paint | 104 ms | Median 92 ms, range 84–144 ms | The original value falls inside the new range. |
| Used JS heap at idle | 3.35 MiB | Median 3.43 MiB, range 3.42–3.45 MiB | CDP reports renderer JavaScript heap. |
| Idle main-thread work | 0.40% | Median 0.161%, range 0.158–0.167% | Five-second samples of renderer task time. |

The earlier baseline is one sample. The new capture uses five fresh Chrome contexts on the same laptop and loopback origin, with one five-second idle observation after each pairing. JavaScript and CSS sizes use the same Python gzip method as P07.01. The wallpaper now loads successfully and has a 102,371-byte local image payload. Seven recorded browser sessions covered the showcase, five production launches and the paired document workflow. They recorded zero unexpected console errors, uncaught page errors, failed HTTP responses or off-origin browser requests. These timings do not establish a sustained speedup, whole-browser memory usage or model performance. [Raw samples and computed color pairs](docs/ui-audit/phase-7.02/measurements.json).

| Actual computed contrast | Light | Dark |
|---|---:|---:|
| Production citation excerpt | **15.48:1** (#1A2533 on #FFFFFF) | **14.19:1** (#F0F5F8 on #172532) |
| Citation link / code text | 7.04 / 13.85 | 9.23 / 15.09 |
| Secondary / muted | 7.83 / 6.09 | 10.10 / 8.41 |
| Form text / disabled text | 15.48 / 5.76 | 14.19 / 7.05 |
| Primary button default / hover / pressed | 7.04 / 8.95 / 11.37 | 9.16 / 11.02 / 7.69 |
| Selected navigation item / focus ring on surrounding surface | 5.63 / 6.86 | 6.01 / 9.87 |
| Success / warning / error / information labels | 7.14 / 6.66 / 6.92 / 7.04 | 9.38 / 9.69 / 8.83 / 9.23 |

The original excerpt was #1A1A2E on #0D1117, measured at 1.11:1. These values use rendered foregrounds and opaque backgrounds from Chrome. The text threshold applied was 4.5:1, and the focus indicator threshold was 3:1. The keyboard check used Tab, Enter, native dialog Escape and focus return. The reference wrapped long filenames, titles, errors, excerpts and Hindi text without horizontal page overflow or off-viewport form controls at all seven sizes from 390×844 to 1920×1080. The verifier also checked effective 200% CSS zoom and reduced motion. These focused tests do not establish full WCAG compliance.

The TypeScript project and production Vite build passed with the installed Node 24.24.0 toolchain. The final browser and protocol regression suite passed **13/13**. The offline backend suite passed **474 tests**, with its existing optional Matrix skip. Git whitespace checks passed. Runtime dependency and lock files were unchanged.

The verifier used installed Chrome, real pairing, isolated storage and deterministic local model responses. It exercised document indexing, evidence lookup, theme persistence across reload, system preference changes and multi-tab synchronization. The real browser suite also exercised approvals, rejection, cancellation, reconnect, file preview and settings save/reload. Theme and appearance controls do not require backend settings access.

For the showcase, run the existing Vite development server from os_frontend and open /dev/showcase.html on its loopback origin. The showcase is a separate HTML entry with no link in production navigation. Its TypeScript is included in type checking. The production build contains only the app entry. To repeat the evidence run, build the frontend and run docs/ui-audit/phase-7.02/verify.py using the project Python environment with Chrome and Node on PATH. It starts its own temporary backend and development server. The generated figures contain synthetic content only.

## Change inventory

| Area | Files |
|---|---|
| New shared foundation | styles/tokens.css, styles/controls.css, ui/controls.tsx and ui/Appearance.tsx under os_frontend/src |
| Existing entry, styling and type checks | os_frontend/index.html, src/styles/index.css, tsconfig.app.json |
| Existing production consumers | Components Pairing, Actions, ChatBar, Desktop, Taskbar, Window and apps/FileViewer, SavedRuns, Settings, Terminal |
| Local image | Existing mountain-bg.jpg moved from os_frontend/public to os_frontend/src/assets. Vite emits the same bytes beneath the already-permitted /assets/ prefix. |
| Development reference | os_frontend/dev/showcase.html, showcase.tsx and showcase.css |
| Audit and roadmap | DESIGN_SYSTEM.md, PHASE7_UI_UX_MASTER_PLAN.md, PROJECT_MASTER_PLAN.md, docs/ui-audit/phase-7.02/verify.py, measurements.json and local PNGs in that directory |

## P07.03 desktop shell

The paired workspace uses the existing semantic colors, spacing scale, local stroke icons and focus ring. A 12rem navigation rail contracts to 4.25rem. The active destination uses the selected surface and action text colors and exposes its current-page state to assistive technology. The skip link takes keyboard users directly to the application. The workspace header keeps connection and model readiness legible when the name truncates.

The working surface keeps the composer separate from the scrolling transcript. A tonal CSS diagonal remains visible around the work area in both themes. At widths above 68rem a requested source docks beside the application. At narrower widths a native dialog contains the evidence, and below 48rem the application navigation also becomes a modal drawer. No space is reserved for a closed source. The measured light and dark excerpt contrasts are 15.48:1 and 14.19:1. The selected navigation text measures 5.63:1 and 6.01:1.

The foundation reference above remains the P07.02 baseline. Review the actual shell in both themes and at the laptop and phone sizes. Physical touch, screen-reader testing and advanced floating-window arrangement remain outstanding. P07.04 requires owner authorization. P04.03 remains mandatory for Phase 10 release under the original thresholds. [Shell evidence and performance comparison](PHASE7_DESKTOP_SHELL.md).

## P07.03.1 conversation workspace

The reviewed shell uses a continuous main surface, a persistent workspace rail and a single title that doubles as a conversation selector. The rail carries the product mark, primary New chat action, workspace applications, six most recently created conversations and bottom utilities. At phone widths the rail becomes a drawer. The header retains the title, navigation, new-chat control and runtime status.

The normal reading column and composer share an 832px maximum width. Wide code and simple Markdown tables can use up to 1040px and scroll inside the message. User messages use a restrained tinted bubble. Assistant paragraphs have separate spacing, a small author mark, 16px local type and a 1.65 line height. Local teal identity colors supplement the existing semantic tokens. Excerpts keep the original light and dark text/surface pair.

The multiline composer groups document mode, indexing and Send or Stop in one surface. Document mode uses a pressed button. A native popover exposes workspace indexing. The title selector, new-chat dialog, source drawer and composer have separate focus treatments. Execution details disclose the real run ID and events. The source dock gives the verified filename, line range, quotation and file actions their own hierarchy. [Rendered review and measurements](docs/ui-audit/phase-7.03.1/README.md).

## First use and notification feedback

The paired desktop presents a skippable guide invitation. Navigation and the Notification Center provide a permanent way back. The header indicator includes its unread count in its accessible name. The center uses a native modal dialog, timestamps, text categories, explicit read state and buttons for navigation and dismissal. One polite shell announcement reports incoming activity. The producer keeps inline feedback beside the original control. The task view owns execution detail and evidence quality. [Onboarding and notifications](docs/ui-audit/phase-7.12/README.md)

## Phase 7.13 interaction rules

Wrap Explorer tool groups when the viewport is narrow or short and scroll the full view vertically. Use the existing surface and focus tokens in both themes. Keep modal content fully opaque as focus enters. Pair status colors with text and selected navigation with a visible edge. Give a disappearing action an explicit return target. A pending approval starts on its heading so reviewing a keyboard preview cannot immediately activate a decision. [Desktop accessibility](ACCESSIBILITY.md) · [Measured evidence](docs/ui-audit/phase-7.13/README.md)

## Integrated readiness states

Show **Connection interrupted** when the combined readiness read fails validation. Keep the last accepted workspace snapshot available for context. The guide identifies the backend as disconnected until the next valid read. This prevents an empty successful HTTP response from displaying **Connected**. The same recovery applies to invalid notification cursors. [Regression](docs/ui-audit/phase-7.14/readiness.py)
