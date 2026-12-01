---
id: pat-interaction-continuity
kind: pattern
status: active
owner: engineering
version: "0.22"
applies_to:
  - user-facing-web-surfaces
  - interactive-web-controls
sources:
  - src-w3c-uievents-focusin-delivery
  - src-whatwg-dom-text-normalize-live-range
  - src-whatwg-html-text-range-replacement-selection
  - src-whatwg-html-history-state-methods
  - src-whatwg-html-hashchange-event
  - src-w3c-selection-api-native-input-change
  - src-whatwg-html-empty-navigation-response
  - src-rfc-9110
  - src-ecma402-list-format-parts
  - src-ecma402-intl-segmenter-preview
  - src-ecma402-intl-segmenter-source-index
  - src-w3c-wcag-22
  - src-w3c-aria-apg
  - src-w3c-css-view-transitions-1
  - src-w3c-css-animations-event-boundaries
  - src-w3c-css-transitions-event-boundaries
  - src-w3c-web-animations-finished-promise
  - src-whatwg-html-broadcastchannel-destinations
  - src-w3c-cssom-view
  - src-w3c-css-ui-pointer-events
  - src-whatwg-dom-event-dispatch
  - src-whatwg-dom-node-move
  - src-whatwg-html-text-control-selection
  - src-whatwg-html-shadow-active-element
  - src-csswg-overflow-clip
  - src-whatwg-html-focus-prevent-scroll
  - src-whatwg-dom-retargeting
  - src-whatwg-html-web-storage
last_verified: 2026-11-22
review_due: 2027-05-13
---

# Interaction Continuity

Apply when motion, a transient layer or multiple input sources can change what the user sees or controls. The [UI baseline](../standards/ui-ux-quality-baseline.md) defines the quality floor. The product owns the visual direction, input priorities and timing.

## Commit the interaction independently of the effect

When a component tracks descendant focus changes at a shared parent, verify
which listener actually receives keyboard focus. Exercise a capturing focus
listener, an ordinary bubbling focus listener and focusin. Record the active
control and complete its next keyboard action.
See `src-w3c-uievents-focusin-delivery`.

When a text interaction normalizes adjacent DOM text nodes while keeping a live Range, verify both the selected text and the endpoint containers and offsets after normalization. Include an empty text node and another element that should keep neighboring text separate. See `src-whatwg-dom-text-normalize-live-range`.

When a text-editing action uses `setRangeText()`, verify the next keystroke as
well as the replacement text. The `select` and `end` modes can produce
identical text with different selection ranges. Read `selectionStart` and
`selectionEnd`, then type into the focused control to check whether the next
character replaces the new text or follows it.
See `src-whatwg-html-text-range-replacement-selection`.

When an interaction updates its state from `hashchange`, exercise a normal
fragment link and any `history.pushState()` path that changes the fragment.
Read the URL and the events received by the consumer after each action.
`pushState()` can change the fragment without firing `hashchange`. Verify a
subsequent ordinary navigation reaches the expected state.
See `src-whatwg-html-history-state-methods` and `src-whatwg-html-hashchange-event`.

Define the trigger, visible and accessible state, input owner, focus destination, and completion or interruption behavior. Apply semantic state and available content when the action takes effect. Let animation explain the result while focus, hit targets, layout and reading remain usable. Limit transitions to the properties with a specific job. Prefer shared, product-owned tokens by purpose such as press, opening and progress.

| Effect or state | Fit | Implementation and interruption check |
|---|---|---|
| Fade or slide on opening and closing | Relate a transient layer to its trigger or indicate dismissal. | Keep the active focus target readable from entry. On dismissal, remove hidden controls from input and restore focus promptly. Cancel the old exit on reopen. Keep essential headings, tables and actions available on initial render. |
| Elevation, scale or press | Clarify hover or activation on an appropriate pointer. | Keep the hit area stable through pointer-down/up. Supply equivalent focus and touch feedback. Test crossing the boundary during press and remove spatial motion under reduced motion where it adds no information. |
| Border, color or opacity | Distinguish selection, emphasis or input feedback. | Preserve contrast at intermediate frames, apply the focus indicator immediately, and keep the boundary from moving surrounding content. Use a semantic state or visible non-color cue where needed. |
| Progress and orientation indicators | Reflect a real task update, selection or reading position. | Update accessible values with the underlying change. A transform can reduce layout work if geometry stays fixed. Confirm what was measured and how much work remains using [Performance Budgeting](performance-budgeting.md). |
| Scroll or route entry | Orient after a meaningful navigation or deliberate scroll action. | Preserve destination, Back/Forward restoration and focus. Skip interpolation when it hides a deep link or competes with native navigation. Keep available content visible during entry. |
| Loading and confirmation | Explain real pending work and the confirmed outcome. | Tie the visible and announced state to the operation. Reserve useful space, avoid artificial waiting, and keep recovery available. See [Frontend Quality Review §6](../playbooks/frontend-quality-review.md#6-define-states-and-content-stress). |

Repeated input should reach the intended final state even if a previous animation is pending, completing or cancelling. Use the transition API's cancellation mechanism where available. Prevent old callbacks from overwriting newer intent or removing the current transition's state. Test both reduced motion at startup and a preference change during motion when that path can be active. Where a control depends on scripts for persistence or meaningful feedback, preserve the readable content and expose the control only when it can work.

When an existing interaction links state or cleanup to a CSS animation
or transition event, observe the event and the usable control state
separately. Compare ordinary completion, a reduced-motion start that
omits motion, and an interruption where supported. An animation can stop
without firing `animationend`. Removing an active transition property can emit
`transitioncancel`. `transitionend` belongs to completion. When the
transition duration and delay are both zero, verify the final state
directly. Verify that the next intended keyboard or pointer action
reaches its target after each relevant path. See
`src-w3c-css-animations-event-boundaries` and
`src-w3c-css-transitions-event-boundaries`.

When an existing interaction replays a finished Web Animations `Animation`,
capture its `finished` promise before the first playback finishes and again
after the replay starts. The earlier promise stays fulfilled while the new
one is pending. In separate trials, finish the replay or cancel it before
it finishes. Check the current promise’s fulfillment or `AbortError`
rejection, the effect on the target, and the next intended keyboard or
pointer action. See `src-w3c-web-animations-finished-promise` §§4.4.11–14.

When an existing interface uses `BroadcastChannel` for notifications
and also promises an update at the initiating surface, exercise both
paths with distinct markers. The sending channel instance is excluded
from its own destination list. Another eligible instance in the same
context can receive its message. Verify the initiating state and the
actual receiver states separately. See
`src-whatwg-html-broadcastchannel-destinations`.

When an existing interaction targets a wrapped inline element, verify
the native hit at representative fragment points and at a gap inside
its bounding rectangle. `getBoundingClientRect()` can enclose space
between fragments. Compare the geometry from `getClientRects()` with
the actual pointer target and resulting action. Include an ordinary
single-fragment control. See `src-w3c-cssom-view`.

When a dismissed non-modal region stays in the DOM during its exit and its
controls should be unavailable, click at the former control’s position and
record which element receives the click. Tab forward and backward from the
neighboring controls and check where focus lands. A focusable control with
`pointer-events: none` can still receive keyboard focus and respond to Enter.
Reopen the region and verify that the intended control works again by both
pointer and keyboard. See `src-w3c-css-ui-pointer-events` §6.2.

When an existing interaction uses `dispatchEvent()` for a cancelable DOM
signal, observe cancellation and the intended effect separately. A listener
exception can be reported even when the dispatch returns `true`. Exercise a
successful handler, a cancellation and a handler failure on the supported
browser. Check the effect the user needs and any failure feedback. See
`src-whatwg-dom-event-dispatch`.

When a layout update should preserve editing as it moves a text field,
select part of the text and exercise the update in a supported browser.
Check focus, selection range and direction before and after. Type one
character without refocusing and verify which field receives the input
and which text it replaces. Reinserting the same node can leave its value
and selection intact even when it loses keyboard focus. Compare each move
path the application uses (such as `moveBefore()` and `insertBefore()`)
with the field left in place. See `src-whatwg-dom-node-move` and
`src-whatwg-html-text-control-selection`.

When an existing component offers editing inside a shadow tree, follow the
keyboard path into and out of it. `document.activeElement` and the target
seen by a document-level event listener can identify a shadow host. Where
a shadow root is accessible, check its `activeElement` and repeat for any
nested accessible roots. Verify the control that receives the next key,
its selection when relevant, and the resulting edit. See
`src-whatwg-html-shadow-active-element` and `src-whatwg-dom-retargeting`.

When an existing interaction waits for `scrollend` after a programmatic
scroll, start from a settled position and request both a new position and
the current position. Include a
target clamped to the current boundary when that path can occur. A request
that applies no scrolling has no scroll completion event of its own.
Verify the effective destination and the usable state of the control in
both cases. See `src-w3c-cssom-view`
[§3.1](https://www.w3.org/TR/cssom-view/#scrolling).

When an interaction moves focus with `focus({preventScroll: true})`, check
which control received focus and what remains visible in the viewport and
any scrolling panel. A focused control can still be offscreen. Compare
ordinary `focus()` from the same starting position. If the handoff promises
a visible control, exercise the reveal step, confirm the control is visible
and use the next intended key to verify its action. See
`src-whatwg-html-focus-prevent-scroll`.

When an interaction must reveal an existing control through a clipped
box, check the computed `overflow` on the intended axis. With `hidden`,
programmatic scrolling can reveal the target. An axis computed as `clip`
keeps its offset fixed. Try the actual scroll and read the container offset,
control geometry and the next intended user action. Include mixed axis
values when the layout uses them. See `src-csswg-overflow-clip` §3.1.

When an existing link can receive HTTP `204`, check the response status
and the active document separately. The navigation keeps the original
document in place. Observe its address and retained state, then exercise
the next intended action. Compare an ordinary HTML navigation that creates
a new document. Check a Fetch response separately when the workflow also
uses Fetch. See `src-whatwg-html-empty-navigation-response` and §15.3.5
of `src-rfc-9110`.

When an existing text input needs to preserve an editing selection, exercise
real keyboard selection and read the input's selection range. If a
selectionchange handler drives the feature, observe the event target and
delivered range. Include the separate document selection so a document-wide
read cannot stand in for the input. See
`src-w3c-selection-api-native-input-change`.

## Disclosures and search

- Use a named trigger and ordinary links for a group of navigation destinations. Expose expanded state and the associated panel. If fine-pointer hover previews the panel, keep preview separate from explicit activation. A click arriving just after hover should do what the user intended. Scope delay/grace to pointer preview and clear pending timers when ownership changes. Keep an open panel operable while focus is inside and reconcile focus before hiding its links.
- Check the sequence hover → click → leave, focus into or out of the group, optional arrow shortcuts, Escape, outside dismissal, repeated activation and touch. Keyboard entry can show the final panel immediately. Touch uses deliberate activation and retains scrolling and tap geometry.
- In a search combobox with listbox results, keep DOM focus in the input and the active descendant tied to an existing option. Reset or reconcile the active result when the query changes. Keyboard movement can scroll the selected result into view. A stationary pointer over that moving list should not override the keyboard selection. Intentional pointer movement can retake selection without forcing another scroll. On modal dismissal, restore the opener or another logical target if the opener is gone. Check query, focus, list scroll and page scroll separately.

## Theme changes

- Define precedence between an explicit preference, system scheme and fallback. Apply the available authoritative preference before first content paint and keep the semantic `color-scheme` consistent. With scripts off, CSS can follow the system scheme even when client storage is unavailable. Keep storage or save failure truthful.
- Apply linked foreground and background roles together, including active/hover controls and surfaces. Palette interpolation can leave a readable final pair illegible between frames. Verify early and intermediate contrast and settled appearance, including the immediate fallback.
- Make a curtain or other capture-based effect optional. Feature-detect the API and switch immediately on unsupported, rejected or reduced-motion paths. For a native View Transition, participating live elements can be excluded from hit testing. Keep the active document interactive during the animation or skip/cancel the visual effect when it would mask focus or swallow input. One tested approach clips away the old visual layer over the live document after the update. The direction and duration belong to the product. Validate the actual target engines.
- Check first paint and reload in the system schemes, rapid repeat before capture and during the effect, keyboard focus and a separate click while moving, reduced motion, API absence, and cleanup after success or interruption. Verify final preference, focus and scroll with actual browser events. [Visual Evidence Integrity](visual-evidence-integrity.md) covers the temporal proof.

For existing cross-tab theme synchronization through `localStorage`, exercise
a changed preference and a repeat of the stored value. Verify the applied
theme in the writer and another same-origin tab sharing its storage area. A
changed write queues a `storage` event for the other tab. The writer receives
no event for its own write, and repeating the stored value with `setItem()`
queues no event. Record observed events and applied theme separately. Keep
the existing preference precedence and save-failure behavior. See
`src-whatwg-html-web-storage` §12.2.1.

When an existing preview shortens text by graphemes, check the selected
cutoff with text combining a base letter, a joined emoji or a flag.
`Intl.Segmenter` supplies the source index for the next grapheme. Add the
ellipsis only when text is omitted under that preview contract. Exercise an
exactly-fitting control and use the real control to expand and collapse.
Verify the exact text and the control's expanded state after each action.
See `src-ecma402-intl-segmenter-preview`,
`src-ecma402-intl-segmenter-source-index`.

When a localized list contains links or controls, use the `element` parts
from `Intl.ListFormat.formatToParts()` to place each item and preserve the
`literal` parts as surrounding text. Track item identity by occurrence so
repeated labels can have distinct destinations. Check a label containing
punctuation, read the rendered list, and activate each action in the
supported locale. See `src-ecma402-list-format-parts`.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "interaction-continuity-contract",
      "type": "pattern",
      "text": "Apply real state and visible focus immediately. Separate hover preview, click/touch activation and keyboard selection. Guard against stale callbacks and stationary pointers. Preserve stable targets, readable no-script content, working controls and immediate reduced-motion feedback.",
      "source": "pat-interaction-continuity",
      "covers": ["interaction-continuity"],
      "activate_when": ["risk:interaction-continuity"],
      "phase": ["planning", "implementation"],
      "priority": 94
    },
    {
      "id": "interaction-continuity-verification",
      "type": "verification",
      "text": "Exercise hover-to-click, keyboard takeover, Escape/focus return, rapid repeat, touch, reduced motion and no-script fallback as applicable. Assert event destination, scroll, usable focus and that exposed controls work.",
      "source": "pat-interaction-continuity",
      "covers": ["interaction-continuity"],
      "activate_when": ["risk:interaction-continuity"],
      "phase": ["verification"],
      "requires": ["visual-evidence-temporal-input"],
      "priority": 96
    },
    {
      "id": "theme-continuity-contract",
      "type": "pattern",
      "text": "Define preference precedence and first paint. Change foreground/background together, use CSS system fallback for script-free reading, and keep latest intent through repeated activation. Skip or cancel visual capture when it would mask focus or swallow input.",
      "source": "pat-interaction-continuity",
      "covers": ["theme-continuity"],
      "activate_when": ["risk:theme-continuity"],
      "phase": ["planning", "implementation"],
      "priority": 96
    },
    {
      "id": "theme-continuity-verification",
      "type": "verification",
      "text": "Verify first paint, reload and initial system scheme, then repeat input before and during capture. Check intermediate contrast, live focus/hit targets, unchanged reading position, reduced motion, API absence and final preference/cleanup.",
      "source": "pat-interaction-continuity",
      "covers": ["theme-continuity"],
      "activate_when": ["risk:theme-continuity"],
      "phase": ["verification"],
      "requires": ["visual-evidence-temporal-input"],
      "priority": 96
    }
  ]
}
```
