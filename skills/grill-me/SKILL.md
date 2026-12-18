---
name: grill-me
description: Stress-test a plan, design or decision through short rounds of questions and recommendations. Use when the user asks to be grilled, says “grill me”, or asks for 方案追问、逐轮质询、挑战我的假设. For a written specification or a spec-to-code audit, use interview-me when requested.
license: MIT
metadata:
  version: 1.0.0
  short-description: Challenge a plan in rounds and identify the decisions that matter.
---

# Grill me

Run the interview directly in the user's language. Start from the proposal already
in the conversation. If there is none, ask which plan or decision to examine.

1. State the decision and its intended outcome in one sentence. Identify
   dependencies between decisions, the cost of a wrong choice, and the
   assumptions that would change your recommendation.
2. Look up facts you can establish from the supplied materials or permitted
   read-only sources. Distinguish observations from inferences. If a source is
   missing, say which conclusion depends on it. Leave value judgements to the user.
3. Ask only questions that can be decided independently **now**. Start with
   the most consequential uncertainty. Keep a round short, normally one to
   three numbered questions. For each, give a recommended answer, the reason
   for it and the main trade-off. Make it easy to confirm, disagree or offer
   an alternative. Never treat agreement with one answer as approval of others.
4. Wait for the user's answers. Use ordinary chat when no structured input
   tool is available. If an answer changes the plan, revisit the affected
   decisions and drop obsolete questions. Do not repeat settled points.
5. Test the plan against a realistic failure case and agree on a measurable
   success condition. Once material decisions are resolved or explicitly
   deferred, summarize the decisions, evidence, open risks and next step.
   Ask for confirmation that the summary reflects the user's intent.

Keep the interview read-only. Do not write files, publish anything or start
implementation from agreement with the summary alone. Follow any separate,
explicit request to turn the decisions into a spec or implement the plan.
