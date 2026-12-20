# Patient form accessibility audit

December 20, 2026 • Baseline [2429978](https://github.com/omni-wellness/patient-app-starter/tree/242997881ccedb8ddb44334bdf7815ea2420a894) • Local demonstration with fictional information

**Result.** The review found barriers in time limits, focus, form feedback, contrast and response history. The corrected starter passed the checks described below. Patients can now choose how much time they need, recover from input errors and return to each saved response using the keyboard.

We used [WCAG 2.2 Levels A and AA](https://www.w3.org/TR/WCAG22/) as the technical benchmark and reviewed [Department of Justice guidance on accessible websites and forms](https://www.ada.gov/resources/web-guidance/). The results cover this English demo and the flows below. ADA obligations depend on the organization and service. This report makes no legal determination or certification. The [Title II web rule](https://www.ada.gov/resources/2024-03-08-web-rule/) addresses state and local government services specifically.

## Findings and fixes

| Priority | What we found in the review | Change and check |
| --- | --- | --- |
| High | Five minutes could run out while entering answers. There was no time adjustment or advance warning. | Choose 5, 10, 15, 30 or 50 minutes before opening the form. A sign-out time and a one-minute warning give advance notice. The demo operator can set the invitation window before issuing the code. The tenfold range follows the [adjustment option in 2.2.1](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html). |
| High | After a rejected code, a save, a change of screen or sign-out, keyboard focus could fall back to the body. “Neither applies” led to a dead end. | Added Back and restart actions, page-specific titles and deliberate focus on the next heading, field or saved response. Verified with Tab, Shift+Tab, Enter and Space. |
| High | A code error appeared outside its field. Answer errors could vanish with the browser tooltip. Long answers could be cut off without explanation. | Added persistent, associated instructions and errors, with focus on the first invalid field. Bad codes, missing answers, out-of-range numbers, excess length, hidden characters and oversized submissions now have correction paths. |
| High | Input outlines measured 1.98 to 1 against white, below the 3 to 1 threshold. | Borders now measure 4.40 to 1 and the focus outline measures 5.10 to 1 on white. Reviewed normal, error, hover and forced-color states. |
| Medium | In Firefox, Orca spoke “invalid entry” for untouched required fields. Some browsers omitted the required state of the yes/no menu. | Exposed required fields before submission, added a description to the menu and limited invalid feedback to attempted submissions. Repeated with Orca and inspected Chrome's accessibility tree. |
| Medium | Responses saved within one minute had the same accessible name. A save followed by a failed history load could strand the user. | Numbered and focused the latest saved response. Added a reload action for history that does not resubmit the answers. A full history explains the 20-response limit. |
| Medium | A fixed root size overrode the reader's default text size. Empty live regions disappeared from the accessibility tree. | Switched to the browser’s default font size and kept status and alert regions present. Checked text enlargement, spacing, long labels and saved text, and inspected the live regions. |

## What we exercised

- **Browser scans.** The initial 72 axe-core checks found no automated violations even though the manual review found barriers. After remediation, 132 scans with axe-core 4.14.1 across Chrome 159 and WebKit 26.5 found zero automated violations. These are state and display combinations. Repeated screens count once per combination. Three forced-color results flagged the primary button for visual review. It retained visible text and a border in system colors.
- **Coverage.** Twelve states covered entry, ineligible, guardian sign-in, rejected code, return, sign-in, questions, validation, first save, repeat save, expanded history and sign-out. The supplied two-question form ran at 1280 and 320 CSS pixels and at 390 pixels with enlarged, spaced text in both engines. Chrome also ran at 768 pixels with forced colors. A 12-question form with long labels, numbers, text and yes/no controls ran at 320 and 375 pixels in both engines. The narrowest viewport was 320 by 256, equivalent in CSS dimensions to a 1280 by 1024 display at 400% zoom.
- **Additional checks.** Seven Chrome scans covered a short code, multiple invalid fields, a combined response over the request limit, an offline save, a successful retry, landscape layout and sign-out. All retained the page width and produced zero automated violations. The first five checks used double-size text, line height 1.5, paragraph spacing 2 em, letter spacing 0.12 em and word spacing 0.16 em.
- **Interrupted reads.** Interrupted the data request after sign-in and again after a successful save. Each retry restored the page. Twenty saves generated 20 submissions and 20 separate history entries. The most recent entry received focus each time.
- **Screen reader.** With Firefox ESR 153.9 and Orca 48.1 on Debian, keyboard input drove adult sign-in, a short code, paste, the time selector, required-field correction, save, expansion and sign-out. Reviewed Orca's generated speech using a silent audio output. It announced the invitation instructions, correction, saved response number, expanded state and signed-out heading. This measures speech generated by the reader. It does not measure listening comprehension.
- **Time and access.** Tested the default and maximum choices, invalid durations, a shorter grant, expired and reused codes and revocation during a 50-minute session. The server still checks authorization at every protected request. Time choices cannot renew a withdrawn grant. A wall-clock run showed the warning at 240 seconds and cleared the form at 300 seconds. A new guardian session opened empty.

## Criteria reviewed

Each row groups WCAG 2.2 Level A and AA criteria by the part of the interface reviewed. “Outside this flow” means the relevant functionality is absent from the local starter.

| Criteria | Evidence or scope |
| --- | --- |
| 1.1.1 | Clinic name in text. Decorative cross hidden from assistive technology. |
| 1.2.1–1.2.5, 1.4.2 | Outside this flow. No audio or video content. |
| 1.3.1–1.3.3 | Checked heading structure, regions, grouped controls, labels, reading order and instructions independent of color or position. |
| 1.3.4, 1.3.5 | Portrait and landscape work. The invitation field supports one-time-code autofill and paste. The example asks no personal contact or address fields. Supply appropriate autocomplete metadata if adding such fields. |
| 1.4.1, 1.4.3–1.4.5 | Text errors supplement color. Checked contrast, enlarged text and use of actual text for information. |
| 1.4.10–1.4.13 | Checked narrow reflow, component boundaries and text spacing. No custom hover or focus popups. |
| 2.1.1, 2.1.2, 2.1.4 | Keyboard path through the form, history and exit. No keyboard traps or application character shortcuts. |
| 2.2.1, 2.2.2, 2.3.1 | Adjustable time before starting. No flashing, moving content or continuously updating countdown. |
| 2.4.1–2.4.7, 2.4.11 | Main and banner landmarks, meaningful titles, visible focus, logical navigation, clear controls and unique summaries. No repeated navigation menu, content links or separate page collection. |
| 2.5.1–2.5.4, 2.5.7, 2.5.8 | Native controls activate on click, accessible names include visible labels and interactive targets measured at least 24 by 24 CSS pixels. No drag, motion or multipoint gesture required. |
| 3.1.1, 3.1.2 | English document language. The supplied text has no passages in a second language. |
| 3.2.1–3.2.4, 3.2.6 | Focus and selection preserve context. Buttons initiate transitions. No recurring help menu. |
| 3.3.1–3.3.4 | Labels and correction guidance checked. Valid answers survive errors. The demo adds fictional responses in memory. No binding transaction, persistent record edit or graded test. Review a real submission or payment separately. |
| 3.3.7, 3.3.8 | No duplicate entry required for valid answers. Invitation paste works without a memory challenge. |
| 4.1.2, 4.1.3 | Reviewed names, roles, required and invalid states, focus, expanded state, alerts and status messages in browser trees and screen-reader output. |

## Repeating the review

Run the [repository checks](README.md#run-the-checks). The [accessibility scenario](verify_accessibility.py) uses a real local server, a fictional three-question form and keyboard events in Chrome. It covers the return path, a rejected invitation, the longest session option, corrections, repeat saves, expanded history, reflow and withdrawal of access. The [guardian scenario](verify_browser.py) exercises the configured form. Automated checks are only part of the review.

1. Open a new fictional demo and try each role. Use the keyboard from the first control, including the Back action after “Neither applies”. Check the title, current focus and reading order.
2. Try an incomplete invitation and then paste the matching code. Choose the longest session. Submit empty fields, correct them and check the spoken errors. Save twice in one minute, expand both responses and sign out.
3. Repeat at 200% text size, 400% browser zoom, high contrast and landscape orientation. Make sure controls and focused content stay visible. In a separate default session, wait through the warning and timeout. A fresh invitation must open an empty session.
4. Before rollout, test the actual invitation delivery, authentication, customized questions, translations, error recovery and support process. Include disabled participants and the intended devices. Windows with NVDA or JAWS, Apple VoiceOver and Android TalkBack remain untested. WebKit automation alone does not exercise VoiceOver.

The audit excludes the private gateway, production identity checks, external EHRs, offline checkout examples and third-party integrations. Recheck any change to the form or its surrounding service.
