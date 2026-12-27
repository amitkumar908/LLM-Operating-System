# Phase 7.13 accessibility and responsive acceptance

RESPONSIVE BEHAVIOR

01. Desktop shell works at 320px width.
02. Mobile navigation opens and closes correctly.
03. Tablet navigation remains usable.
04. Laptop layout remains usable at 1366 × 768.
05. Large desktop layouts remain readable.
06. Orientation and viewport changes preserve accessibility.
07. No unintended horizontal page overflow.
08. Window positions recover after resizing.
09. Maximized windows preserve access to their controls.
10. Dialogs remain usable on narrow screens.
11. Long filenames do not break layout.
12. Long AI responses remain readable.
13. Assistant composer remains reachable.
14. Evidence inspector works on narrow screens.
15. Tables and lists remain usable on mobile.

KEYBOARD ACCESSIBILITY

16. All primary navigation works with keyboard.
17. Tab order follows a logical sequence.
18. Shift+Tab navigation works correctly.
19. Focus indicators are visible.
20. Dialog focus is contained appropriately.
21. Escape closes the correct active surface.
22. Focus returns after closing dialogs.
23. Focus returns after minimizing windows.
24. Keyboard window arrangement remains functional.
25. Command palette remains keyboard-accessible.
26. File Explorer supports keyboard navigation.
27. Memory management supports keyboard interaction.
28. Approval decisions remain explicitly controlled.
29. Keyboard shortcuts do not interfere with editing.
30. IME composition does not trigger accidental submission.

SEMANTICS AND SCREEN-READER SUPPORT

31. Application landmarks are meaningful.
32. Heading hierarchy is logical.
33. Interactive controls have accessible names.
34. Icon-only buttons have accessible labels.
35. Forms expose appropriate labels and errors.
36. Dialogs expose accessible names and descriptions.
37. Task updates have appropriate announcements.
38. Notifications avoid repetitive announcements.
39. Source citations are identifiable and actionable.
40. Loading and error states are understandable.

VISUAL ACCESSIBILITY

41. Light-mode contrast meets applicable targets.
42. Dark-mode contrast meets applicable targets.
43. Keyboard focus meets applicable contrast targets.
44. Status information is understandable without color.
45. Application remains usable at 200% zoom.
46. Application supports appropriate 400% reflow.
47. Reduced-motion preferences are respected.
48. Forced-colors behavior is checked where supported.
49. Touch targets meet applicable accessibility requirements.
50. Text scaling preserves essential functionality.

APPLICATION WORKFLOWS

51. Pairing remains accessible.
52. Assistant conversation workflow remains accessible.
53. File browsing and document preview remain accessible.
54. Memory creation and correction remain accessible.
55. Task monitoring and cancellation remain accessible.
56. Approval review and rejection remain accessible.
57. Settings configuration remains accessible.
58. Getting Started remains accessible.
59. Notification Center remains accessible.
60. Session expiry and error recovery remain accessible.

## Additional master-plan requirements

Windows screen reader and physical touch checks, 200% text expansion, 320 CSS-pixel reflow at 400%, forced colors, compact secondary panes, keyboard window arrangement, visible unobscured focus and bounded resize work. The current Approval Center retains a pending request when its preview closes. Only an explicit decision consumes authority.

## Verification crosswalk

Evidence keys identify independent commands and named tests in the [phase report](README.md). A pass refers to the stated browser workflow. Physical touch, Windows contrast-theme appearance and spoken output have separate manual records.

| ID | Requirement | Verification / implementation | Observed result and limitations | Status |
|---|---|---|---|---|
| 01 | Desktop shell works at 320px width. | Grid; workbench / compact header | Seven named destinations rendered in 320 × 568; active controls could be scrolled into view and hit. | Passed |
| 02 | Mobile navigation opens and closes correctly. | Shell / Keyboard; AppShell drawer | Opened with Space, traversed forward/backward, closed with Escape and returned to Open navigation. | Passed |
| 03 | Tablet navigation remains usable. | Grid / Shell; AppShell rail and drawer | 768 × 1024 exposed navigation; selected destination and visible main region agreed. | Passed |
| 04 | Laptop layout remains usable at 1366 × 768. | Grid / Windows; workbench and window bounds | At 1366 × 768 every destination fitted and floating-window controls remained reachable. | Passed |
| 05 | Large desktop layouts remain readable. | Grid / Assistant; reading column | 1920 × 1080 and 2560 × 1440 retained the bounded reading column and all seven named main regions. | Passed |
| 06 | Orientation and viewport changes preserve accessibility. | Grid / Input; workbench and composer | Draft stayed focused in portrait, shortened height and landscape; actual software keyboard is a separate device gate. | Passed |
| 07 | No unintended horizontal page overflow. | Grid; shell and application surfaces | Zero horizontal document overflow in all 98 app/size combinations. | Passed |
| 08 | Window positions recover after resizing. | Windows / Input; window store and ChatBar | Window host recalculated bounds; a placed Quick Chat panel remained onscreen after shrinking to 320 × 235. | Passed |
| 09 | Maximized windows preserve access to their controls. | Windows; Window and taskbar | Maximize, restore and snap retained reachable controls and restored floating geometry. | Passed |
| 10 | Dialogs remain usable on narrow screens. | Zoom / Approve; native dialog and source-sheet | Notification dialog fitted at 315 CSS pixels; pending preview and source evidence opened at 320px. | Passed |
| 11 | Long filenames do not break layout. | Grid / Files; FileViewer tool groups and file rows | Long unbroken Unicode filename wrapped; filter and sort controls fitted at the seven formerly clipped sizes. | Passed |
| 12 | Long AI responses remain readable. | Assistant / Shell; SavedRuns and MessageContent | A long restored response and a wide code sample rendered in the transcript; the composer and page stayed reachable. | Passed |
| 13 | Assistant composer remains reachable. | Input / Zoom; saved-composer | Focused input remained inside the viewport across simulated keyboard-height changes. A bounded paste remained editable. | Passed |
| 14 | Evidence inspector works on narrow screens. | Source; EvidencePanel and Citations | Activated a named citation at 320px, inspected the excerpt and returned to the trigger or opened the actual document. | Passed |
| 15 | Tables and lists remain usable on mobile. | Assistant; Markdown rendering | A 40-column fixture table scrolled locally at 390px. Ordered and unordered lists and native table headers were present. | Passed |
| 16 | All primary navigation works with keyboard. | Grid / Keyboard; navigation buttons | Each of the seven destinations opened by Enter and exposed a main region with the selected name. | Passed |
| 17 | Tab order follows a logical sequence. | Shell / Keyboard; native tab order | Tab from the drawer close button reached New chat. Shell focus moved from Assistant to Files. | Passed |
| 18 | Shift+Tab navigation works correctly. | Keyboard / Shell; native dialog controls | Shift+Tab reversed drawer navigation and kept the open modal active. | Passed |
| 19 | Focus indicators are visible. | Zoom / Shell; focus-visible tokens | Keyboard focus drew a visible outline in each theme. A focused control remained visible in forced-colors emulation. | Passed |
| 20 | Dialog focus is contained appropriately. | Approve / Windows; native dialog | Tab and Shift+Tab remained in the approval preview. A background window did not take focus. | Passed |
| 21 | Escape closes the correct active surface. | Source / Keyboard / Palette; active surface | Escape dismissed the active source, navigation or palette surface and left its parent open. | Passed |
| 22 | Focus returns after closing dialogs. | Source / Zoom / Onboarding; invokers | Closing the source, Notification Center or drawer restored focus to the visible trigger. | Passed |
| 23 | Focus returns after minimizing windows. | Keyboard / Windows; WindowManager | Minimizing the final window focused Open launcher; restoring it returned focus to the previously focused control. | Passed |
| 24 | Keyboard window arrangement remains functional. | Windows / Input; Window title bar and Quick Chat | Arrow moved a window by 16px, Shift+arrow resized it. Snap controls and the Quick Chat placement select provided pointer alternatives. | Passed |
| 25 | Command palette remains keyboard-accessible. | Palette; ApplicationLauncher | Keyboard filtering, arrows, activation, Escape and invoker restoration passed the palette regression. | Passed |
| 26 | File Explorer supports keyboard navigation. | Files; FileViewer | Keyboard-selected directory entries opened the file view. Back, parent, focus and file actions passed. | Passed |
| 27 | Memory management supports keyboard interaction. | Input / Memory; MemoryManager | Entered Add, saved, edited and forgot a fixture with the keyboard. Focus reached the editor and returned after removal. | Passed |
| 28 | Approval decisions remain explicitly controlled. | Approve / Approvals; Actions | The preview heading received focus. Enter there made no file. Escape preserved the pending request. Explicit rejection preserved disk contents. | Passed |
| 29 | Keyboard shortcuts do not interfere with editing. | Input / Palette; composer and shortcut handlers | Ctrl+Enter did not submit the pasted draft. Scoped launcher shortcuts preserved editing and normal browser modifiers. | Passed |
| 30 | IME composition does not trigger accidental submission. | Input / Assistant; ChatBar, SavedRuns and Terminal | Browser-dispatched composition Enter and legacy key code 229 preserved the draft. Normal Enter submitted once. Physical IME candidate interaction remains a manual check. | Passed |
| 31 | Application landmarks are meaningful. | Tree; AppShell and named regions | Chrome exposed main, navigation, dialog and status roles with their state-specific names. Background shell content disappeared from the modal reading surface. | Passed |
| 32 | Heading hierarchy is logical. | Tree / Axe; AppShell, documents and dialog headings | Inspected workspace, content and modal heading structure. Automated heading-order and nested-banner checks returned no violation. | Passed |
| 33 | Interactive controls have accessible names. | Tree / Axe; native and shared controls | Button, select and editable-field naming rules passed on paired and unpaired surfaces. | Passed |
| 34 | Icon-only buttons have accessible labels. | Tree / Axe; IconButton and ChatBar | Chrome exposed control names including Open navigation, Close source and Send. The Quick Chat disclosure exposes its expanded state. | Passed |
| 35 | Forms expose appropriate labels and errors. | Input / Source / Settings; Pairing and numeric settings | Invalid pairing code was linked to its alert. Invalid temperature exposed its range and blocked Save. Correct input cleared the invalid state. | Passed |
| 36 | Dialogs expose accessible names and descriptions. | Approve / Source / Onboarding; native dialogs | Chrome exposed a named approval with the pending consequence and a named source with its file and line. The guide describes its current step. | Passed |
| 37 | Task updates have appropriate announcements. | Tasks / Onboarding; TaskManager run-state | Browser exposed the coarse run state as a status and ordered events as ordinary list items. Actual spoken delivery and cadence await Narrator or NVDA. | Partial — human speech pending |
| 38 | Notifications avoid repetitive announcements. | Onboarding; notice store and announcement region | Duplicate refreshes did not add notices during the 1,024-transition workload. Actual speech repetition or interruption awaits a listening session. | Partial — human speech pending |
| 39 | Source citations are identifiable and actionable. | Source / Assistant; citations and source-sheet | A named west.md line reference opened current evidence; Open document navigated to verified content. | Passed |
| 40 | Loading and error states are understandable. | Tree / Files / Onboarding; loading, alert and recovery surfaces | Loading status, missing resource, rejected code, disconnect and expiry exposed recovery text. Retry and re-pair returned to the workspace. | Passed |
| 41 | Light-mode contrast meets applicable targets. | Axe / Contrast; light tokens and dialogs | Light-theme normal text and status token pairs reached 4.5:1; tested essential control boundaries reached 3:1. See manual-review notes for native widgets. | Passed |
| 42 | Dark-mode contrast meets applicable targets. | Axe / Contrast; dark tokens and dialogs | Dark-theme normal text and status token pairs reached 4.5:1; tested essential control boundaries reached 3:1. See manual-review notes for native widgets. | Passed |
| 43 | Keyboard focus meets applicable contrast targets. | Zoom / Contrast; shared focus outline | Measured actual focused indicator at 6.86:1 light and 9.87:1 dark against its header surface. | Passed |
| 44 | Status information is understandable without color. | Tree / Tasks / Approvals; navigation and status badges | Status and decision text remained visible; selected navigation also used weight and a leading edge. Added/removed lines had explicit signs. | Passed |
| 45 | Application remains usable at 200% zoom. | Zoom; workbench and dialogs | Native Chrome 200% produced 631 × 362 CSS pixels. Reached all seven destinations and opened and closed notifications. | Passed |
| 46 | Application supports appropriate 400% reflow. | Zoom / Grid; compact layout | Native Chrome 400% produced 315 × 181 CSS pixels. All seven destinations remained navigable with no page overflow. Separately checked 320px reflow. | Passed |
| 47 | Reduced-motion preferences are respected. | Zoom; reduced-motion media query | Chrome matched reduced motion. The open dialog had no animation, and the shared rule suppresses transitions, animations and smooth scrolling. | Passed |
| 48 | Forced-colors behavior is checked where supported. | Zoom; forced-colors media query | Chrome forced-colors emulation retained an outlined keyboard target and working modal. Windows contrast-theme appearance is a human check. | Passed |
| 49 | Touch targets meet applicable accessibility requirements. | Axe / Grid; shared control dimensions and spacing | WCAG 2.2 AA target-size checks returned no detected violation on sampled screens. Browser hit testing found no covered control centers. Physical taps remain a separate gate. | Passed |
| 50 | Text scaling preserves essential functionality. | Zoom; rem typography and wrapping | Set Chrome default font size to 32px. Composer accepted text at 1366, 768, 390 and 320px and notifications remained accessible. | Passed |
| 51 | Pairing remains accessible. | Input / Onboarding; Pairing | Rejected code exposed a linked error; editing and submitting the current code opened the synthetic workspace. | Passed |
| 52 | Assistant conversation workflow remains accessible. | Assistant / Input; SavedRuns | Multilingual text, paste limits, history, code, table and explicit submit worked. Background completion preserved the focused editor. | Passed |
| 53 | File browsing and document preview remain accessible. | Files / Source; FileViewer and FilePreview | Browsed, searched and opened a cited document. Keyboard preview and file actions remained available on a narrow screen. | Passed |
| 54 | Memory creation and correction remain accessible. | Memory / Input; MemoryManager | Created, corrected, cancelled and removed synthetic records; focus, revision and conversation scoping were verified. | Passed |
| 55 | Task monitoring and cancellation remain accessible. | Tasks / task-checklist; TaskManager | Selected real fixture receipts, observed progress and cancelled in the paired app. Reconnect retained the original run. | Passed |
| 56 | Approval review and rejection remain accessible. | Approvals / Approve; Actions | Read consequence, inspected the change, dismissed and explicitly rejected pending work. File contents and policy remained intact. | Passed |
| 57 | Settings configuration remains accessible. | Settings / Source; Settings | Configured fields, validation, diagnostics and conflict recovery passed. Out-of-range input kept Save disabled. | Passed |
| 58 | Getting Started remains accessible. | Onboarding / Zoom; WorkspaceGuide | Opened guide, navigated steps, preserved editable draft and returned to the invoker. Its heading exposes the current step. | Passed |
| 59 | Notification Center remains accessible. | Onboarding / Zoom; NotificationCenter | Read, marked, dismissed and followed notifications. Keyboard checks included the native zoom ladder and return focus. | Passed |
| 60 | Session expiry and error recovery remain accessible. | Onboarding / Browser; session boundary | Expired or replaced session unmounted protected views, prompted re-pairing and did not redispatch earlier work. | Passed |

## Outstanding human observations

Windows Narrator or NVDA speech, actual Windows contrast-theme appearance, and physical touch / software-keyboard behaviour are unverified. Record the examiner, device, browser, reader or keyboard, workflow and observed result here during independent verification. [Manual steps and isolated fixture](../../../ACCESSIBILITY.md#manual-windows-and-touch-qualification)
