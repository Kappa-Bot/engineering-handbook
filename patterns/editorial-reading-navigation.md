---
id: pat-editorial-reading-navigation
kind: pattern
status: active
owner: engineering
version: "0.12"
applies_to:
  - long-form-web-documents
  - editorial-reference-surfaces
sources:
  - src-whatwg-dom-treewalker-filter-receipt
  - src-w3c-font-loading-ready-cycle-receipt
  - src-css-scroll-anchoring-overflow-anchor
  - src-whatwg-html-anchor-href
  - src-whatwg-url-relative-state
  - src-w3c-wcag-22
  - src-w3c-aria-apg
  - src-rfc-9110
  - src-whatwg-html-document-base-url
  - src-w3c-css-scroll-snap-1-offsets
  - src-whatwg-html-fragment-scroll-focus
  - src-whatwg-html-hidden-until-found
  - src-w3c-css-overflow-3-print
  - src-w3c-css-position-3-sticky-scrollport
  - src-playwright-page-pdf-print-media
last_verified: 2026-11-30
review_due: 2027-05-13
---

# Editorial Reading and Navigation

Use for regulations, manuals, technical references, procedures, and learning sequences people read, cite, resume or print. The reader's purpose determines the entry point. Apply [the UI baseline](../standards/ui-ux-quality-baseline.md) and the product's own design and content authority.

## Source and reading order

- Identify the document, audience and relevant edition or approval status before optional orientation. Put the title and status before the compact contents control in reading and keyboard order. Distinguish source text from summaries, navigation group names, training prompts and planning aids. Preserve source wording, order and meaningful relationships where fidelity is required.
- Organize entry points by reader intent, such as consulting the source, following a procedure or resuming training. Keep the first useful action and high-value destinations discoverable without waiting for motion. Use headings, lists and native links for stable structure. Measure line length, type size, line spacing and table density with representative copy in the actual font, across narrow and wide layouts. Use the product's typography and language to choose values.
- Keep real row/column headers and associations for tabular information. Wrap real long values, including references and identifiers, before choosing local scrolling for an intrinsically two-dimensional table. Keep the rest of the page within the reflow floor. Test that readers can find, select and copy complete values in context. Check a generated PDF or the intended print output from a focused deep link. Preserve headings, full table text and relationships across page breaks. Remove screen controls and focus rings from print while retaining visible focus on screen.
- Deliver the source in readable HTML when scripting is unavailable and the content is already known. Keep essential destinations as links. When saved progress or editable steps require scripting, expose a truthful reading view with the relevant sections available. Only expose working tracking controls and counters once they can reflect the user's action.

## Three distinct navigation states

1. **Shared destination.** Use stable IDs on meaningful headings or sections and real links to them. Let explicit navigation establish a shareable fragment and normal browser history. Test direct entry, internal activation, reload, invalid fragments, and Back/Forward. Keep a legitimate destination readable below any sticky header, including after breakpoint changes. Prefer native scroll and focus behavior. If scroll animation makes the location indeterminate or competes with restoration, settle the destination immediately.
2. **Live reading position.** Track the visible section independently of the shared URL. Mark the current location within the contents, for example with `aria-current="location"`. If groups auto-open as the reader scrolls, defer hiding a group while it contains focus. A deliberate jump should move focus to a meaningful, visible destination where needed, particularly when its trigger will become hidden. Keep the compact and wide index in sync from one destination list. Bound the index to the usable viewport and let readers collapse it when it would dominate the text.
3. **Resume or completion.** Return from a step to the relevant group or source. A last-viewed reference is a convenience, with an explicit entry point and valid fallback. Keep it separate from confirmed completion, authorization and any sensitive record data. Recover the actual route, fragment and focus after interruptions as appropriate.

For in-product discovery, test natural queries, exact titles or numbered targets, and near-misses where the same number occurs in body text. Prefer an exact intent match over incidental terms when the product recognizes that intent. Return the corresponding real destination and offer an actionable empty state. Use [Interaction Continuity](interaction-continuity.md) for the search input and results.

## Acceptance

When a browser reading inventory uses `TreeWalker` filters, verify the actual sequence of accepted descendants. Exercise a skipped container and a rejected subtree separately and confirm ordinary sibling content remains in the reading inventory. See `src-whatwg-dom-treewalker-filter-receipt`.

When editorial geometry depends on fonts added after an earlier readiness receipt, check the `FontFaceSet.ready` promise for the later load. Observe an actual font change and the resulting geometry before using that geometry for reading or navigation verification. See `src-w3c-font-loading-ready-cycle-receipt`.

For an editorial reading surface that inserts content above the current reader position, check the visible content marker and scroll offset before and after the insertion with the shipped `overflow-anchor` policy. Exercise an explicit opt-out control when isolating the browser's scroll adjustment. Keep the verdict scoped to the supported layouts and browser evidence exercised. See `src-css-scroll-anchoring-overflow-anchor`.

Inspect actual first useful content, sticky-header clearance and focus at the destination. Use a narrow viewport, browser zoom where relevant, a representative long table and direct or restored deep links. Check readable no-script content, text selection and a real print artifact when those uses apply. Record which surfaces, engines and native modes were exercised. [Visual Evidence Integrity](visual-evidence-integrity.md) defines the evidence boundary.

When a supported editorial deep link passes through an HTTP redirect,
record the response's Location separately from the browser's final URL
and rendered destination. A 3xx Location without a fragment inherits
the original fragment under HTTP semantics. Verify that the retained
or explicitly mapped fragment reaches the intended visible heading.
Compare with direct entry and check the existing fallback for a
retired fragment where applicable. See §10.2.2 of `src-rfc-9110`.

When an existing contents page defines `<base href>`, record
`document.baseURI` and the link's resolved URL before activation. A
fragment-only `href` can resolve to another document on the same origin.
Activate the link and verify the actual document, fragment and visible
target. For a jump intended to stay in the current page, confirm that
the document stays the same. See `src-whatwg-html-document-base-url` §2.4.3.

When a served editorial page supplies `Content-Location`, read its value
as representation metadata and verify the actual document base separately.
Compare `document.baseURI`, the resolved relative link and the received
route after activation. Include an omitted-header control and exercise an
explicit HTML base when the route uses one. See §8.7 of `src-rfc-9110`
and §2.4.3 of `src-whatwg-html-document-base-url`.

When an editorial placeholder and its intended link share markup, inspect
whether the anchor has an `href` attribute. An anchor with no `href` is a
placeholder. An empty `href` is a hyperlink and can resolve to the current
document URL. Check keyboard focus, the resolved URL and the visible
destination after activation. Compare an actual link to a known chapter.
See `src-whatwg-html-anchor-href` and `src-whatwg-url-relative-state`.

When an editorial link targets content inside `hidden="until-found"`, activate
the link by keyboard in a supported browser. Observe `beforematch` on the
ancestor while it still has the attribute. After navigation, verify that
the ancestor lost `hidden`, the intended text is in view, and the next Tab
continues from the destination. Record which element received focus. Where
readers can open the link without page scripts, repeat the landing checks
by opening its URL directly with scripting disabled. Even an element inside
an ordinary `hidden` section can match `:target` while remaining invisible.
See `src-whatwg-html-hidden-until-found` and `src-whatwg-html-fragment-scroll-focus`.

When an existing fragment jump lands inside a scroll panel with sticky
controls, activate the link by keyboard and identify the container that
moved. In the settled layout, check where the heading sits relative to the
full sticky stack at each affected breakpoint. Observe focus and the next
keyboard action separately. Both can succeed while a toolbar covers the
heading. If the layout uses `scroll-padding` on the scroller or `scroll-margin`
on the target, check the computed offset there and verify the resulting
clearance through the actual jump. See `src-w3c-css-scroll-snap-1-offsets`
§§4.2 and 5.1 and `src-whatwg-html-fragment-scroll-focus`.

When an editorial heading or control is meant to stick during scrolling,
measure the intended scroller's offset and the element's rendered position
before and after it reaches the sticky inset. An ancestor with
`overflow: hidden` can provide the nearest scrollport even when its own
scroll range is zero. `overflow: clip` clips without creating a scroll
container. Verify the element's position through the end of its containing
block. If the overflow style changes, check the intended clipping and
layout in the supported view. See the CSS Overflow and CSS Positioned
Layout Working Drafts, `src-w3c-css-overflow-3-print` §3.1 and
`src-w3c-css-position-3-sticky-scrollport` §3.4.

When a document offers printing or saving as PDF, test a section taller
than its scroll panel. Reach the last item on screen, then generate the
document through the supported print path. A fixed-height panel can leave
later items out of the PDF. Locate the first, middle and last items on
the rendered pages. If the complete sequence is promised, compare the
printed items and their order with the source. Repeat after any change
to the panel's print-specific height or overflow rules. In Playwright,
`page.pdf()` uses print media by default. See
`src-w3c-css-overflow-3-print` §3.1 and `src-playwright-page-pdf-print-media`.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "editorial-reading-contract",
      "type": "pattern",
      "text": "Put title, source and status before optional contents. Keep semantic headings and tables readable without scripts. Separate shareable fragment, live section, resume and completion. Preserve focused index links, visible anchor landings and history. Rank exact reading intent above incidental matches.",
      "source": "pat-editorial-reading-navigation",
      "covers": ["editorial-reading"],
      "activate_when": ["risk:editorial-reading"],
      "phase": ["planning", "implementation"],
      "priority": 94
    },
    {
      "id": "editorial-reading-verification",
      "type": "verification",
      "text": "Check title before the compact index, native deep-link arrival below sticky UI, active section versus URL, focused group and Back/Forward. Inspect narrow/zoomed real tables, no-script text, copy and the generated print output where applicable.",
      "source": "pat-editorial-reading-navigation",
      "covers": ["editorial-reading"],
      "activate_when": ["risk:editorial-reading"],
      "phase": ["verification"],
      "priority": 94
    }
  ]
}
```
