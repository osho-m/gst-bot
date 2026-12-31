# GST bot checklist

## Setup
- [x] Set up Python 3.12 and install the locked dependencies.
- [x] Start PostgreSQL 16 and apply the migrations.
- [x] Write the work plan before changing the code.

## Task 1. FAQ matching
- [x] Reproduce 12 failures in the starter tests.
- [x] Preserve Unicode through the chat pipeline.
- [x] Normalize titles and aliases consistently.
- [x] Match the whole question so GSTIN cannot match GST.
- [x] Check the FAQ before prompting for a longer message.
- [x] Validate the entire message ID.
- [x] Pass 25/25 visible and 41/41 hidden checks.

## Task 2. Invoice calculation
- [x] Reproduce 28 failures in the starter tests.
- [x] Correct the GSTIN checksum traversal.
- [x] Preserve JSON types and validate decimal inputs.
- [x] Check the invoice date against the rate change.
- [x] Apply the destination override and SEZ rule.
- [x] Read UTGST eligibility from the state table.
- [x] Round each line component and sum the displayed amounts.
- [x] Reconcile the total with a signed rupee adjustment.
- [x] Check additional territories and large invoices.
- [x] Pass 42/42 visible checks. The hidden score rose from 56/59 to 59/59 on recheck.

## Task 3. Upstream reliability
- [x] Reproduce the duplicate-send and budget races on PostgreSQL.
- [x] Restore conversation-scoped IDs with a new migration.
- [x] Return the saved reply or report a send still in progress.
- [x] Increment the daily budget with a conditional database update.
- [x] Send recent completed turns in order.
- [x] Reuse the same key and body across HTTP attempts.
- [x] Bound timeouts and honor retry delays.
- [x] Recheck migrations and concurrent writes.
- [x] Pass 17/17 visible and 19/19 hidden checks.

## Task 4. Outage recovery
- [x] Connect the breaker to the chat path.
- [x] Lock state changes and admit one recovery trial.
- [x] Use elapsed time for the cooldown.
- [x] Ignore stale outcomes and release trials refused by the local budget.
- [x] Count one outcome per question.
- [x] Keep FAQ answers available and suggest related questions during outages.
- [x] Exclude degraded replies from later prompts.
- [x] Repeat the concurrent checks.
- [x] Pass 13/13 visible and 20/20 hidden checks.

## Final verification
- [x] Pass all 97 local tests.
- [x] Pass 97/97 visible and 139/139 hidden checks on the final regrade.
- [x] Confirm all four tasks cleared with no regressions.
