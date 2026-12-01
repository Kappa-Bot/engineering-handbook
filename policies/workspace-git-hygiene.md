---
id: pol-workspace-git-hygiene
kind: policy
status: active
owner: engineering
version: "0.27"
applies_to:
  - all-repositories
sources:
  - src-git-rev-parse-commit-peeling
  - src-git-244-log-limit-before-order
  - src-git-244-blame-ignore-one-rev-attribution
  - src-git-244-log-first-parent-projection
  - src-git-244-symbolic-ref-detached
  - src-git-244-for-each-ref-merged
  - src-git-244-config-multivalue-reader
  - src-git-244-bundle-recipient-prerequisites
  - src-git-244-cat-file-batch-missing
  - src-git-244-log-single-path-follow
  - src-git-244-clean-preview-scope
  - src-git-worktree
  - src-git-branch
  - src-git-244-merge-base-is-ancestor
  - src-git-merge-base
  - src-git-diff-path-output
  - src-git-literal-pathspec-selection
  - src-git-244-check-attr-source
  - src-git-checkout-line-endings
  - src-git-apply-targets
  - src-git-244-assume-unchanged
  - src-git-244-ls-files-lowercase
  - src-git-244-status-untracked-scope
  - src-git-stash-apply-index
  - src-git-check-ignore-records
  - src-git-ignore-negated-patterns
  - src-git-244-patch-id-whitespace
  - src-git-244-diff-check-comparison
  - src-git-244-core-whitespace
  - src-git-sparse-checkout-worktree-selection
  - src-git-sparse-index-file-inventory
last_verified: 2026-11-30
review_due: 2027-03-08
---

# Workspace and Git Hygiene

## Objective

Keep repository state understandable, recoverable, and safe. Cleanup must never be more dangerous than the mess it is trying to remove.

## Default topology

- Use one normal working tree by default.
- Use a short-lived branch per task/PR when the repository workflow calls for branches.
- Git worktrees are **exceptional**, not automatic.
- A worktree MAY be used when explicitly requested or when real, unavoidable same-repository parallelism clearly justifies it.

A methodology or agent convenience is not sufficient reason to create a worktree.

## Start-of-task checks

When preparing work from a detached Git checkout, verify the actual commit and tree separately from the branch name. Git symbolic-ref --quiet HEAD exits with status 1 for a detached HEAD. Compare the attached branch case and read the intended bytes from the selected commit before handing off evidence. See `src-git-244-symbolic-ref-detached`.

Before material edits, establish enough state to avoid overwriting or mixing work:

- correct repository;
- expected base branch/ref;
- current working tree status;
- relevant local instructions;
- existing uncommitted/user changes that must be preserved.

Do not demand a pristine tree when legitimate user work is intentionally present; account for it explicitly instead.

When automation needs an exact inventory from a path-only Git diff, read the
records from `git diff --name-only -z` using the NUL delimiter. The line-based
display can quote path names. Verify the decoded inventory against actual
path names, including supported whitespace and non-ASCII cases, before
using it to select files. See `src-git-diff-path-output` for the available
output formats.

When an existing Git helper passes inventoried file names back to a command,
verify the selected paths before any write. A path argument after `--` can
still be interpreted as a pattern. For a literal file contract, exercise
literal pathspec handling using a tracked name with brackets and an ordinary
name the pattern could also match. Compare the resulting names with the
intended inventory. See `src-git-literal-pathspec-selection`.

When an existing Git workflow applies a patch, run `git apply --check`
with the same target options the workflow uses to apply it. Plain apply
targets working files, `--cached` targets the index, and `--index` targets
both. For `--index`, compare the affected staged and working copies.
Divergence can block `--index` even if the patch is applicable to each
copy in isolation. If the workflow proceeds, read back the affected
index entries and file contents. See `src-git-apply-targets`.

When a Git handoff uses `git patch-id --stable` to group related work,
check whether whitespace in the diff changes the delivered behavior.
The stable option ignores patch whitespace. Exercise a whitespace change
that matters to the receiver and compare the affected content. Use
`--verbatim` when the patch comparison must include whitespace. For exact
publication, verify the expected commit, tree and affected file contents.
See `src-git-244-patch-id-whitespace`.

When an existing check uses `git status` to account for work to preserve,
record the untracked mode. `--untracked-files=no` limits the receipt to
tracked changes, even when untracked work exists. `normal` can group an
untracked directory. When the check needs individual untracked files, use
explicit `--untracked-files=all` and `--porcelain=v1 -z` for scripted path
readback. Check ignored paths separately when they are in scope. See
`src-git-244-status-untracked-scope`.

When an existing Git handoff relies on `git status` to inventory tracked
work, inspect relevant index flags. `git ls-files -v` lowercases the status
tag for a path marked assume unchanged. Changes to that path can be
absent from ordinary status. Compare the indexed and working bytes of
an affected path. If clearing an owned flag is authorized, recheck the
status and preserve the working bytes.
See `src-git-244-assume-unchanged` and `src-git-244-ls-files-lowercase`.

When a Git handoff reports a clean `git diff --check`, name the comparison
that was actually checked. Plain `git diff --check` examines unstaged changes
relative to the index; `git diff --cached --check` examines the staged diff
relative to HEAD (or the selected commit); `git diff HEAD --check` examines
the net tracked working-tree changes relative to HEAD. A clean net diff does
not certify the staged diff. Ordinary untracked files require a separate
inventory and relevant checks. Record any effective `core.whitespace` override
that affects the result. See `src-git-244-diff-check-comparison` and
`src-git-244-core-whitespace`.

When a Git handoff depends on a tracked path's attribute value, record the
path, attribute and comparison scope. Use `git check-attr --cached` for
the index or `--source=<commit>` for a pinned tree. Check the default
result separately where the working tree matters. If `.gitattributes`
is missing from the working tree, that default can read its indexed
copy. A matching repository-local `info/attributes` rule can also
affect a tree query. For scripted checks, compare the NUL-delimited path,
attribute and value. See `src-git-244-check-attr-source` and `src-git-checkout-line-endings`.

When a handoff depends on a sparse checkout's working files, record the
sparse selection and check each required path in the working directory.
Git can report a clean status while skip-worktree paths are absent. Use
the committed tree for a claim about tracked source at a revision. If
using the index as a file inventory, request the expanded listing and
check it against the selected source. The `ls-files --sparse` listing can
represent omitted files by a sparse directory entry. See
`src-git-sparse-checkout-worktree-selection` and `src-git-sparse-index-file-inventory`.

When a review needs the history of one current file across detected renames,
compare the ordinary path-limited history with `git log --follow -- <path>`.
Verify the expected commits and path transitions and inspect the relevant
tree objects. Use one literal file selection and an unrelated-path control.
Treat rename detection as an observed result for the chosen history and diff
settings. See `src-git-244-log-single-path-follow`.

When a release check uses `git cat-file --batch-check` to verify required
objects, match each input object ID to its output record in order. Git can
exit successfully and emit `<object> missing` for an absent object. Check
the reported type when the handoff requires a blob, tree or commit. Exercise
a mixed batch containing a present and an absent ID, and an all-present
control. See `src-git-244-cat-file-batch-missing`.

When an incremental Git bundle is used for a release handoff, check it from
the intended receiving repository. `git bundle list-heads` can list the
expected commit and ref even when the recipient lacks a prerequisite commit.
Run `git bundle verify` in that repository. In a disposable receiver, test
the missing-prerequisite case, supply the required history, then verify and
fetch the same bundle. Read the resulting ref, commit and promised file
bytes. See `src-git-244-bundle-recipient-prerequisites`.

When a handoff promises every value of a multi-valued Git configuration
key, record which configuration files and includes the reader used.
`git config --get` returns the last matching value. Compare its output
with `--get-all` in the same scope and verify the full list at the receiver.
With a disposable configuration, check a single value, an absent key and
a repeated key with a value from an included file.
See `src-git-244-config-multivalue-reader`.

## Repository artifacts

When a historical review uses Git blame with an explicit formatting revision excluded, retain the ignored-revision setting with the reported attribution. Check an ordinary blame result and the exact historical file and commit objects when the attribution affects a decision. See `src-git-244-blame-ignore-one-rev-attribution`.

- Scratch, temporary, review, generated inspection, and disposable files SHOULD live in OS temp or another non-repo location when practical.
- Any file intentionally left in the repository MUST be a real product, source, configuration, test, documentation, or other deliberate artifact.
- Do not commit logs, ad-hoc dumps, temporary patches, screenshots, or analysis files unless the repository explicitly treats them as durable evidence.

When a Git ignore change affects a working-file inventory, test an
excluded untracked path, a re-included untracked path and a tracked
control. In `git check-ignore -v`, a matching pattern beginning with
`!` explains why the path is included. Git skips the descendants of
an excluded directory before it can consider a child exception. For
batch diagnostics, use `--stdin -z -v -n` to preserve path boundaries
and observe records without matching patterns. Use `--no-index` only
when inspecting the rule separately from the index. Check the final
classification against the tracked and untracked inventories. See
`src-git-check-ignore-records` and `src-git-ignore-negated-patterns`.

## Cleanup safety

When inventorying possible Git cleanup, run `git clean -n` with the
intended directory, ignore and pathspec options. Without a pathspec,
`-d` includes untracked directories. `-x` includes paths excluded by the
standard ignore rules. With a pathspec, verify the paths selected by that
scope and compare them with the current file inventory. Treat the preview as scope evidence. Establish ownership and authorization
before any removal.
See `src-git-244-clean-preview-scope`.

When recovering a stash and its staged changes matter for resuming work,
check the saved index and working-tree versions separately. A plain
`git stash apply` can recover the working files while returning an existing
tracked file's staged edit as unstaged. `git stash apply --index` requests
restoration of the saved index as well. For a conflict-free recovery,
compare the restored cached diff and working-tree diff with the recorded
state before continuing. See `src-git-stash-apply-index`.

Agents MUST NOT:

- delete unmerged branches merely because they look old;
- delete user-authored uncommitted work;
- use indiscriminate destructive cleanup such as broad `git branch -D` loops;
- rewrite published history unless explicitly required and authorized;
- force-push merely to simplify cleanup;
- remove files whose ownership/purpose is unclear without first establishing safety.

Cleanup automation, when introduced, MUST delete only state proven safe by deterministic rules (for example, clearly merged branches).

## Branch lifecycle

When a Git release or review receipt uses `git log --first-parent`, check the published tree or the relevant ancestry question separately if it matters. The first-parent history follows only one incoming path at a merge. A side commit can stay absent from that projection while its contribution is present in the integrated tree. See `src-git-244-log-first-parent-projection`.

When deciding whether Git work is integrated, use `git for-each-ref --merged=<commit>` for branch tips reachable from the selected commit. Squashed work can yield the same tree with an unreachable original tip. Review content and unique history before using ancestry output to inform an authorized branch retirement. See `src-git-244-for-each-ref-merged`.

- Prefer short task branches.
- After merge, stale remote task branches SHOULD be deleted when repository policy permits it.
- Local cleanup SHOULD use merge knowledge and pruning rather than guessing from branch names or age.
- Persistent branches are repository-specific and MUST NOT be invented casually.

GitHub automatic remote-branch deletion may be adopted where it reinforces the declared topology. Failure to delete automatically is not permission to force-move or destroy a ref.

When a Git handoff identifies changes after a branch was built from an
older upstream tip, check which base defines the intended commit range.
An ordinary merge base follows current history. `merge-base --fork-point`
also uses earlier tips from the selected reference's reflog. Compare the
actual commit lists after each base. If the needed tip is absent from the
reflog, a fork-point lookup can fail even with a valid ordinary merge base.
Verify which commits belong to the handoff before replaying or retiring
work. See `src-git-merge-base`, “Discussion on fork-point mode”.

## Persistent branch allowlist and initiative closure

For actively managed Kappa-Bot product repositories, `main` is the default persistent product branch. Do not create or preserve a `qa` or `staging` branch as an environment boundary unless the owner explicitly approves that exception.

A different persistent branch set requires explicit, current repo-local authority and a concrete reason. Active legacy repositories using another default branch (for example `master`) SHOULD either migrate deliberately or document why that branch remains a current exception; archived/historical repositories are not required to churn history merely to satisfy naming aesthetics.

Task branches are temporary regardless of prefix. This includes `feature/*`, `feat/*`, `fix/*`, `docs/*`, `chore/*`, `ops/*`, bot/dependency branches and equivalent one-purpose refs.

Before an initiative, release train or substantial task is called closed, inspect at least:

- remote branches against the declared persistent-branch allowlist;
- open task PRs;
- commits unique to non-persistent branches;
- local branches/worktrees created for the initiative;
- relevant stashes or scratch state that could hide unfinished work.

When a Git handoff uses `git merge-base --is-ancestor`, treat exit 0 as
confirmed ancestry and exit 1 as the negative predicate for the supplied
commits. A different nonzero exit represents an error. Verify a known
ancestor, a known non-ancestor and an invalid revision. Preserve the
command's error. Before using the result to justify branch cleanup,
resolve both exact inputs and check whether the history is shallow. If a
shallow boundary could affect the result, follow the history check in
`pb-quality-release-review` §1. See `src-git-244-merge-base-is-ancestor`.

If a non-persistent branch is clearly merged, superseded with no unique required work, or otherwise proven disposable, delete it locally/remotely when repository permissions/tooling permit it.

If a branch contains unique work, resolve that work first: integrate it, transfer it to an explicitly owned follow-up, or deliberately retain it under documented repo-local authority. **Do not call the initiative closed while unexplained non-persistent remote branches, open task PRs or unique unintegrated work remain.**

Bot branches follow the same rule. A dependency-update branch is resolved by merge, deliberate rejection/closure or deletion; it is not exempt from lifecycle hygiene merely because automation created it.

The goal is an understandable topology, not cosmetic cleanliness. Never force-delete, force-push or rewrite refs solely to make the branch list look conformant.

## Worktrees

When a worktree exception is used:

- record why normal single-checkout operation was insufficient;
- ensure the worktree has an intentional branch/base;
- avoid multiple agents editing overlapping files unless the coordination model explicitly handles it;
- remove the worktree only after confirming its work is safely merged/preserved.

## Handoff state

When an owned Git command starts in a subdirectory, read `--show-toplevel` and `--show-prefix` before resolving a relative file for the next command. Verify the resulting repository-relative path against the actual tracked and working file. See `src-git-rev-parse-commit-peeling`.

When a Git handoff uses a limited history view, verify the selected commit IDs and display order separately. `git log -2 --reverse` selects two commits before reversing their presentation. Read the resulting IDs before using the view as the beginning of a history. See `src-git-244-log-limit-before-order`.

A normal handoff SHOULD leave:

- no accidental scratch/untracked artifacts;
- no unexplained temporary directories;
- no abandoned task branches created by the current work;
- no unexplained non-persistent remote branches attributable to a supposedly closed initiative;
- all user/unmerged/unique work preserved or deliberately transferred;
- Git state understandable to the next operator.

A dirty tree is not automatically a failed handoff when the dirt is intentional and explicitly accounted for.
