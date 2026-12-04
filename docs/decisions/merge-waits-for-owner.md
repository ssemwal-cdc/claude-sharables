---
id: D114
slug: merge-waits-for-owner
kind: decision
status: settled
date: 2026-10-15
---
# A session may merge on green CI and a passed review

**Rule.** The owner gave a standing merge grant on 2026-11-30. A session may merge its own pull request to `main` with no further word. Three conditions hold for each merge. The pull request's own CI run is green. The review that the roles rules require has passed. The merge runs through the merge tool. The owner can withdraw the grant at any time.

**Outcome protected.** The owner decides what ships to every teammate, and a finished fix does not wait for a reply.

**Argument.**

The owner ruled on 2026-10-15 that every merge waits for the owner's word. On 2026-11-30 at 14:46 CST the owner replaced that ruling: "u have standing merge authority". The parent rule git-main-only-by-pr allows a merge under a repo grant. This record is that grant.

The grant covers the merge act only. A change to the owner's goal, and an act that cannot be undone, still need the owner's word.

Process-only ruling. It changes how sessions work, not the shipped product.

**Evidence.**

- Ruled by the owner on 2026-11-30 at 14:46 CST. It replaces the 2026-10-15 ruling.

**Checks.** none
