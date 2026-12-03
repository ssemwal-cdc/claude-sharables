---
id: pending
slug: progress-lines-allowed
kind: decision
status: settled
date: 2026-11-30
---
# Short progress lines are allowed in chat

**Rule.** A run may write short progress messages in chat before its final reply. This does not change the final reply, which stays one headline line with no findings.

**Outcome protected.** The reader sees a long run is alive, and the final reply stays one headline.

**Argument.**

The headline-only rule says what the final reply holds. It does not say a run stays silent until then.

So a progress line is allowed, and the final reply keeps its one headline.

The owner agreed to this rule in chat on 2026-11-30 at 12:31 CST.

**Evidence.**

- Owner ruling, 2026-11-30 12:31 CST, in chat: "agreed".
- The shared block `skill-chat-progress` carries this text in both skills. It holds each progress line to one line.

**Checks.** none

Kind: process
Home: plugins/_shared/skill-chat-progress.block
