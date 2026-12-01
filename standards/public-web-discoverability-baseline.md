---
id: std-public-web-discoverability-baseline
kind: standard
status: active
owner: engineering
version: "0.22"
applies_to:
  - public-marketing-websites
  - indexable-product-vertical-pages
  - client-business-websites
  - public-documentation-and-apis
  - public-agent-services
sources:
  - src-whatwg-urlsearchparams-record-sequence
  - src-whatwg-html-base-target-default-context
  - src-whatwg-html-reading-plain-text-documents
  - src-ecma402-displaynames-of-fallback
  - src-whatwg-html-parser-document-readiness
  - src-ecma402-canonical-locale-list
  - src-ecma402-numberformat-supported-locales
  - src-whatwg-html-rel-keyword-comparison
  - src-whatwg-dom-rellist-membership
  - src-w3c-selectors-ascii-case
  - src-google-seo-starter-guide
  - src-google-international-hreflang
  - src-google-canonical-url-guidance
  - src-google-js-seo-canonicals
  - src-google-block-indexing
  - src-google-sitemaps
  - src-google-site-names
  - src-google-favicon-search
  - src-google-image-search-markup
  - src-google-organization-structured-data
  - src-open-graph-protocol
  - src-google-ai-features
  - src-google-sitelinks
  - src-google-sitemap-build
  - src-google-crawl-errors
  - src-google-ai-optimization
  - src-google-ai-generative-performance
  - src-google-web-multimodal-performance
  - src-google-search-doc-updates
  - src-google-local-ranking
  - src-bing-ai-performance
  - src-bing-ai-topics-portfolio
  - src-openai-web-crawlers
  - src-google-business-profile-edit
  - src-bing-webmaster-site-verification
  - src-bing-webmaster-sitemaps
  - src-bing-places-business
  - src-indexnow-protocol
  - src-rfc-8288
  - src-rfc-9110
  - src-rfc-9111
  - src-rfc-9727
  - src-iana-link-relations
  - src-cloudflare-markdown-agents
  - src-rfc-9460
  - src-ietf-dns-aid-draft
last_verified: 2026-11-21
review_due: 2027-02-12
---

# Public Web Discoverability & Search Brand Baseline

## Purpose, scope and authority

Define an evidence-based quality floor for **public websites intentionally eligible for organic discovery**, including MelodIQ Systems corporate surfaces, public landing pages for product verticals (Ops OS, Dental OS, Church OS, etc.) and websites delivered to individual businesses/leads.

This Standard governs **the technical and truthful prerequisites we control**: indexability policy, crawl/metadata consistency, identity, structured data, visual previews, trust and verification. Search ranking, featured answers, site names, knowledge panels, chosen snippets, sitelinks and AI-generated summaries remain decisions of the search engine and **MUST NOT** be promised as guaranteed deliverables.

Use `pb-public-web-discoverability-launch` for the implementation/operational sequence. Use `std-ui-ux-quality-baseline` for the actual public page, `pat-design-context-layering` for brand-specific systems and `pat-visual-evidence-integrity` for rendered evidence. The client/site repository retains its own business identity, route inventory, legal obligations, launch approval, framework details, deployment configuration, owner and visual art direction. A corporate example never becomes default branding for client sites.

### In scope and intentional exclusions

| Surface | Default policy | Boundary |
| --- | --- | --- |
| Live corporate marketing site | Indexable **after** its repo-specific release approval | Legal/public identity and operational claims must be publishable |
| Public vertical product/service landing | Indexable when accurate, useful and genuinely released | Do not imply that an unfinished SaaS module is available |
| Client or lead website published under its brand | Indexable after the client's authorized publication gate | Client owns its business facts; use client domain/name/assets, not MelodIQ's entity |
| Demo, preview, staging or draft | Explicitly non-indexable by default; auth if confidential | A public preview link is not approval to index |
| Authenticated CRM, tenant data, admin, API, restricted files | Excluded from public search inventory | `robots.txt`/`noindex` are not access controls: protect sensitive resources at their actual security boundary |

Intentional non-indexation is a valid product state, **not automatically a defect**. Opening a closed site to crawlers, enabling collection forms, changing client DNS or connecting analytics/third-party services is a separate, authorized release decision, not a cosmetic SEO fix.

## 1. Ownership and discoverability contract

For every release/major redesign that changes public discovery, the owning repository MUST identify:

1. Real public entity and its **verified** published business name (and permitted variations), canonical origin and domain operator.
2. Route classes: indexable public, public-but-excluded, private/authenticated, preview/draft, redirect and removed.
3. Explicit launch/indexability state and decision owner; repo-specific legal, privacy, consent, contact and availability blockers.
4. Target audience/intention, language/locales and the action a visitor can genuinely perform on each important destination.
5. Assets and external profiles the owner has rights to publish; client approvals and delegated Google Search Console/DNS access if applicable.

The contract MAY live in the repo's existing launch checklist/operational spec; **do not create a second competing tracker**. A reusable website template MAY offer a safe initial non-indexable profile, but MUST require an explicit publication decision per customer and domain.

## 2. Crawl, indexing and canonical coherence

For a site deliberately opened to search:

- `robots.txt`, meta robots, `X-Robots-Tag`, canonical links, HTTP status, redirects and sitemap MUST express a coherent route policy. A broad `Disallow: /` or global `noindex` MUST NOT remain accidentally active after launch.
- A `noindex` directive MUST be crawlable by engines expected to honor it. Blocking that URL in robots may prevent the crawler from seeing `noindex`; relying on both at once is not an effective removal strategy. No robots directive substitutes for authentication/authorization.
- Pages selected as canonical SHOULD return normal successful HTML at their final canonical host/protocol; alternate www/apex, HTTP/HTTPS or trailing-slash variants SHOULD resolve consistently rather than produce competing identities.
- A published sitemap SHOULD reflect the **actual intentionally indexable canonical URLs**, excluding demos, login, admin, API, unpublished clients, search/filter variants, broken pages and redirects. Use genuine modification timestamps when supplied; omit fabricated `lastmod`.
- Google explicitly ignores sitemap `<changefreq>` and `<priority>` values. `<lastmod>` is useful only when it reliably describes a real significant page update; a deployment timestamp, nightly build, daily schedule or cosmetic regeneration is not a factual modification date. Keep genuinely changed pages current and leave unverified dates absent.
- Treat a Google Search Console "could not fetch" / "crawling problem" observation as a diagnostic hypothesis, not proof of a specific server fault: compare URL Inspection and Crawl Stats against actual server/CDN/security logs, robots responses, redirects, WAF challenges, `403`, `429`, `5xx`, JS/CSS/image fetches and representative Googlebot requests verified through the search engine's published methods. Distinguish repeatable site faults from temporary Google-side behavior; never relax a private-route firewall to make public crawling pass.
- For multilingual content, advertise only real maintained locale versions and use consistent canonicals and `hreflang` when warranted. Do not create empty/duplicate localized or service-area doorway pages.
- For a focused `hreflang` review, map equivalent maintained pages by locale and record each fully qualified final URL, language, HTTP status and declared canonical. Inspect the actual output of the site's chosen method (HTML `head`, HTTP `Link` response header or XML sitemap). One method is sufficient for Google. Check each version's self-reference and the return link for every advertised pair. Google ignores unreturned pairs and can still process reciprocal subsets. `x-default` is optional for unmatched locales. Use a same-language canonical where available and document the best substitute when no same-language canonical exists. Keep intentional Preview/private/indexability decisions and mark unobserved checks `NOT RUN`. Record route-level findings separately from indexing, ranking or launch approval. See `src-google-international-hreflang` and `src-google-canonical-url-guidance`.
- Missing, retired or nonexistent routes MUST return honest 404/410 or appropriate redirects, not generic 200 landing pages that imply content exists.

When a public page with an HTML canonical uses hydration or client-side routing, compare the intended canonical for that route with every `rel="canonical"` link in the original response’s `head` and in the rendered `head` after hydration. Record the count and resolved URLs at each stage, including repeated targets. Google recommends keeping an original declaration consistent on the same page. If JavaScript alone supplies the canonical, check that rendering produces one intended declaration. For a client-side transition under review, compare the resulting head with a direct load of the destination and its intended canonical. These observations establish what the site declares. Google’s choice of canonical and indexing require separate evidence. See `src-google-js-seo-canonicals` and `src-google-canonical-url-guidance`.

When a route is meant to send a canonical URL in an HTTP `Link` header,
inspect its final `GET` response. Record the response URL, media type and
each `rel="canonical"` target. Compare the targets with the intended
canonical and record any missing declaration. If the page also declares a
canonical in its HTML `head`, compare its resolved URL with the header
target even when the HTML is unchanged. For a PDF, inspect the header on
the file's own response. See `src-google-canonical-url-guidance` (the
canonical HTTP header method) and `src-rfc-8288` §3.

Scope matters: a one-page brochure may not need an elaborate sitemap generator, but it still requires explicit indexability/canonical behavior. Never force PWA/offline, CMS, SEO SDKs, cookies, analytics or automated page factories for the sake of a checklist.

When collecting canonical links from served HTML, compare the emitted `rel`
keyword under HTML's ASCII case and whitespace rules. Include uppercase and
mixed-case declarations, an ordinary lowercase control and a
nonbreaking-space boundary. A literal `relList.contains()` call checks the
actual token spelling. Verify the matched elements and their declared target
URLs against the scoped route fixture. Record external search evidence
separately. See `src-whatwg-html-rel-keyword-comparison`,
`src-whatwg-dom-rellist-membership`, `src-w3c-selectors-ascii-case`.

When locale-aware content uses `Intl`, test canonicalized input, support for
the constructor in use and its resolved locale. Include an invalid tag and a
valid tag unsupported by the tested runtime. Verify the served route's
language and alternate declarations through the route evidence above,
including the actual content selected when a formatter falls back. See
`src-ecma402-canonical-locale-list`,
`src-ecma402-numberformat-supported-locales`.

## 3. Page metadata and genuinely useful information

When a faceted link must carry repeated values, inspect the destination
request created from the chosen URLSearchParams initializer. Use two entries
with the same name and a single value containing a literal comma. Read the
decoded entries in order at the receiver. A record initialized with an array
of strings produces one comma-joined value, while repeated name/value pairs
produce separate entries.
See `src-whatwg-urlsearchparams-record-sequence`.

When a page defines a default browsing context through base target, verify
where a targetless link actually navigates. Record the final URLs of the
parent and the intended named frame, then compare an explicitly targeted link
and the no-base control.
See `src-whatwg-html-base-target-default-context`.

When the source of a public page contains an expected anchor but its route is
missing from the rendered document, check the final response media type.
Identical markup served as `text/plain` can be displayed as literal text.
Compare the response bytes, `document.contentType`, live links and an actual
navigation on the HTML response.
See `src-whatwg-html-reading-plain-text-documents`.

When a public locale selector uses `Intl.DisplayNames`, check an available
localized name and a valid code for which the runtime has no display name.
Depending on the configured fallback, `of()` can return the code itself or
`undefined`. Verify the visible fallback and the destination it opens. Keep a
malformed code as a separate input check.
See `src-ecma402-displaynames-of-fallback`.

Each important indexable page SHOULD provide:

- A concise, purpose-specific HTML title, non-spammy meta description, correct language and one meaningful primary page heading.
- A self-consistent canonical URL and crawlable, semantic HTML content/navigational links. Key brand/service information must not exist *only* in client-side state inaccessible to crawlers.
- Distinct copy matching the real visitor question: service offered, audience, scope, location **only when true**, differentiating evidence and next action. Never copy the same generic AI-written pitch across clients or create pages solely for variants of a keyword.
- Internal links with comprehensible labels to relevant real pages; important pages should be reachable without speculative sitemap or UI-only navigation.

**Sitelinks are engine-selected, not publisher-configured.** Google derives optional shortcuts from site structure, relevant descriptive titles/headings, concise link anchors and actual query usefulness. There is no `sitelinks` switch or structured-data property that forces any particular multi-link result. Verify key pages are indexable and genuinely reachable via navigation and contextual links; observe brand searches with date, device and location. Do not `noindex` useful pages merely to sculpt a particular sitelink group. The discontinued *sitelinks search box* is a different feature.

The search engine may rewrite the displayed title or snippet. A provided description is a useful input, **not a control over Google's final text**. A click-through destination MUST substantiate what the search preview and CTA promise.

Google can show a page as a supporting link in AI Overviews or AI Mode only when Google has indexed it and can show a search snippet. No AI-specific markup is required. A page-wide `nosnippet` can leave a page indexed while withholding the preview. Check the served robots meta and `X-Robots-Tag` against the owner's preview policy. Changing that policy requires the owner's approval. Do not claim that a special file, schema or wording guarantees inclusion/citation. Other engines' behavior requires their own current primary evidence; speculative tactics do not override this Standard or the site's publication decision. Commercial context and proof are maintained through `pb-marketing-context-and-content`, not a second SEO brief.


**2026 AEO/GEO operating rule.** Google's current generative-AI guide prioritizes original, expert and verifiable first-hand information, technical accessibility, meaningful images and clear public entity context. It explicitly advises against Google-specific "hacks" such as arbitrary content chunking, unnecessary `llms.txt` files, and fabricated mentions. Existing optional agent-friendly Markdown/Link facilities in §8 serve their own documented accessibility/negotiation contract; they **are not Google ranking or AI-citation prerequisites**. Google retired FAQ rich-result presentation in 2026; keep FAQs only for useful visitor questions, not promised rich-result real estate.

**Measure each search/AI channel separately.** As of 2026, Google Search Console offers separate generative-AI performance views (including Search and Discover), and multimodal Search reporting where available; Bing Webmaster Tools offers AI Performance citations, cited pages and grounding queries plus a Topics Portfolio beta. Their counts/availability vary by property and do **not** equal individual answer placement, guaranteed citation, user intent, clicks, paid conversions or search ranking. Record report names, time ranges and query cohorts, compare to classic Search/Maps data, and mark unavailable/unauthorized views `NOT RUN`. Do not infer demand from a single AI answer screenshot.

**Other answer engines use independent crawler policies.** For optional ChatGPT Search discoverability, OpenAI documents `OAI-SearchBot` access via `robots.txt` and verified IP ranges; `GPTBot` is a separate model-training control. The owner decides whether search inclusion and training uses are permitted. Do not enable an AI crawler, weaken a WAF, expose noindex/private pages, or treat `ChatGPT-User` as an automatic indexing bot without the site's authorized policy.

When an existing public page depends on a script for content under review,
capture the served markup, the browser's document readiness and the actual
rendered content signal. Hold a controlled deferred script and compare the
visible page before and after it executes. If asynchronous scripts also
affect the content, exercise their independent completion and confirm the
content itself at the receiver. See
`src-whatwg-html-parser-document-readiness`.

## 4. Entity, structured data and local business truth

Structured data MUST reflect publicly visible facts the site owner has verified.

- `WebSite` on the homepage MAY supply preferred site name and canonical URL; avoid duplicate, contradictory `WebSite` entities. Site-name choice is automated and domain/subdomain-scoped, **not freely selectable per subdirectory**.
- `Organization`, an eligible `LocalBusiness` subtype, `BreadcrumbList` or other schema MAY be used only where supported by the real content and primary search-engine documentation. Type selection should follow the actual entity, not perceived rich-result value.
- Published `legalName`, address, company form, registration/tax identifiers, phone, email, service area, opening hours, `sameAs`, logo, `priceRange`, reviews, ratings and offers MUST NOT be fabricated, inferred from unrelated businesses or copied from the web agency into a client's entity.
- `sameAs` links require controlled/verified official profiles. Public client testimonials/case studies require genuine evidence and publication rights; review markup must follow the target engine's current eligibility rules.
- JSON-LD MUST be serialized safely (including escaping markup-breaking characters when embedded in HTML), free of duplicate IDs/contradictory canonical hosts, and checked against the actual served DOM. Schema validators test syntax/eligibility, **not** guaranteed visual features.
- Local business listings and Google Business Profile require the business to meet applicable eligibility criteria; do not register fictitious offices, virtual locations or duplicate profiles for acquisition advantage.
- For eligible service-area businesses, review the *existing owner-controlled* Google Business Profile before suggesting a new listing. Google describes local visibility primarily through relevance, distance and prominence; no directory submission or keyword repetition can guarantee a Maps position. Cross-check approved name/phone/website/service area with real third-party citations, document mismatches as leads for owner verification, and request corrections via legitimate mechanisms. Do not republish scraped addresses, rates, fleets, hours, or third-party review totals as verified facts.
- Do not implement self-serving local-business review stars or aggregate ratings as a shortcut to rich results. Independently verify markup eligibility, moderation, source and presentation against current official requirements; a valid Schema.org graph is not rich-result entitlement.

One agency may manage implementation, but the client’s entity, name, domain, legal details and listing ownership remain the client's unless a real agreement states otherwise.

## 5. Search and social visual quality

A technically correct site with a generic globe icon, broken social card or misleading brand treatment has not met the intended brand-discovery outcome.

- Each live site SHOULD ship a **genuine**, recognisable, crawlable favicon on a stable URL, square and legible at small sizes, matching that site's authorized identity. For Google search, follow current favicon size/crawl rules (the present guide recommends larger than 48×48 while requiring at least 8×8); verify the served file rather than only the asset manifest.
- Company/logo structured-data assets, if present, MUST be genuine and available over the declared canonical origin; validate the current engine's resolution/crawl requirements separately from favicon requirements.
- Every **intentionally shareable public URL**, including a demo or draft deliberately kept `noindex`, MUST have a recognisable, truthful social preview as a release deliverable. An authenticated/private URL is not a shareable public surface: never loosen access just to render a card.
- The served HTML MUST expose coherent Open Graph data (`og:title`, `og:description`, `og:type`, `og:url`, absolute HTTPS `og:image`, and descriptive `og:image:alt`). Specify image type/width/height when the framework supports them; provide a large-image Twitter card where applicable. Deep links SHOULD carry context-specific titles while using a reusable on-brand card when appropriate.
- When the served HTML declares several Open Graph images, group each
  image's structured properties under its own root in document order.
  Inspect the first preferred declaration and its own alternative text,
  dimensions and type where required. Exercise a reordered fixture and an
  absent field. Record the image actually selected by a specific external
  preview separately. See `src-open-graph-protocol`, “Arrays”.
- The actual image MUST show the right product/client identity, readable typography at message-thumbnail size, truthful visual copy and generous crop-safe margins. A 1200×630 landscape composition is a useful **design target**, not a universal protocol requirement. PNG/JPEG outputs are appropriate for social-platform compatibility even when normal in-page images are served as WebP/AVIF; avoid unnecessary large assets.
- Verify the **deployed origin**, not just source metadata: status 200, real image bytes/MIME/dimensions, absolute live image URL and share rendering/crop in a representative messenger such as WhatsApp when available. Verify the homepage and at least one important deep link; log `PASS` / `FAIL` / `NOT RUN`. Platform caches, crawler access restrictions and user preview settings can prevent a client from rendering a card; do not promise identical previews on every device.
- Never silently remove `noindex`, widen `robots.txt`, bypass authentication or expose unpublished data to satisfy a social scraper. If sharing is intentionally blocked, record the preview as `BLOCKED` and obtain a separate authorized publication/access decision.
- Optimize public in-page media without losing information or brand fidelity: use appropriately sized responsive WebP/AVIF sources where supported, true width/height and `sizes`, descriptive alternative text for informative photos, and avoid lazy-loading the real above-the-fold LCP image. Keep compatible social-preview image formats where external scrapers require them. Judge changes by measured field/lab Core Web Vitals (p75 mobile LCP, INP, CLS) and user experience; conversion to a modern format alone is not proof of speed or better ranking.
- Visual review SHOULD cover: 16–48px favicon rendering, light/dark search backgrounds, full and cropped social previews, mobile/desktop landing, typography/contrast/legibility, accessible text alternatives, image weight/performance and fidelity to client/vertical brand.
- Where stronger art direction is warranted, explore purposeful creative alternatives (e.g. restrained brand, editorial offer, authentic sector context). **Do not turn visual consistency into identical agency templates**, synthetic logos, unlicensed client assets, AI-slop decoration, fake screenshots or invented achievements.
- SERP and AI-result mockups MUST be labeled as *proposals*. Real search results and social cards require actual observed screenshots with query/date/locale/device and source provenance; apply `pat-visual-evidence-integrity`.

When a public content image is intended for Google Images, inspect how that
specific image is embedded on its landing page. Google can discover an
image through an `img` element’s `src`, including inside `picture`. A CSS
background alone can display identical pixels without providing that HTML
embedding. For responsive markup, record the fallback `img[src]` and the
browser’s selected `currentSrc` at the tested viewport. A successful image
request and a screenshot establish delivery and appearance in that browser.
Verify any claim of actual indexing separately. See `src-google-image-search-markup`.

The landing page itself MUST meet `std-ui-ux-quality-baseline`: responsive navigation, keyboard and WCAG accessibility, clear offer/next step, reliable forms/links when advertised, and a measured rather than imagined performance story.

## 6. Release safety, privacy and verifiability

- **No silent indexing unlock:** public launch approval MUST precede opening previously withheld routes. If the release gate is blocked by incomplete identity, legal notices, unsupported claims, nonfunctional contact, privacy/security work or client sign-off, retain the approved exclusion while completing independent safe tasks.
- **No sensitive publication:** check rendered metadata, sitemaps, robots, social tags and JSON-LD for unreleased customer names, personal data, private URLs, bearer links, demo payloads and staging hosts. SEO is never a reason to expose a resource that should require authorization.
- **No covert marketing instrumentation:** analytics, maps, embedded media, retargeting, marketing SDKs and cookie/consent flows require the repo/client's approved legal and privacy decision; discoverability does not require tracking.
- **No deceptive growth:** no fake reviews, backlinks, addresses, offices, pages, deadlines, rankings, AI answers, citations, client names, prices or product maturity. Do not purchase link schemes or promise first position.
- **Proof corresponds to release:** verify exact code/config/deployment revision, HTTP/HTML served on both the canonical and redirect host, asset responses, route inclusion/exclusion, Search Console where authorized, browser previews and actual rendered pages. Record `PASS` / `FAIL` / `NOT RUN` separately. CI alone does not prove Google indexed the site.
- **Evidence hierarchy:** separate `published` → `submitted/discovered` → `crawled` → `indexed` → `shown` → `clicked/contacted` → `qualified lead`; each transition needs its own source. For structured AI/answer metrics, distinguish `cited`, `clicked` and `converted`. Claiming "SEO complete" based on sitemap HTTP 200, a validated schema or an IndexNow 202 response is invalid. Minimize personal data in logs and only measure leads when the site's consent/privacy policy allows it.
- **Monitor after publishing:** track coverage, selected canonicals, search queries, branded disambiguation, user click-through, real conversions when lawfully measured, Core Web Vitals/performance and mobile UX. Sample checkpoints at 2/4/8 weeks are operational suggestions, not guaranteed indexing windows.

### External search onboarding is part of the public-site launch

For an authorized **indexable** public business/marketing release, the delivery owner MUST proactively surface an engine-and-listing onboarding checklist **before declaring discoverability complete**. Do not wait for the client to discover another search platform. Scope each item as `DONE`, `OWNER ACTION`, `BLOCKED`, `NOT RUN` or `NOT APPLICABLE`, with the responsible person and observed evidence. A technically deployed website can be called *deployed* while its search onboarding remains explicitly *pending*.

- **Google:** check the right Google Search Console property and owner access; confirm the sitemap is discoverable/submitted and inspect priority URLs where authorized. For eligible real local businesses, separately confirm ownership and factual accuracy of the Google Business Profile, including its current canonical website URL. A Maps profile is not proof that Search Console was configured, and vice versa.
- **Bing:** check Bing Webmaster Tools independently; when the authorized owner agrees, offer the supported import from an existing verified Google Search Console property, including its sitemaps, or use an approved separate verification. Check that Bing has accepted the sitemap and provide the owner a usable diagnostic handoff. A Bing Webmaster property is **not** a Bing Places for Business listing.
- **Local listings:** for genuinely eligible location/service-area businesses, identify the owner and check Google Business Profile and Bing Places for Business separately. Confirm published business name, website URL, service area, contact and hours against client-approved facts. Correct outdated domain references in owner-controlled listings and request third-party corrections where appropriate; never invent addresses, duplicate listings, fake reviews or imply control over directories we cannot edit.
- **IndexNow:** assess it for every public search launch or commercial SEO/AEO/GEO engagement. Record `NOT APPLICABLE` when ineligible and `BLOCKED` or `OWNER ACTION` when availability, authorization or the no-additional-cost requirement is unmet. For an eligible, approved public site with a viable integration, deliver **one** automated post-publication notifier, preferring a capable existing hosting/CMS integration. Cache-driven hints are not a release diff or a reason to send the same URLs twice.
  - Derive changed, added and removed URLs from the canonical sitemap and published change set. Verify the key over HTTPS on the actual canonical host and confirm that host **serves the intended release**. A READY build, branch push, Preview or DNS change is not proof. Use existing/included capacity; no paid cron or new charges for the notifier.
  - Exclude non-indexable pages, technical assets, private/auth/CRM, API, demo, Preview and third-party URLs. Skip unchanged URLs except a **single, explicit initial enrollment** when warranted. Test negative cases; preserve access controls and the approved indexability scope.
  - Record the automatic run and actual outcome: HTTP 200 is receipt, HTTP 202 is pending key validation. Neither proves processing in Bing Webmaster Tools, crawl, indexing, ranking or AI citation. It does not replace Google Search Console. See `pb-public-web-discoverability-launch` for the procedure and `pb-search-visibility-service-operations` for commercial checkpoints.
- **Other ecosystems:** evaluate additional map/search/business directories only when material to the client's real audience and supported by current primary documentation; do not create accounts or marketing instrumentation just to check a box.

External account creation, OAuth consent, DNS/registrar ownership transfer and business-profile claiming may require a client/owner action. The engineer or agent MUST identify these tasks and their exact purpose **early**, execute authorized technical steps where access exists, and explicitly hand off any owner-only task instead of silently marking the project finished. Never repurpose someone else's credentials or move ownership without permission. Capture real submission/import, inspection, listing and notification outcomes independently from ranking/indexation.

Use `pb-public-web-discoverability-launch` for the operational matrix and follow-up. This cross-engine baseline does not authorize changing a demo's `noindex` policy, creating local listings for nonlocal online businesses, or publishing a client's site without its approved release gate.

When browsers, domains, client approval or Search Console are inaccessible, disclose the blocker and keep claims limited to what was observed.

## 7. Adoption across the portfolio

| Consumer | Apply | Keep local |
| --- | --- | --- |
| MelodIQ Systems corporate | Entity clarity, branded SERP, internal linking, OG/favicon, launch SEO gate | Exact public/legal identity, CONTACT_MODE, approved brand pack, source repo's SEO-01 decision |
| Ops OS / Dental OS / Church OS | Public solution/sector landing discoverable by real problem and service; app/dashboard excluded | Release maturity, product claims, tenant routing, auth boundary, visual identity of each vertical |
| Client/lead website | Real customer entity, real services/location, explicit domain/indexability handoff, lead-contact conversion | Customer brand, consent, photos/reviews, service area, ownership of DNS/Search Console, copy and legal facts |

**Migration note:** Existing repositories are not authorized for automated SEO reconfiguration by publication of this Standard. First classify routes and original launch decisions; then adopt via `pb-public-web-discoverability-launch` as a scoped change. A deliberately `noindex` project remains so until its release owner explicitly approves opening it.

## 8. Agent Discoverability

Apply this contract when creating, auditing or materially changing an
intentionally public surface. Start with the route classification in §1.
An alternate representation is another publication boundary, not new access.

| Surface | Default | Exception or limit |
| --- | --- | --- |
| Public commercial site | Useful HTTP Link relations and negotiated Markdown for eligible content pages | Document a scoped safety, fidelity, cost or platform exception; keep ordinary HTML |
| Public documentation | Advertise real documentation and offer its maintained Markdown representation | Reuse the existing content pipeline instead of introducing another copy |
| Private CRM, admin, tenant API, gated demo | Do not advertise or convert restricted content as public Markdown | Preserve authorization and exclusion under every Accept value |
| Published API or agent service | Advertise maintained documentation; use a real RFC 9727 catalog and/or DNS-AID only where applicable | An internal endpoint, brochure or content index is not a public API or agent registry |

**HTTP Link.** Use RFC 8288 syntax and IANA relation semantics. For example,
`describedby` may identify a genuine site/content description, and `alternate`
with `type="text/markdown"` may identify the same negotiated document. Verify the
actual targets and deduplicate values without discarding existing canonical or
preload links. `api-catalog`, `service-doc` and `service-desc` require the real
resources they imply. An optional `/llms.txt` should have a maintained source,
valid public links and useful content; it is not an SEO ranking prerequisite.

**Markdown.** Negotiate `Accept: text/markdown` using RFC 9110 media ranges,
specificity and quality weights; preserve HTML by default for missing/wildcard
requests. Use `text/markdown; charset=utf-8` and merge `Vary: Accept` on all
variants, retaining framework variation and security/indexability headers. Verify
GET and HEAD, existing redirects/statuses, conditional/cache behavior and
alternating real HTML and Markdown requests. Generate the representation from
the same approved public source or rendered content. Keep meaningful headings,
text and links; omit scripts, UI chrome, serialized state and private or
personalized data. Do not perform network conversion of arbitrary request URLs.
Only emit `x-markdown-tokens` when a defined tokenizer actually measured it.

**Implementation and caching.** Prefer precomputed public representations for
static content; on Vercel or another origin, use an allowlisted route adapter and
verify the built output plus the deployed cache key. On an authorized Cloudflare
zone the managed transform is an alternative, not a prerequisite. Choose one
conversion owner. Test a provider transition before enabling another transform.
If variant separation is not proven, disable shared caching for the affected
variant or keep the capability disabled until the issue is resolved. Never
broaden private routing or change crawl, AI training or consent policy to pass
an agent-readiness scan.

**HTTP response compression.** When reviewing content coding, compare the request's
`Accept-Encoding` with the response's `Content-Encoding` and verify that decoding
yields the intended representation. Sample a supported coding (for example, `gzip`
or `br`) and an uncoded response (`identity`) when each is acceptable under the
route's policy. If a reusable response varies by accepted coding, check variant
selection on cache reuse and `Vary: Accept-Encoding` where applicable, preserving
other negotiation fields. For a fixed representation or a `no-store` response,
record the applicable cache behavior. Measure encoded transfer bytes separately
from CPU cost and end-to-end latency. Keep samples within authorized access and
data-handling limits.

**DNS-AID.** Treat `draft-mozleywilliams-dawn-dnsaid-00` as a changing Internet-Draft,
not an RFC; SVCB transport is specified by RFC 9460. Publish only for an approved,
real public agent service or registry. Confirm the latest draft and registered or
experimental parameter semantics. For an organizational `_index._agents` entry,
verify the intended index protocol, endpoint and TLS, positive ServiceMode
priority (use the lowest priority for the preferred service), target hostname,
and only parameters that describe what the target actually supports. Verify the
parent delegation, authoritative answer and recursive visibility independently
of a provider dashboard, then fetch the real public service/index. Record
`NOT APPLICABLE` when no service exists or `NOT ACTIVE` when an undelegated zone
contains the record. DNS write/registrar authority is separate from HTTP release.

## Verification / Definition of Done

For a **site being made indexable**, the relevant release record MUST evidence:

1. Authorized release/indexability scope; no blocked legal/client/availability gate silently bypassed.
2. Intended public routes and private/demo exclusions correct under rendered HTML, HTTP headers, robots, canonical and sitemap.
3. Titles/descriptions/primary content consistent and useful, no false brand or entity facts, safe verified schema (when implemented).
4. Correct site favicon/brand assets, OG links/rendering, destination usability/mobile/a11y/performance review proportionate to scope.
5. Build and deployment provenance + post-release smoke, Search Console submission/diagnosis if access exists, unresolved gates marked `NOT RUN`.
6. Explicit distinction between *eligible to be indexed* and *actually indexed/displayed by the search engine*.
7. Applicable Agent Discoverability coverage or justified exclusions (§8);
   verify negotiated variants and private negatives on the exact hosted revision.
8. The external search onboarding matrix above: Google and Bing site tools, eligible business listings, IndexNow applicability and outdated official URLs, with owner-only actions and actual outcomes distinguished from technical release.

Never mark ranking, featured SERP appearance, AI Overview wording or knowledge-panel inclusion as a technical acceptance guarantee.

## External evidence

Source IDs are registered centrally in `machine-readable/sources.yaml`. Technical behavior is drawn from the official Google Search Central guidance (SEO fundamentals, noindex, sitemap, site names, favicon and Organization schema) and the original Open Graph protocol. Authority does not bypass per-client applicability and external search engines may change presentation rules.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "public-locale-alternate-route-evidence",
      "type": "verification",
      "force": "must",
      "text": "For the scoped maintained locale routes, record their fully qualified final URLs, languages, HTTP status, and declared canonical targets. Inspect the site's chosen emitted hreflang source in the HTML head, HTTP Link response header, or XML sitemap. Check self-references and reciprocal links for each advertised pair. Google ignores unreturned pairs and can still process reciprocal subsets. Use a same-language canonical where available and document any substitute. Treat x-default as optional. Mark unobserved checks NOT RUN and keep the approved exposure policy.",
      "source": "std-public-web-discoverability-baseline",
      "covers": [
        "locale-alternate-integrity"
      ],
      "activate_when": [
        "archetype:public-locale-alternate-review"
      ],
      "phase": [
        "planning",
        "verification"
      ],
      "priority": 92
    },
    {
      "id": "public-search-onboarding-handoff",
      "type": "constraint",
      "force": "must",
      "text": "For approved public launches, check Google Search Console, Bing Webmaster Tools and eligible local listings. Always assess IndexNow; activate only when eligible, authorized and available without added cost. Verify the canonical live release, changed-only delivery and receipt separately from key validation, crawl and indexing. Preserve private and Preview exclusions.",
      "source": "std-public-web-discoverability-baseline",
      "covers": ["search-exposure", "commercial-truth"],
      "activate_when": ["archetype:public-discoverability-change", "archetype:public-client-website"],
      "phase": ["planning", "verification"],
      "priority": 93
    },
    {
      "id": "public-discoverability-truth-and-exposure",
      "type": "constraint",
      "force": "must",
      "text": "Apply std-public-web-discoverability-baseline and pb-public-web-discoverability-launch. Preserve approved noindex/private/demo gates; robots is not access control. Verify routes, canonicals, visible truth and rendered evidence. For Google AI supporting links, verify indexing and snippet eligibility under the owner's preview policy. On eligible public content, default to real Link relations and negotiated Markdown from one source. DNS-AID is conditional on a real public agent service and authorized DNS. Eligibility is not indexing or AI citation.",
      "source": "std-public-web-discoverability-baseline",
      "covers": ["search-exposure", "commercial-truth"],
      "activate_when": ["archetype:public-discoverability-change", "archetype:public-client-website"],
      "phase": ["planning", "implementation", "verification"],
      "priority": 92
    },
    {
      "id": "http-response-coding-evidence",
      "type": "verification",
      "force": "must",
      "text": "For the scoped HTTP response, record the request Accept-Encoding, the observed Content-Encoding and whether decoding yields the intended body. Compare a supported coding and identity when acceptable. If a reusable response varies by coding, verify cache reuse across variants and Vary: Accept-Encoding where applicable. Record encoded transfer bytes separately from measured CPU cost or latency. Keep missing observations unverified and use only authorized samples.",
      "source": "std-public-web-discoverability-baseline",
      "covers": [],
      "activate_when": [
        "archetype:http-response-coding-review"
      ],
      "phase": [
        "planning",
        "verification"
      ],
      "priority": 90
    },
    {
      "id": "public-agent-discovery-http-evidence",
      "type": "verification",
      "force": "must",
      "text": "For applicable public discovery, verify the exact hosted HTML/Markdown Accept and HEAD matrix, Vary/cache, real Link destinations and private negative cases. Record exemptions and DNS-AID authoritative/service evidence separately. Use the launch playbook's reusable HTTP probe.",
      "source": "std-public-web-discoverability-baseline",
      "covers": ["search-exposure"],
      "activate_when": ["archetype:public-discoverability-change", "archetype:public-client-website"],
      "phase": ["verification"],
      "priority": 91
    }
  ]
}
```
