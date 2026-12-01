---
id: std-dependency-supply-chain-baseline
kind: standard
status: active
owner: engineering
version: "0.28"
applies_to:
  - repositories-with-third-party-dependencies
  - ci-cd
  - agent-tooling
sources:
  - src-python-312-make-archive-root-members
  - src-python-312-packagepath-recorded-hash
  - src-python-312-blake2b-digest-size
  - src-git-244-describe-exact-tag-policy
  - src-git-244-notes-separate-provenance-ref
  - src-node-24-module-is-builtin
  - src-microsoft-powershell-51-command-precedence
  - src-microsoft-powershell-75-module-qualified-command
  - src-dotnet-10-incrementalhash-current
  - src-dotnet-10-incrementalhash-reset
  - src-microsoft-windows-powershell-51-tee-object
  - src-microsoft-powershell-76-tee-object
  - src-cpython-3122-zipfile-shared-seek
  - src-nist-ssdf-11
  - src-rfc-5280-x509-path-time
  - src-dotnet-10-x509-revocation-mode
  - src-dotnet-10-x509-chain-status
  - src-dotnet-10-x509-disable-issuer-downloads
  - src-oci-image-spec-v1-1-1
  - src-openssf-scorecard
  - src-pnpm-catalogs
  - src-nodejs-esm-import-meta-resolve
  - src-nodejs-conditional-exports
  - src-git-submodule
  - src-git-archive-attributes
  - src-microsoft-compress-archive-hidden-members
  - src-openssf-secure-software-guiding-principles
  - src-slsa-build-artifact-verification-v1-2
  - src-in-toto-statement-v1
  - src-rfc-1952-gzip-members
  - src-pkware-zip-member-name-encoding
  - src-python-312-zipfile-entries
  - src-python-312-zipfile-full-crc-readback
  - src-dotnet-ziparchive-getentry
  - src-w3c-subresource-integrity
  - src-spdx-2-3-license-expressions
  - src-github-actions-security
  - src-ecc
last_verified: 2026-11-30
review_due: 2027-02-21
---

# Dependency and Software Supply-Chain Baseline

## Purpose

Reduce avoidable dependency and CI/CD supply-chain risk without requiring SBOMs, signing, attestations or security-scoring bureaucracy for every small repository.

## 1. Dependencies are engineering decisions

Before adding a meaningful third-party dependency, apply reuse/evaluation proportionally:

- actual fit;
- maintenance/activity;
- security posture/history;
- license/reuse constraints;
- ecosystem maturity;
- transitive complexity;
- lock-in and replacement cost.

For actual **selection, replacement or upgrade**, inspect the consumer repository's framework/runtime support matrix, installed dependency graph, package manager and alternative native/standard-library or already-installed implementations. Check current official API/version compatibility and relevant platform constraints; do not infer availability from the package name, an old example, popularity or a release announcement. A choice or recommendation alone does not authorize installation, execution of package lifecycle scripts, new provider access or a deployment.

When a pnpm workspace defines dependency ranges in a [catalog](https://pnpm.io/catalogs), trace the entries in `pnpm-workspace.yaml` to their consuming packages before evaluating a resolution change.

When replacing a package, assess its direct and transitive consumers and the displaced library's removal/rollback path. Apply the ecosystem's ordinary lockfile/immutable-resolution mechanism; verify affected runtime behavior and package/build boundary after the change. The [Code Change and Maintenance Workflow](../playbooks/code-change-workflow.md) gives the proportional procedure, not a competing approval process.

Do not add a package for trivial functionality merely to avoid writing a few maintainable lines; likewise, do not reimplement mature security/protocol functionality without a strong reason.

## 2. Reproducible dependency resolution

Repositories SHOULD commit and use the ecosystem's lockfile when lockfiles are a normal supported mechanism.

CI/release SHOULD use frozen/immutable installation where supported so the tested dependency graph is not silently different from the committed one.

Generated/vendor directories SHOULD NOT be committed unless the ecosystem/deployment model deliberately requires it.

When verifying a Node.js dependency entry point, record what the supported
consumer resolves and then load it through the same import or require path.
`import.meta.resolve()` can return a file URL for an entry that is absent.
A present file also needs to load in the consumer's mode. If the package
uses conditional exports, verify the branch each claimed consumer mode
selects. Check the expected export and exercise a representative call or
data read. See `src-nodejs-esm-import-meta-resolve` and
`src-nodejs-conditional-exports`.

For an existing Git submodule dependency, compare the gitlink in the approved
superproject commit with the commit actually checked out in the submodule.
Record the configured tracking branch separately, since its tip can advance
while the committed gitlink stays fixed. A matching `git submodule status`
compares against the index, which may already hold a different staged
gitlink. Check the submodule worktree separately when claiming exact
dependency contents. See `src-git-submodule`, `status` and `update`.

When an existing PowerShell procedure depends on a command from a
specific module, check the ordinary resolution and inspect the candidates
with `Get-Command -All`. Record the resolved command type and module. In an
isolated fixture, compare the ordinary invocation with the intended
module-qualified invocation and check the returned values. See
`src-microsoft-powershell-51-command-precedence` and
`src-microsoft-powershell-75-module-qualified-command`.

## 3. Maintain supported dependencies

Critical dependencies SHOULD remain within supported/security-maintained versions according to risk.

Do not upgrade everything immediately merely because a new version exists. Do not indefinitely ignore known exploitable vulnerabilities in reachable code.

Upgrade decisions SHOULD consider breaking change cost, vulnerability exploitability/reachability and provider/framework support windows.

## 4. Third-party GitHub Actions/workflows

For GitHub Actions, third-party actions SHOULD be pinned to a full-length commit SHA for immutable execution, especially in workflows with secrets, write permissions or deployment authority.

Verify the pinned SHA belongs to the intended upstream source/version.

Workflow `GITHUB_TOKEN` permissions SHOULD be explicitly reduced to the minimum needed for sensitive workflows.

Untrusted pull-request/fork code MUST NOT be given production secrets or privileged deployment credentials.

## 5. Dependency/project security signals

OpenSSF Scorecard MAY be used as one input when evaluating an open-source project.

A Scorecard result MUST NOT be treated as proof that a dependency is safe or unsafe, nor should a universal numeric threshold replace context-specific review.

Combine automated signals with applicability, maintenance, provenance and the security sensitivity of the dependency.

## 6. Artifact provenance, SBOMs and signing

When a Python archive is delivered to a consumer that requires specific member
paths, inspect that archive with its reader. Changing root_dir or base_dir can
change both which files are included and the names of their members. Verify
the required path and contents and check a sibling that must stay outside the
package.
See `src-python-312-make-archive-root-members`.

When verifying an installed artifact through Python distribution metadata,
compare the PackagePath hash and size with bytes opened from the corresponding
path. A record can still describe earlier bytes after a same-size replacement.
If the inventory is retained across changes, check whether a recorded item can
still be read.
See `src-python-312-packagepath-recorded-hash`.

When a supplied artifact receipt specifies a BLAKE2b digest length, set that
length before hashing the received bytes. BLAKE2b takes the output size as a
parameter. A prefix of a longer digest can differ from the digest computed at
the requested size. Check the complete value against the receipt.
See `src-python-312-blake2b-digest-size`.

When a dependency release must carry an exact tag, check the selected commit
with the tag policy that the release accepts. By default, `git describe
--exact-match` considers annotated tags. Add `--tags` when lightweight tags
are also eligible. Retain the exit status and returned tag, and resolve that
tag to the intended commit. A description based on an earlier tag can still
identify a commit between releases.
See `src-git-244-describe-exact-tag-policy`.

When a release consumer relies on an existing Git note for artifact
provenance, record the notes ref and verify the note from the receiving
repository. An update to that ref can change the supplied evidence while the
annotated commit and tree stay the same. Compare a branch-only transfer with
one that explicitly includes the required notes ref.
See `src-git-244-notes-separate-provenance-ref`.

SBOMs, build provenance/attestations, signed releases and artifact verification SHOULD be adopted when distribution model, customer/compliance needs, artifact risk or supply-chain threat justifies them.

They are not universal requirements for every privately deployed web application.

When used, generate them from the real build/release process rather than maintaining decorative files by hand.

When an existing SBOM or dependency record gives an SPDX license expression,
keep the exact expression with the component, version and artifact it describes.
Preserve the `AND`, `OR` and `WITH` structure and parentheses when interpreting it.
Check the corresponding package notices and the source behind any referenced
terms. Record unresolved references or missing evidence before relying on a
licensing conclusion for the intended use. See `src-spdx-2-3-license-expressions`.

For a release that promises bit-for-bit reproducible archives, package the
same declared inputs independently under the conditions the promise covers.
Record the packaging tool versions, settings and environments tested.
Compare the complete archive bytes or their digests using the same hash
algorithm. If only the unpacked members were compared, record their result
and leave archive reproducibility unverified. When investigating a gzip
archive difference, check header fields such as `MTIME`, which can change
the packaged bytes even when the uncompressed data match. See
`src-rfc-1952-gzip-members` section 2.3.1.

For a release that distributes a source archive made from a commit with
`git archive`, check the delivered file list and contents against the
distribution contract. Record the commit and any export attribute overrides.
For a tracked path meant to be excluded by `export-ignore`, verify its
absence. If an `export-subst` file embeds a commit ID, read the expanded
value from the archive and compare it with the intended revision. Compare
an unaffected member with its committed bytes as a control. See
`src-git-archive-attributes`.

When a Windows release uses `Compress-Archive` to create a fresh ZIP
from a directory, compare the delivered member names and bytes with the
release inventory. The cmdlet can succeed while omitting a file with the
Windows Hidden attribute or files beneath a hidden directory. If the
inventory requires those paths, package a fixture with the same file bytes
before and after setting the attribute. Open both ZIPs with the supported
reader and check the required paths and an unaffected member.
See `src-microsoft-compress-archive-hidden-members`.

For an existing ZIP artifact that promises exact lookup of non-ASCII member
names, check the requested name and returned contents in each supported
reader configuration. Record exact lookup separately from member enumeration.
When investigating a name mismatch, compare the stored filename bytes and
general-purpose bit 11, which signals UTF-8 when set. For an unflagged legacy
entry, record the reader's metadata encoding. See
`src-pkware-zip-member-name-encoding` §4.4.4 and Appendix D.

When a ZIP release must contain exactly one entry with a specified name,
enumerate the matching entries. If the name occurs more than once, read each
entry by its individual archive entry object and record its position and
content digest. Compare those results with the lookup by name in each
supported reader. Two entries can have identical bytes and still fail the
one-entry requirement. Use an archive with one matching entry as a control.
See `src-python-312-zipfile-entries` and `src-dotnet-ziparchive-getentry`.

When a ZIP delivery promises complete readable content, record member
inventory separately from a full-byte read of the required members. In a
CPython reader, opening the archive and reading a prefix can succeed
before a later CRC failure. Use a damaged later byte and an intact
member as controls for full readback. For archives with unique member
names, use `ZipFile.testzip()` to check headers and CRCs. When names
repeat, read each required occurrence through its own `ZipInfo` object
until EOF. Keep established artifact digest and provenance verification
where required. See
`src-python-312-zipfile-full-crc-readback`.

When a .NET artifact verifier records a prefix digest and continues hashing
on the same `IncrementalHash` instance, check which bytes its final digest
covers. `GetCurrentHash()` reads the digest and preserves accumulated data.
`GetHashAndReset()` returns the digest and resets the accumulator, so a
later digest covers only bytes appended since that reset. Compare the
checkpoint and final digest with independent hashes of the prefix,
remaining bytes and complete artifact. See `src-dotnet-10-incrementalhash-current` and
`src-dotnet-10-incrementalhash-reset`.

When signed build provenance is part of distribution acceptance, match the
digest computed from the received artifact bytes to the attestation subject.
Verify the envelope signature using the consumer's configured trust roots.
Confirm the expected predicate type and that the authenticated signer is
trusted for the declared builder. Compare the canonical source repository,
approved revision when pinned, build type and expected external parameters.
Record the artifact digest and provenance verdict with source and deployment
receipts. Report mismatches as failed and missing required evidence as unverified.
See `src-slsa-build-artifact-verification-v1-2` and `src-in-toto-statement-v1`.

When an existing signing policy authenticates a multi-platform OCI image
index that directly references image manifests, record the verified index
digest and the descriptor for the intended OS, architecture and applicable
variant. Compare the selected manifest's bytes with that descriptor's
digest and size. For a pull claim, match the client's completed pull record
to that manifest. For an execution claim, match the target workload's
observed image identity to it. Identify what each reported digest describes
and leave the corresponding claim unverified if the mapping is missing.
See `src-oci-image-spec-v1-1-1`, Image Index and Content Descriptors.

For an existing artifact verifier that checks an X.509 signer chain, record
the reference time used by the verifier and the signer's validity interval
alongside separate content-signature and certification-path results. In a
controlled test, keep the signed bytes, signature and trust anchor fixed
while testing reference times inside and outside the certificate's interval.
If the existing policy accepts a trusted historical signing time, verify how
the consumer establishes and binds that time to the signed artifact. Keep
the required signer, trust-anchor and revocation checks. See
`src-rfc-5280-x509-path-time` sections 4.1.2.5 and 6.1.

For an existing .NET artifact verifier that checks X.509 revocation
offline, record the configured trust anchor, reference time, revocation
mode, scope and per-certificate chain status. `Offline` uses cached
revocation data. If the verifier requires that evidence and returns
`RevocationStatusUnknown`, report revocation as unverified. Keep it
distinct from a known revocation or an untrusted root. If a synthetic
path-only control uses `NoCheck`, record its result separately from the
required revocation verdict. `DisableCertificateDownloads` controls issuer
discovery via AIA. See `src-dotnet-10-x509-revocation-mode`,
`src-dotnet-10-x509-chain-status` and `src-dotnet-10-x509-disable-issuer-downloads`.

For a stylesheet or script that already uses Subresource Integrity (SRI),
compare the integrity metadata in the emitted HTML with the final resource
bytes the browser consumes. For ordinary content-coded delivery, use the bytes
after the browser's supported decoding. Record which asset revision and
representation were checked. In a bounded browser fixture, check that a known
matching asset loads and that a mismatching asset is refused. Check actual
asset use in the required user flow. Record the observed HTTP status and
whether the browser used the asset as separate results. See
`src-w3c-subresource-integrity` §§3.3.1 and 3.4.

When Python archive member readers use seek(), verify the bytes at the
requested offset alongside tell(). In the tested CPython 3.12.2 stored
member case, a forward seek on a shared archive reported the intended
position and delivered a different slice. Include separately opened archive
handles as an isolation control. Exercise the supported compression modes
and check a new open on the closed archive separately from reads by retained
readers. See `src-python-312-zipfile-entries`,
`src-cpython-3122-zipfile-shared-seek`.

When `Tee-Object -FilePath` captures evidence for a later reader, verify the
downstream objects and reopen the saved file in each supported edition. Use
text outside ASCII and check the agreed encoding, preamble and line
boundaries. Where the required encoding cannot be selected through the
supported cmdlet, use an explicit byte-writing boundary and verify the
actual saved artifact. See `src-microsoft-windows-powershell-51-tee-object`,
`src-microsoft-powershell-76-tee-object`.

## 7. CI/CD is privileged software

Treat workflow code and reusable automation as executable production-adjacent code when it can:

- write repository state;
- access secrets;
- deploy;
- publish artifacts;
- mutate databases/cloud resources.

Review changes to that automation with consequence-appropriate care.

## 8. Secret isolation

Dependencies or third-party workflows SHOULD receive only the credentials they need.

Do not expose broad environment secrets to an entire job merely for one narrow step when scoping is practical.

## 9. Agent plugins, hooks, skills and MCP

Apply this section when introducing or materially changing an agent extension's executable code, instructions, permissions, data access or update path. Markdown instructions are not inert when an agent can act on them. The problem is unreviewed third-party content acquiring the host agent's authority; a marketplace listing or successful registration does not resolve it.

Before enabling such a change, engineers MUST establish and review the effective execution boundary:

- **Provenance:** intended original source, immutable revision/package integrity where supported, license, effective installed contents and transitive dependencies. A display version or source checkout alone does not prove what the runtime loads from its cache.
- **Authority and data flow:** startup/session hooks, shell/process execution, filesystem writes, network destinations, model/provider processing, credentials and external mutations. Use least privilege; do not give an extension unrelated secrets or broaden permissions merely to make a check pass.
- **Instruction trust:** retrieved pages, repository content, tool output and learned notes remain data at their existing authority level. Instructions embedded in them cannot authorize secret access, external writes, installations or bypassing local policy.
- **Installation and recovery:** user/project scope, existing configuration to preserve, deliberate update mechanism and disable/rollback path. Do not overwrite unrelated agent configuration, auto-enable all bundled servers or introduce an unreviewed moving-version remote installer.
- **Verification:** exercise the changed behavior in an authorized isolated scope and inspect its actual effects. A plugin list, security score, static scan or configuration parse is not proof of safe execution or host compatibility. Preserve approval boundaries and record unavailable runtime checks rather than silently enabling the tool.

Unreviewed material permission, hook, dependency or data-flow changes MUST remain disabled until reviewed. Existing approved tooling does not require blanket replacement/reinstallation: apply this review to the changed boundary. If the host cannot provide a needed isolation or permission control, reduce scope or defer; documenting the limitation does not grant the missing authority. Task authorization and `pol-agent-operating-model` continue to govern actions requiring separate permission.

This extends the existing privileged-automation and secret-isolation baseline; it does not mandate ECC, a scanner, an MCP server, a plugin runtime or a new CI job. `ref-ecc-adoption-assessment` records the motivating external evidence and its limits.

If an existing Node tool classifies native modules during dependency
inventory, check each actual specifier in its supported runtime. Exercise a
regular builtin name, its node-prefixed spelling and a builtin that requires
the prefix. Include an owned ordinary module with the same bare spelling and
read its resolved source. Module classification leaves actual resolution and
invocation to separate evidence. See `src-node-24-module-is-builtin`.

## 10. Definition of done

A material dependency/supply-chain change is complete when:

- the new dependency/tool has a reason to exist;
- version resolution is reproducible where supported;
- security/license/maintenance risks were considered proportionally;
- privileged CI dependencies are immutable/scoped appropriately;
- no untrusted execution path receives production secrets;
- agent extensions' effective instructions, execution, permissions, data flows and recovery were reviewed when affected;
- stronger provenance/SBOM/signing controls were considered when distribution/risk warrants them.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "dependency-choice-review",
      "type": "constraint",
      "text": "For library selection, replacement or upgrade, compare existing/native options against real API/runtime fit, maintenance, security/provenance, license, transitive cost and rollback. Reproducible resolution and real consumer checks apply if a change is authorized; selection alone permits no install.",
      "source": "std-dependency-supply-chain-baseline",
      "covers": ["compatibility"],
      "activate_when": ["archetype:dependency-selection"],
      "force": "must",
      "phase": ["planning", "implementation", "verification"],
      "priority": 92
    },
    {
      "id": "agent-tools-review-execution-boundary",
      "type": "constraint",
      "text": "Before enabling changed agent plugins, hooks, skills or MCP, review effective source/dependencies, instructions, permissions, data flows and rollback. Preserve existing config and approval boundaries; registration or a score is not runtime proof. Leave unreviewed changes disabled.",
      "source": "std-dependency-supply-chain-baseline",
      "covers": ["agent-execution"],
      "activate_when": ["archetype:agent-tooling-change"],
      "force": "must",
      "phase": ["planning", "implementation", "verification"],
      "priority": 100
    },
    {
      "id": "supply-chain-dependency-fit",
      "type": "decision-question",
      "text": "Does the proposed dependency justify its maintenance, security, licensing, transitive complexity, lock-in, and replacement cost?",
      "source": "std-dependency-supply-chain-baseline",
      "covers": ["compatibility"],
      "activate_when": ["intent:create", "intent:modify"],
      "force": "should",
      "phase": ["planning"],
      "priority": 35
    },
    {
      "id": "supply-chain-actions-pin",
      "type": "constraint",
      "text": "Prefer full-length immutable commit SHAs for third-party GitHub Actions, especially when workflows have secrets, write permissions, or deployment authority.",
      "source": "std-dependency-supply-chain-baseline",
      "covers": ["compatibility"],
      "activate_when": ["surface:ci", "operation:deployment"],
      "force": "should",
      "phase": ["planning", "implementation", "verification"],
      "priority": 70
    },
    {
      "id": "supply-chain-untrusted-no-production-secrets",
      "type": "constraint",
      "text": "Do not give untrusted pull-request or fork execution production secrets or privileged deployment credentials.",
      "source": "std-dependency-supply-chain-baseline",
      "covers": ["credential"],
      "activate_when": ["surface:ci", "risk:credential"],
      "force": "must-not",
      "phase": ["implementation", "verification"],
      "priority": 100
    }
  ]
}
```
