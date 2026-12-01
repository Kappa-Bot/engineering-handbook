---
id: pat-api-contract-evolution
kind: pattern
status: active
owner: engineering
version: "0.64"
applies_to:
  - http-apis
  - external-integrations
  - multi-consumer-interfaces
sources:
  - src-node-24141-http-headers-distinct-receivers
  - src-dotnet-10-unix-seconds-negative-fraction
  - src-ecma262-splice-delete-count-presence
  - src-python-312-zip-longest-padding-identity
  - src-dotnet-10-binarywriter-string-length-prefix
  - src-python-312-struct-iter-unpack-record-size
  - src-dotnet-10-base64-try-decode-destination
  - src-python-312-inspect-signature-wrapped
  - src-python-312-functools-wraps
  - src-whatwg-url-search-params-delete-value
  - src-cpython-3122-static-handler-ims
  - src-python-312-memoryview-cast
  - src-microsoft-powershell-validateset-ignorecase
  - src-node-2414-remove-listener-during-emit
  - src-openapi-spec
  - src-sqlite-row-values
  - src-json-schema-2020-12-enum
  - src-json-schema-draft07-default
  - src-ajv-v6-default-assignment
  - src-typescript-narrowing-exhaustive-unions
  - src-rfc-9110
  - src-whatwg-default-stream-writer-release-lock
  - src-node-2414-filehandle-readv-position
  - src-node-2414-writable-cork
  - src-node-2414-writable-uncork
  - src-node-24-http-trailers-distinct
  - src-rfc-9457
  - src-rfc-9530
  - src-rfc-6266-content-disposition
  - src-rfc-8187-extended-field-parameters
  - src-rfc-8259-networked-json
  - src-python-312-json-parse-float
  - src-python-312-decimal-localcontext
  - src-python-312-decimal-contextvar
  - src-python-312-contextvars-copy
  - src-python-312-decimal-quantize
  - src-microsoft-powershell-convertfrom-json-datekind
  - src-microsoft-powershell-json-case-sensitive-keys
  - src-microsoft-powershell-string-comparison-operators
  - src-dotnet-stringcomparer-ordinal
  - src-microsoft-powershell-convertfrom-json-array-output
  - src-microsoft-windows-powershell-convertfrom-json-51
  - src-microsoft-powershell-convertto-json-depth
  - src-ecma262-json-reviver-property-presence
  - src-ecma262-groupby-key-coercion
  - src-ecma262-array-fromasync-consumer
  - src-microsoft-windows-powershell-convertto-json-depth
  - src-dotnet-10-dateonly-addmonths
  - src-powershell-51-split-maximum
  - src-powershell-76-split-maximum
  - src-rfc-4180-csv-records
  - src-python-312-csv-null-quoting
  - src-python-312-text-io-resume-position
  - src-python-utf8-signature-codec
  - src-rfc-7396-json-merge-patch
  - src-ndjson-specification
  - src-whatwg-textdecoderstream
  - src-whatwg-fetch-body-json
  - src-whatwg-fetch-response-abort
  - src-whatwg-dom-abort-signals
  - src-dotnet-10-httpcompletionoption-timeout
  - src-dotnet-10-httpcontent-body-cancellation
  - src-whatwg-fetch-content-coding
  - src-whatwg-html-form-submission
  - src-whatwg-html-form-entry-list
  - src-whatwg-html-inert-subtrees
  - src-whatwg-html-server-sent-events
  - src-aws-ecs-idempotency
  - src-whatwg-url-search-params
last_verified: 2026-11-30
review_due: 2027-02-15
---

# API Contract and Evolution

## Intent

Make interfaces explicit when independent consumers or external integrations make accidental breaking change expensive.

## When a formal contract is valuable

Use an explicit API contract when one or more apply:

- external/customer integration;
- independently deployed client/server;
- multiple consumers maintained separately;
- generated clients/documentation provide real value;
- compatibility/deprecation needs durable governance.

Do not create an OpenAPI document for every trivial server route merely to satisfy documentation ceremony.

## Contract content

A meaningful contract SHOULD cover, as applicable:

- endpoint/operation and methods;
- request/response schemas;
- authentication/authorization expectations;
- errors/status semantics;
- pagination/filtering;
- idempotency/retry behavior;
- rate/usage constraints;
- version/deprecation behavior.

OpenAPI is the preferred standard description format when formalizing HTTP API contracts unless repo/context provides a stronger reason otherwise.

## Evolution

Prefer additive compatible changes when reasonable.

Before adding a value to a closed response enum, verify behavior in existing
independently deployed consumers that depend on that set. A strict decoder
can reject the new value. A consumer that handles every old case may need
another case when compiling against the expanded contract. Exercise the new
response value with representative supported consumers and check any
documented unknown-value behavior. Record producer schema and consumer
compatibility as separate observations. See
`src-json-schema-2020-12-enum` and
`src-typescript-narrowing-exhaustive-unions`.

Breaking changes require a deliberate migration/version/deprecation strategy proportional to the number and independence of consumers.

Do not keep obsolete compatibility forever without evidence; define retirement conditions.

## Source of truth

Choose whether the contract is:

- design-first/canonical specification;
- generated from implementation;
- generated from typed schemas.

Whichever model is selected, avoid two independently maintained “canonical” contracts that can drift.

## Verification

When a Node HTTP receiver treats repeated header entries as distinct values, compare headersDistinct, the combined string seen in headers and the ordered wire pairs available from rawHeaders. Include a repeated value containing a comma, a single-entry control and the ordinary response body. See `src-node-24141-http-headers-distinct-receivers`.

When a managed contract serializes Unix seconds, exercise the actual DateTimeOffset.ToUnixTimeSeconds receiver on both sides of the epoch. A fractional value before the epoch can produce an earlier second than truncating the signed elapsed duration. Compare the signed wire integers and one equivalent instant with a different offset. See `src-dotnet-10-unix-seconds-negative-fraction`.

When an existing splice wrapper forwards an optional delete count, verify how the argument is supplied. Omitting deleteCount after a start can remove the suffix. An explicitly supplied undefined produces a zero delete count. Read the removed values and the actual resulting array under both supported calls. See `src-ecma262-splice-delete-count-presence`.

When an existing Python contract aligns uneven ordered feeds with itertools.zip_longest, verify which values were delivered by each feed and which mark missing entries. Use a distinct fill marker when None is a valid delivered value. Exercise an uneven pair and verify the actual emitted tuple sequence. See `src-python-312-zip-longest-padding-identity`.

For a .NET binary format that uses `BinaryWriter.Write(string)`, verify the
encoded byte length and its length prefix with the encoding selected by the
writer. Include a multibyte character and a length that changes the prefix
width. Read the field back with `BinaryReader.ReadString` and verify the next
field to catch an alignment error.
See `src-dotnet-10-binarywriter-string-length-prefix`.

When a .NET conversion writes into a buffer owned by the caller, check what the consumer can use after failure. `Convert.TryFromBase64String()` can leave an incomplete conversion in the destination when it returns false. If the receiver requires valid decoded bytes, verify that it accepts bytes only after a successful conversion and uses the reported written length. See `src-dotnet-10-base64-try-decode-destination`.

Where breakage would be harmful, use schema/contract tests, generated-client checks or consumer integration tests to detect drift.

For an existing JSON Merge Patch contract (`application/merge-patch+json`),
start with a known representation and compare the whole decoded result.
In a recursive object patch, check that omitted nested members keep their
prior values and that a member set to JSON `null` is removed. Check that a
supplied array replaces the entire prior array. If the contract accepts
non-object patch documents, verify whole-target replacement, including
literal top-level JSON `null` where allowed. See `src-rfc-7396-json-merge-patch`
§§2 and 4.

When an existing API schema declares a JSON Schema `default` annotation,
record the validation verdict and the object before and after validation.
Exercise an omitted optional property, explicit `null` where allowed, a
supplied value and a missing required property. If the existing pipeline
assigns defaults, verify which fields it fills and at which step. Inspect
changes to the input even when validation rejects it. See
`src-json-schema-draft07-default` §10.2 and
`src-ajv-v6-default-assignment` for an implementation example.

If an operation accepts an idempotency key, identify its scope and which request parameters define equivalent intent. Use contract fixtures to show that an equivalent retry after completion, while the key is valid, produces no additional intended effect. Record what the caller observes and what takes effect when it reuses the key with materially different parameters. Where applicable, cover a retry while the original operation is still in progress and a late retry after the key expires. Mark any outcome the contract leaves unspecified. [HTTP method semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) and [Amazon ECS API example](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ECS_Idempotency.html).

For a filtered API that promises stable keyset pagination, include eligible
rows with equal leading sort values across a page boundary and rows the
filter excludes. On one fixed snapshot, follow the returned cursors to the
end. Compare the concatenated row identities, their order and their count
with an unpaged reference using the same filter and complete ordering.
Check that traversal resumes after the last row according to the
contract's tie-breaker. If the API promises consistency when data changes
between requests, verify that promise separately. See `src-sqlite-row-values`.

If an existing API uses `application/problem+json`, verify that the producer's
optional `status` matches its HTTP response. Record the observed HTTP status,
the advisory body value and the capture point when they differ. Generic HTTP
handling follows the observed status. Use the resolved `type` URI and documented
extensions for machine decisions. Treat `title` and occurrence-specific `detail`
as human-readable text that can be localized. Check safe user-facing recovery
copy and keep implementation diagnostics in authorized internal logs.
See `src-rfc-9457` §§3.1.1–3.2 and 5.

For an existing API that accepts ordered repeated values for a query name,
check the actual request target and the values the intended consumer reads.
Use distinct values and a repeated identical value to verify order and count.
If the contract distinguishes a blank value from an absent parameter, check
both. A scalar lookup exposes only one occurrence in `URLSearchParams`.
Verify the full list when a client or receiver projects tuples into an
object with one property per name. See `src-whatwg-url-search-params`.

When an existing `WritableStream` hands off its writer with `releaseLock()`,
hold an in-flight write at the sink while `ready` and `closed` are pending.
Check that those two promises reject with `TypeError` on release. Observe
the write promise separately because the write can still complete. Acquire a
new writer and queue another chunk before unblocking the first. Verify both
write results, the order the sink receives the chunks, and closure through
the new writer. See `src-whatwg-default-stream-writer-release-lock` and the
[writer release algorithm](https://streams.spec.whatwg.org/#writable-stream-default-writer-release).

When an existing Node.js consumer uses `FileHandle.readv()`, exercise an
explicit file position between reads that use the handle's current
position. An explicit position leaves the current position unchanged.
Read the exact delivered bytes and check `bytesRead` before consuming the
buffers. At EOF or on a short read, the buffers can have room beyond the
bytes just read. Include a short read with recognizable tail values.
See `src-node-2414-filehandle-readv-position`.

When a Node.js write path nests `cork()`, record which chunks the sink
actually receives. Check an intermediate `uncork()`, the final matching
`uncork()` and a separate `end()` while buffering is still active. Include
an optional final chunk if the producer uses one. A sink with `_writev()`
can receive a batch. A sink with only `_write()` can receive individual
calls. Hold the destination acknowledgement to verify the exact delivered
order, callbacks and terminal `finish`. See `src-node-2414-writable-cork` and
`src-node-2414-writable-uncork`.

When an existing Node.js HTTP contract preserves separate trailer field
values, check the receiver after the message ends. A single value with a
comma and multiple field lines can have the same joined value in
`IncomingMessage.trailers`. Compare the arrays from `trailersDistinct`
with the intended fields and include a singleton control. First read
`trailersDistinct` at `end`. An early read in the tested Node release can
leave the later distinct result empty even when the raw trailers arrive.
See `src-node-24-http-trailers-distinct`.

For an existing server-side HTTP response reader that handles multiple
`Set-Cookie` field lines, compare the separate response lines with the
values the consumer exposes. Check their count, values and order, with
absent and single-line controls. Include a valid `Expires` date containing
a comma so the test can distinguish field lines from comma-delimited text.
See `src-rfc-9110` §5.3.

When an existing HTTP contract redirects a `POST`, record the initial status
and `Location`. Check whether the supported client follows the redirect
and, if so, which method and body reach the target. A `303 See Other`
permits a retrieval request, such as a `GET` without the original form
body. A client that automatically follows a `307 Temporary Redirect` must
retain `POST`. Use a synthetic form value to check the body the contract
promises. Verify any claimed durable effect separately. See `src-rfc-9110`
sections 15.4.4 and 15.4.8.

For an existing HTTP contract that returns `405 (Method Not Allowed)`, record
the request method, target resource, response status and `Allow` together.
Compare the advertised methods with the current contract for that resource.
A present but empty `Allow` advertises no supported methods. An absent
`Allow` fails the `405` response contract. Where the same method is supported
on another fixture resource, record that result separately. Verify caller
authorization separately with approved fixtures. See `src-rfc-9110` §§10.2.1
and 15.5.6.

For an endpoint that already uses `Content-Digest` or `Repr-Digest`, verify
each field that is present. Record the algorithm and the selected
representation, including its content coding. For a `206 (Partial Content)`
response carrying one byte range, compare `Content-Digest` with a digest of
the returned range bytes and `Repr-Digest` with a digest of the complete
selected representation data. If only the range and advertised fields are
available, mark the whole-representation check unverified. Verify sender
identity or artifact provenance separately when either is claimed.
See `src-rfc-9530` §§2–3 and Appendix B.3.

For an existing range consumer that automatically decodes content, test
which bytes it exposes from a coded partial response. Check the actual
body read as well as the `206` status. A reader can return a decoded
fragment or fail while reading the body. Compare `Content-Digest` with the
coded bytes of each returned range. Verify `Repr-Digest` after assembling
the complete selected coded representation. Verify any separately
promised decoded bytes with a complete control. See `src-rfc-9530`
Appendix B.3, `src-rfc-9110` §14.1.2 and `src-whatwg-fetch-content-coding`.

When an endpoint already returns a `206 (Partial Content)` response with
`multipart/byteranges`, verify the boundary parameter and confirm that
`Content-Range` appears in each part and is absent from the HTTP header
section. With a known selected representation, compare each part's bytes
with its declared inclusive offsets, even when the parts arrive in a
different order from the requested ranges. See `src-rfc-9110` §§14.1.2,
14.4 and 15.3.7.2.

For an existing download that resumes with `If-Range`, keep the saved
prefix and validator tied to the same representation. Exercise a matching
validator and a changed representation with the same total length. For
the `206` path, verify the returned range and the assembled bytes against
the expected full representation. For a stale validator that yields a full
`200`, verify that the consumer uses the full new response as the completed
representation. Check any final digest or length that the contract promises.
See `src-rfc-9110` §13.1.5.

For an endpoint that already advertises a localized attachment name, verify
the delivered `Content-Disposition` field and the name suggested by the
supported client. When the contract uses `filename*`, verify its UTF-8
extended value. Check any promised `filename` fallback with the relevant
client or report that path as unverified. RFC 6266 prefers a valid
`filename*` for recipients that support both parameters. Treat the name as
advisory and check the completed content and media type independently.
See `src-rfc-6266-content-disposition` §§4.3 and 5 and
`src-rfc-8187-extended-field-parameters` §3.2.

For an existing form endpoint that accepts repeated entries under one field
name, compare the selected values, serialized form data and decoded receiver
values for the encoding in use, such as URL-encoded or multipart. Include
distinct values and a repeated equal value when the contract permits it.
Verify each entry and any order the application promises. Inspect the entries
before converting them to a map with one value per key, which can collapse
legitimate selections. See `src-whatwg-html-form-submission` §§4.10.22.4 and
4.10.22.6–8.

When an existing form makes an inactive section `inert`, check the actual
focus path and the request the form submits. A named, enabled field in
that section can retain a value and contribute it to the form even while
keyboard navigation skips the field. Compare with the enabled interactive
state and the flow's omission path, such as a disabled field. Observe what
the receiver gets and how it interprets a present or omitted value. See
`src-whatwg-html-inert-subtrees` §6.3 and `src-whatwg-html-form-entry-list`
§4.10.22.4.

When an existing URL-encoded form contract depends on textarea line breaks,
compare each supported submission path at the receiver. In the tested
soft-wrapped textarea, the DOM value and the FormData entry held LF. Native
form submission normalizes line breaks to CRLF when creating name-value
pairs. Sending URLSearchParams directly from those entries can retain LF.
Verify the actual body and decoded text for each supported path, with
single-line and empty controls. See `src-whatwg-html-form-entry-list`
§4.10.22.6 and `src-whatwg-url-search-params` §§5.2 and 6.2.

When an existing Python text reader exposes a resume position, capture
`tell()` after reading a known prefix and use that value with `seek()`
on the same text stream. Verify the actual remaining text. The position
is an opaque value that can retain decoding or newline state. If the
consumer also needs a binary offset, verify the raw position and bytes
separately. Include a control where the numbers coincide and a fixture
with decoder or newline state that separates them. See
`src-python-312-text-io-resume-position`.

When an existing API delivers interoperable JSON, verify UTF-8 and check the
start of the JSON bytes after any HTTP content decoding and before text parsing.
Networked JSON senders omit the leading byte order mark under RFC 8259 §8.1.
A tolerant consumer can accept a leading mark, so record the byte check
alongside the parsed result. This check concerns the start of the network
body. See `src-rfc-8259-networked-json` §8.1.

When an existing UTF-8 CSV contract accepts a leading byte-order mark as
optional, compare the decoded header and named field lookups on both
accepted forms. A reader that leaves `U+FEFF` on the first field name can
keep the expected record count while a required key is missing. If the
contract permits `U+FEFF` within a data value, verify that the reader
preserves it. See `src-rfc-4180-csv-records` §3 and
`src-python-utf8-signature-codec` for Python's optional-signature decoding.

When a CSV contract distinguishes null from an empty string, export both
in the same named column alongside a nonempty control. Compare the encoded
fields, then check the value and type each supported reader returns for
each record. Python's default CSV writer can serialize `None` and `""`
identically. With `QUOTE_NOTNULL`, Python 3.12 can write an unquoted empty
field for null and a quoted empty string while its reader returns `""` for both.
Verify that the consumer recovers the distinction the contract promises.
See `src-python-312-csv-null-quoting`.

When an endpoint promises a JSON media type and its client uses Fetch,
compare the received `Content-Type` with the types allowed for that
operation, including any agreed `+json` type. Check the result of calling
`response.json()` separately. Try the same valid JSON bytes with the
expected type and with `text/plain`, then try invalid JSON bytes with the
expected type. Record the header and the decoded value or parse error in
each case. See `src-whatwg-fetch-body-json` §5.3 and
`src-rfc-8259-networked-json` §11.

When an existing JSON contract promises exact integers, check the wire
value and how each supported consumer decodes it. Test adjacent integers
around the supported range boundary. A consumer using IEEE 754 binary64
numbers can decode distinct large integers to the same value. Keep the
verified numeric range with the consumer evidence. If the contract already
allows a separate exact representation, exercise that path too. See
`src-rfc-8259-networked-json` section 6.

When a JSON field promises a decimal result at a fixed scale, test values
at a rounding boundary and just to either side. Record the numeric token,
the type and value the consumer decodes, and the result it delivers at the
agreed precision, scale and rounding mode. For example, at two decimal
places with ties to even, the decimal token `2.675` rounds to `2.68`.
Python's default JSON decoder produces a binary float whose exact value
rounds to `2.67` under the same rule. Compare that path with
`parse_float=Decimal` and `quantize` on the same input when verifying a
Python consumer. See `src-python-312-json-parse-float` and
`src-python-312-decimal-quantize`.

When an existing decimal contract aggregates multiple components, exercise
the specified rounding stage as well as its scale and mode. Use exact
inputs at and around a midpoint, including a negative adjustment where
supported. Compare rounding individual components before summation with
rounding the exact aggregate. These can produce different totals under the
same mode. Verify the delivered components and total against the existing
contract, including any requirement that the total equal the sum of the
delivered components. See `src-python-312-decimal-quantize`.

When an existing Python async calculation changes decimal settings, verify
ownership of the `decimal.Context` and the value each caller receives. On a
contextvars-enabled build, a task can inherit a reference to an already
bound mutable context. Changing its precision or flags can then affect a
sibling. Compare overlapping tasks with independent `localcontext()` blocks.
Read the delivered value and flags, and verify restoration at block exit.
See `src-python-312-decimal-localcontext`, `src-python-312-decimal-contextvar`
and `src-python-312-contextvars-copy`.

When a PowerShell consumer uses a negative maximum with `-split`, verify
the actual fields on each supported edition. PowerShell 7 supports
counting the available substrings from the right with a negative limit.
Check the legacy host separately if it is supported. Exercise a positive
limit and unlimited split with the same input. Include repeated or
trailing delimiters where the resulting empty strings matter.
See `src-powershell-51-split-maximum` and
`src-powershell-76-split-maximum`.

When a PowerShell consumer must keep the exact text of a JSON timestamp,
test two spellings of the same instant, such as `Z` and an equivalent
numeric offset. Record the PowerShell version and the type returned by
`ConvertFrom-Json`. For string values, compare the characters ordinally
with the expected decoded strings. Where supported (PowerShell 7.5 and
later), compare the consumer’s conversion with `-DateKind String` on the
same input. If the contract also covers the spelling of JSON escapes,
check the original bytes separately. See
`src-microsoft-powershell-convertfrom-json-datekind` and
`src-rfc-8259-networked-json` §7.

When a PowerShell consumer must preserve distinct JSON member names such
as `Label` and `label`, give each a different value and check which value
the consumer delivers for each exact name. Default `ConvertFrom-Json`
rejected that pair on Windows PowerShell 5.1.26100.10068 and PowerShell
7.6.9. On a host with `-AsHashtable`, compare `$map['Label']` and
`$map['label']` after conversion. Windows PowerShell 5.1 lacks this
switch. If the workflow uses a different decoder there, verify both
values through that path. See `src-microsoft-powershell-json-case-sensitive-keys`
and `src-microsoft-windows-powershell-convertfrom-json-51`.

When a PowerShell lookup must match identifiers by their exact UTF-16 code
units, assign distinct record values to precomposed and decomposed spellings
of the same character. Record the code units and the values each lookup
returns. In the tested Windows PowerShell 5.1 and PowerShell 7.6 hosts,
`-ceq` and `-ccontains` matched the two spellings. Compare the same inputs
with `[StringComparer]::Ordinal` and verify that each spelling selects its
own record. Include an identical key and an absent key as controls. See
`src-microsoft-powershell-string-comparison-operators` and
`src-dotnet-stringcomparer-ordinal`.

When a PowerShell consumer must return a JSON array, send arrays of zero,
one and several distinct records through its actual pipeline. Parse the
emitted text and verify the root type, record count and order. Record when
the pipeline emits no text. Where available, compare the same input using
`ConvertFrom-Json -NoEnumerate`. Windows PowerShell 5.1 lacks this switch.
On the tested 5.1.26100.10068 build, piping the decoded arrays directly
to `ConvertTo-Json` produced objects with `value` and `Count` properties.
If the input must also be an array, check its parsed root before wrapping
records for output. A lone object can otherwise pass as a one-record array.
See `src-microsoft-powershell-convertfrom-json-array-output` and
`src-microsoft-windows-powershell-convertfrom-json-51`.

When a JavaScript receiver uses a `JSON.parse()` reviver and the contract
distinguishes absent from explicit null, verify both states after parsing.
Returning `undefined` can remove a property or leave an array index
unoccupied. A later array serialization can show `null` even when the
original slot was removed. Check expected keys and index presence at the
actual consumer. If an optional field is meant to be normalized away,
include ordinary fields and array slots that must still be present.
See `src-ecma262-json-reviver-property-presence` §25.5.2.4.

When an existing JavaScript response groups rows by a business key,
exercise the key types the contract distinguishes and verify which rows
the consumer receives in each group. `Object.groupBy()` converts callback
results to property keys, so `8`, `8n` and `"8"` share a group.
`Map.groupBy()` keeps those types distinct and groups object keys by
reference identity. Use an intentionally shared string as a control. If
groups cross a wire boundary, verify their keys and rows after decoding
the existing representation. See `src-ecma262-groupby-key-coercion`.

When an existing JavaScript response collects an async iterable with
`Array.fromAsync()`, hold one mapper result and verify that the next
input is pulled after it resolves. Check the final ordered array at the
consumer. If a mapper rejects and the iterator provides an asynchronous
`return()`, verify the completion of source cleanup and the caller's
rejection. Include a successful read to the end. See
`src-ecma262-array-fromasync-consumer`.

When a PowerShell producer promises nested JSON fields, serialize a record
that includes the deepest required fields. Parse the delivered text and
check their paths, types and values. `ConvertTo-Json` defaults to a depth
of 2 and can replace a nested object with a string while producing valid
JSON. Compare the result with an explicit `-Depth` sufficient for that
record, and check a shallow control. Capture warnings separately. PowerShell
7.6.9 warned about truncation in this test. Windows PowerShell 5.1.26100.10068
returned success without a warning.
See `src-microsoft-powershell-convertto-json-depth` and
`src-microsoft-windows-powershell-convertto-json-depth`.

When an existing API returns an ordered list of Gregorian date-only monthly
occurrences that preserve the original day when available and use the last
day in shorter months, verify the dates after the supported consumer decodes
them. Include a leap and non-leap February, the following month and a
mid-month control. With `DateOnly.AddMonths`, compare calculating each
occurrence from the original date with adding one month to the previous
occurrence. The latter can carry February's shorter day into March. Check
the full received sequence against the agreed recurrence rule. See
`src-dotnet-10-dateonly-addmonths`.

For a successful HTTP response whose contract distinguishes no content from
JSON content, verify the status and received body before invoking the parser.
An expected `204 (No Content)` response ends after the header section. A
response that promises JSON must carry a JSON value. An allowed literal `null`
is valid JSON, and zero bytes cannot supply that value. Check the decoded
value or lack of content at the supported consumer boundary. If the operation
also claims a durable effect, verify that effect separately. See `src-rfc-9110`
§§6.4.1 and 15.3.5 and `src-rfc-8259-networked-json` §§2–3.

When verifying an existing API's negotiated `HEAD` metadata, pair `HEAD`
with `GET` for the same target, representation state and negotiation inputs,
such as `Accept-Language` and `Accept-Encoding`. If `HEAD` sends a
`Content-Length` field, compare that value with the matched `GET` content's
octet count before decoding any content coding. Record an omitted optional
length separately from a mismatched value. Verify any claim that `HEAD`
sent no content at a capture point that can observe the response bytes.
See `src-rfc-9110` §§8.6 and 9.3.2.

For an existing server-sent event stream consumed through `EventSource`,
record the reconnect request's `Last-Event-ID` and the application result
separately. The header reports the browser's last event ID. A complete
`id`-only block can advance that ID without dispatching a message. In a
local test, compare consumers that receive the same event while only one
applies it. Verify the result claimed for each consumer at its application
boundary. If only the reconnect header was observed, report application
of the event as unverified. See `src-whatwg-html-server-sent-events`
§§9.2.4 and 9.2.6.

When an existing Fetch API consumer supports cancellation during a download,
use a fixture that sends the response headers and part of the promised body,
then holds the rest. Record the status and the bytes the consumer has read.
Abort while the next body read is pending and check its outcome. That read
can reject even though `fetch()` already fulfilled with a successful response.
Compare cancellation before the headers arrive with an ordinary read through
the end of the body. Verify any claimed server-side effect separately.
See `src-whatwg-fetch-response-abort`.

When an existing Fetch consumer combines cancellation sources with
`AbortSignal.any()`, test two already-aborted inputs with distinct reasons.
Reverse their list order while keeping their earlier abort sequence fixed.
The composed signal takes the reason of the first already-aborted entry in
the list. When composing live inputs, trigger them in both orders and verify
that the first abort sets the composed reason and the later abort leaves it
unchanged. Check the effective reason received by the consumer. See
`src-whatwg-dom-abort-signals`
([`AbortSignal.any()`](https://dom.spec.whatwg.org/#dom-abortsignal-any)).

For an existing .NET `HttpClient` consumer with a response deadline,
use a fixture that flushes headers and holds the body. With
`ResponseHeadersRead`, `HttpClient.Timeout` covers response acquisition
through the headers. With `ResponseContentRead`, the request also covers
reading the body before returning. Record the status separately from
completion of the consumer's body read. Verify any separate body timeout
or cancellation while the read is pending and check the exact bytes in a
complete control. Verify any promised server-side outcome separately.
See `src-dotnet-10-httpcompletionoption-timeout` and
`src-dotnet-10-httpcontent-body-cancellation`.

When an existing Fetch consumer verifies the bytes of a coded response,
read the body to completion in that client. Record `Content-Encoding`,
`Content-Length`, and the number of decoded bytes the reader received.
The header can describe the encoded content while Fetch exposes decoded
bytes. Use the same content without coding as a control. If the contract
promises the encoded bytes, verify them at a capture point that observes
the encoded body. Check the bytes or digest at the representation the
contract promises. See `src-whatwg-fetch-content-coding` §4.7 and
`src-rfc-9110` §§8.4 and 8.6.

When an existing streaming HTTP API uses an optional receipt field defined
for trailers, record any initial `Trailer` declaration. Read the response
to its end with the supported client, then check which trailer fields and
values the client exposes. In a fixture, keep the declaration and content
the same while sending the optional field in one response and omitting
it in another. If the client cannot expose trailers, report receipt of
the field as unverified. Verify any claimed application outcome separately.
See `src-rfc-9110` sections 6.5 and 6.6.2.

For an existing UTF-8 NDJSON API output read incrementally, split a synthetic
fixture inside a multibyte character, across a record and between the CR and
LF bytes of a delimiter. Exercise both LF and CRLF and compare the decoded
field values, record order and count with a whole-buffer reference. Check the
consumer's result when input ends inside a record or without its required final
newline. Report any complete prefix separately from the terminal condition.
Verify any claimed application completion separately. See
`src-ndjson-specification` §§3.1–3.2 and `src-whatwg-textdecoderstream` §7.5.

A syntactically valid OpenAPI document does not prove implementation behavior unless the implementation is also checked against it.

When an existing Node.js `EventEmitter` removes a listener during an
emission, record which listeners actually run in that emission and in the
next one. The active emission retains the listeners registered when it began.
Exercise removal before emission as a separate control. If a listener emits again before returning, check that nested
call's delivery separately using the registrations present at its start.
Where a consumer promises immediate cancellation, verify its own check
before it performs the affected work.
See `src-node-2414-remove-listener-during-emit`.

When a PowerShell command uses `ValidateSet` and the downstream value is
case-sensitive, capture the value the receiver gets. The default comparison
ignores case while the supplied spelling can reach the command. Test
allowed, differently cased and nonmember inputs. Exercise `IgnoreCase =
$false` when exact spelling forms part of the existing contract and compare
both supported shell editions. See
`src-microsoft-powershell-validateset-ignorecase`.

When an existing Python buffer boundary uses `memoryview.cast`, verify the
requested format and shape against the actual byte span. For a
multidimensional view, compare `shape`, `strides` and `nbytes` and exercise
a write through a writable alias. Check an invalid extent and an unsupported
noncontiguous cast. When a caller needs a stable snapshot, verify that its
copied bytes survive a later change to the original. See
`src-python-312-memoryview-cast`.

When conditional HTTP verification relies on `Last-Modified`, exercise two
known representations published within the same HTTP-date second. Read the
conditional response and compare it with a controlled unconditional receiver
for the current bytes. Include a later-date control. Where the contract
needs exact representation identity, verify the expected content digest or
an appropriate strong validator. See `src-rfc-9110`,
`src-cpython-3122-static-handler-ims`.

When an existing URL operation removes a particular repeated query value,
compare `URLSearchParams.delete(name, value)` with deletion by name only.
Exercise repeated matching values, a distinct value and an empty value.
Compare the ordered pairs that remain and the actual receiver query under
the supported runtime. Use deletion by name only for a contract that removes
every value of that name. See `src-whatwg-url-search-params-delete-value`.

When an existing Python tool uses `inspect.signature()` to decide
what it can pass to a decorated callable, compare the reported signature
with the interface the tool actually invokes. A wrapper using
`functools.wraps` normally exposes the wrapped function to signature
inspection. Compare `follow_wrapped=False` when the wrapper itself
adapts the arguments, then bind and invoke the intended interface with
a controlled input. See `src-python-312-inspect-signature-wrapped` and
`src-python-312-functools-wraps`.

When a fixed-size Python binary record consumer requires the complete
payload, include a trailing partial record. Verify what unpack_from can read
at a selected offset and whether struct.iter_unpack rejects the incomplete
full payload. Read back the exact decoded fields in the complete control.
See `src-python-312-struct-iter-unpack-record-size`.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "api-contract-when-consumers-independent",
      "type": "decision-question",
      "text": "Does this interface have external or independently deployed consumers, compatibility obligations, or generated-client value that justify a formal contract?",
      "source": "pat-api-contract-evolution",
      "covers": ["compatibility"],
      "activate_when": ["operation:integration", "boundary:external"],
      "phase": ["planning"],
      "priority": 80
    },
    {
      "id": "api-contract-single-source",
      "type": "constraint",
      "text": "Choose one authoritative API contract model and avoid independently maintained canonical contracts that can drift.",
      "source": "pat-api-contract-evolution",
      "covers": ["compatibility"],
      "activate_when": ["operation:integration", "boundary:external"],
      "phase": ["planning", "implementation"],
      "priority": 78
    },
    {
      "id": "api-contract-drift-verification",
      "type": "verification",
      "text": "Where interface breakage is harmful, verify implementation compatibility using schema, contract, generated-client, or consumer integration evidence; syntax alone is insufficient.",
      "source": "pat-api-contract-evolution",
      "covers": ["compatibility"],
      "activate_when": ["operation:integration", "boundary:external"],
      "phase": ["verification"],
      "priority": 90
    }
  ]
}
```
