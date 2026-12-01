---
id: pat-visual-evidence-integrity
kind: pattern
status: active
owner: engineering
version: "0.7"
applies_to:
  - visual-regression
  - ui-acceptance
sources:
  - src-whatwg-canvas-smoothing-enabled
  - src-whatwg-html-canvas-putimagedata-pixel-placement
  - src-whatwg-html-canvas-bitmap-dimensions
  - src-pillow-image-alpha-composite
  - src-pillow-image-masked-paste
  - src-w3c-png3-static-image-animation
  - src-pillow-apng-default-image-frame-index
  - src-playwright-locator-click
  - src-ecc
last_verified: 2026-11-05
review_due: 2027-02-05
---

# Visual Evidence Integrity

## Intent

Screenshots are useful only when they prove the state they claim to show.

This Pattern was promoted after mature internal projects exposed false confidence from large screenshot sets whose filenames, state transitions, viewport identities or retained artifacts did not match the actual UI.

The objective is **evidence truth, not screenshot volume**.

## 1. Define semantic coverage before capture

For a material visual acceptance run, define the required semantic states first.

Good state names describe product meaning:

- `origin-validation`;
- `inventory-multi-room`;
- `theme-dark`;
- `agenda-month`;
- `draft-resumed`.

Avoid opaque `state-01`, `step-07` or screenshot-count targets unless the number itself is a stable domain concept.

Completeness comes from the required-state matrix, not from "we generated N screenshots".

## 2. Assert state before capture

A capture helper MUST NOT assume that clicking a button advanced the UI.

Before retaining evidence:

- drive the UI through deterministic user/product actions or deliberate seeded state;
- assert the semantic marker that proves the intended state;
- only then capture.

Examples:

- assert the Month control is selected before naming a screenshot `agenda-month`;
- assert the expected validation message before `*-validation`;
- assert theme resolution before `system-dark`;
- assert the expected workflow chapter before calling it populated/review.

A filename is metadata, not proof.

## 3. Isolate scenarios

Each semantic scenario MUST begin from a deliberate state boundary.

Where browser persistence matters:

- use a fresh context/storage state; or
- explicitly seed the exact persistence needed by that scenario.

An "empty" capture MUST NOT accidentally inherit a draft from a previous scenario. Viewport/theme/project loops MUST NOT leak local/session state unless the scenario explicitly tests persistence.

## 4. Bind provenance to the artifact

When a still from an animated PNG is used as visual evidence, specify whether
it should show the static image or the first animation frame. A separate
static image can precede the animation. In Pillow, check `default_image`
before selecting the frame index. Reopen the exported still and verify a
distinguishing pixel or other visible marker for the promised state.
See `src-w3c-png3-static-image-animation` and `src-pillow-apng-default-image-frame-index`.

When visual evidence is used for durable acceptance/release claims, retain enough metadata to establish what produced it.

A strong metadata contract includes, as applicable:

- browser/project;
- route/surface;
- semantic state;
- CSS viewport width/height;
- device scale factor;
- actual image pixel dimensions;
- theme/color-scheme state;
- capture kind (`viewport`, `full-page`, `print`, etc.);
- build/commit identifier when evidence spans releases;
- artifact SHA-256 or equivalent content hash.

CSS viewport dimensions and image pixel dimensions are not necessarily equal on device-emulation projects. Evidence tooling MUST account for device scale rather than declaring valid mobile images corrupt—or accepting mislabeled images—based on raw dimensions alone.

### Regression claims require a comparable baseline

To claim a visual regression comparison passed, identify both the reviewed baseline and the candidate by build/artifact provenance, then compare equivalent routes, semantic states, content, browser, viewport and theme. Explain any controlled difference; a pixel threshold alone cannot make unlike states comparable.

If no valid baseline exists, report **regression comparison not established** (`not run` or `inconclusive`, with the reason), not "no regressions". A new design can still be evaluated against its explicit product/accessibility criteria and approved as a new baseline; that is a different claim.

Review intentional visual changes before replacing a baseline. Do not regenerate or approve all snapshots merely to turn a failing comparison green. Keep the reference and review decision attributable to the change.

## 5. Prevent overwrite and cross-run contamination

Different projects/browsers/viewports/themes/states MUST resolve to distinct artifact identities unless they are intentionally declared equivalent.

Dedicated cross-browser runs SHOULD use dedicated project names/roots so results from a base suite cannot silently overwrite or mix with canonical cross-browser evidence.

Before a canonical evidence run, clear or isolate its output root so stale files cannot make incomplete coverage appear complete.

## 6. Detect fake diversity

If two semantic states are expected to look different, exact-identical screenshot hashes SHOULD fail the evidence check unless the equivalence is explicitly justified.

Duplicate detection is not a visual-regression algorithm; it is a guard against:

- blind state loops;
- failed navigation;
- overwritten output paths;
- un-applied themes;
- stale captures.

## 7. Review boards/contact sheets

When a review depends on scaled canvas imagery, render the same source with
image smoothing enabled and disabled. Sample actual pixels on both sides of a
color boundary and include an unchanged border. Record the observed pixels and
the scale used for that comparison.
See `src-whatwg-canvas-smoothing-enabled`.

When producing a visual comparison with putImageData, verify the actual
destination pixels while a transform and global alpha are active. Compare an
ordinary drawing operation under the same context state and sample the
intended pixel, its transformed counterpart and an untouched control.
See `src-whatwg-html-canvas-putimagedata-pixel-placement`.

When a review board exports a canvas after resizing, read a known pixel from
the actual export. Assigning the intrinsic `width` can reset the bitmap and
drawing state even when the numeric width stays the same. Compare a CSS
display resize and a deliberate redraw before accepting the export.
See `src-whatwg-html-canvas-bitmap-dimensions`.

When a visual evidence export overlays translucent RGBA pixels, verify the
reopened image against the intended compositing operation. Pasting an RGBA
foreground using itself as the mask blends the alpha channel too. On a
transparent background this can yield a lower output alpha than source-over
compositing with `alpha_composite()`. Sample an actual translucent pixel and
include opaque and transparent controls.
See `src-pillow-image-alpha-composite` and `src-pillow-image-masked-paste`.

Contact sheets/boards can accelerate human visual review but are derived artifacts.

If a release/acceptance claim depends on them:

- generate them from verified evidence metadata;
- retain them as named artifacts;
- fail the evidence gate when a required board is missing.

Do not claim a board was reviewed if it was not retained/generated in the canonical run.

## 8. Geometry evidence

Document-level overflow checks are not enough for transformed/animated compositions.

For critical elements, visual QA MAY include assertions that their bounding boxes remain within the practical visual viewport or intended container at important animation/layout states.

Use this to catch content that is technically inside the layout tree but visibly clipped/offscreen.

## 9. Automation vs native truth

Automated browser evidence SHOULD cover repeatable regressions broadly.

It MUST NOT be reported as proof of:

- launcher icon refresh on a real OS;
- native virtual-keyboard behavior that was not exercised;
- physical camera ergonomics;
- installed-PWA behavior on an untested platform;
- assistive-technology combinations not actually tested.

Record those as separate manual/native gates.

### Verify motion and its input

For a material transition, retain or inspect its starting state, early/intermediate frames, settled state and the next action. A timed trace, recording or controlled frame sequence can show a flash or blocked target that a final screenshot misses. Record whether the samples come from the actual paint, a frame after load, or a simulated DOM state. For translucent, moving or overlapping layers, inspect foreground/background contrast on the actual composed surface and identify what portion was visible.

An input helper can scroll a control, wait for stability or dispatch a synthetic event before the measurement starts. For scroll/focus and in-motion hit testing, record before/after position and the event target. Use real input at the already-visible control without pre-scrolling. When using a coordinate, resolve it from the visible target and verify the event landed there. A locator-based action remains appropriate when bringing the target into view is part of the intended user journey. If the helper moved the sticky header first, preserve the diagnostic result and rerun with the intended input before attributing movement to the product. See `src-playwright-locator-click`.

## 10. Minimum acceptance record

A material visual acceptance result SHOULD make it possible to answer:

1. What exact build was tested?
2. Which semantic states were required?
3. Which browsers/projects/viewports/themes produced evidence?
4. Was state asserted before capture?
5. Was scenario storage isolated?
6. Were expected-distinct frames checked for accidental duplicates?
7. Which visual/native checks were manual?
8. What was not run?
9. Which comparable baseline supports any no-regression claim, or why is that comparison not established?

If those questions cannot be answered, the evidence is useful for debugging but weak as release proof.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "visual-evidence-assert-state-first",
      "type": "constraint",
      "text": "Assert the intended semantic UI state before capturing visual evidence; filenames or action attempts are not proof that the state was reached.",
      "source": "pat-visual-evidence-integrity",
      "covers": ["compatibility"],
      "activate_when": ["surface:frontend", "archetype:visual-regression-fix", "archetype:ui-flow-change"],
      "force": "must",
      "phase": ["implementation", "verification"],
      "priority": 90
    },
    {
      "id": "visual-evidence-bind-provenance",
      "type": "verification",
      "text": "Bind visual evidence to build, route, semantic state, viewport/project/theme and artifact identity. A no-regression claim needs a reviewed comparable baseline; without one, report the comparison as not established, separately from new-design acceptance.",
      "source": "pat-visual-evidence-integrity",
      "covers": ["compatibility"],
      "activate_when": ["surface:frontend", "archetype:visual-regression-fix", "archetype:ui-flow-change"],
      "phase": ["verification"],
      "priority": 88
    },
    {
      "id": "visual-evidence-native-boundary",
      "type": "constraint",
      "text": "Do not report browser automation as proof of native launcher, virtual-keyboard, physical-camera, installed-PWA, or assistive-technology behavior that was not actually tested.",
      "source": "pat-visual-evidence-integrity",
      "covers": ["compatibility", "accessibility"],
      "activate_when": ["capability:pwa", "surface:frontend"],
      "force": "must-not",
      "phase": ["verification"],
      "priority": 94
    },
    {
      "id": "visual-evidence-temporal-input",
      "type": "verification",
      "text": "Use frames or traces for first, intermediate and settled states, with a real following input. Record target, focus and scroll before/after. Prevent the harness from scrolling or waiting away the condition being measured. Distinguish composed pixels, DOM and native-device evidence.",
      "source": "pat-visual-evidence-integrity",
      "covers": [],
      "activate_when": ["risk:interaction-continuity", "risk:theme-continuity", "risk:design-fit"],
      "phase": ["verification"],
      "priority": 92
    }
  ]
}
```
