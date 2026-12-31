# GST bot debugging notes

## Task 1. FAQ matching

I traced a missed greeting and a wrong answer through the message endpoint.

“What is GSTIN?” got the GST answer because the first prefix match won.
Reordering the entries would still leave “What is GST on gold?” broken.
The lookup now compares the full question against the titles and aliases.

There were two ways to lose a question before that comparison. The ASCII
conversion deleted full-width letters, and the loader looked for `alias`
where the file said `aliases`. Even with both fixed, “hi” would still hit
the length check first. I moved that check below the FAQ lookup.

12 of 25 tests failed at the start. All 25 passed after the changes.
This took about 2 minutes.

## Task 2. Invoice totals

I checked the GSTIN and input types before following a single line from
the request to the invoice total.

The checksum started at the wrong end of the GSTIN. That rejected valid
invoices before they reached the arithmetic. The view also turned both
1.5 and "1.5" into the same float, so the calculator couldn't reject one
and accept the other. It now receives the original JSON types, including
the SEZ flag.

An explicit place of supply used to lose to the buyer's state. I gave it
priority and used the existing state table for local tax. The separate list
had Delhi wrong and left out Lakshadweep. The new rates apply on September
22, 2025 itself.

At 5% on 100.10, IGST rounds to 5.01. Each local half rounds to 2.50.
Adding a tiny amount before rounding failed on large invoices. The calculator
now uses Decimal and adds the rounded amounts shown on each line. Round-off
is the amount to add to reach the nearest rupee.

28 of 42 tests failed initially. The first submission passed all 42 and
56 of 59 hidden checks. I restored trimming around GSTINs, rejected explicit
nulls in optional supply fields and handled signed zero. The next run passed
59 of 59. The grader didn't identify which inputs had failed.
This took about 1 minute for the first pass, with a follow-up during Task 3.

## Task 3. Duplicate sends and retries

I checked the migrations and reproduced the races on PostgreSQL. The fake
clock let me follow a dropped response and a stalled request one attempt at a time.

Migration 0002 made a send ID unique across all chats. Meanwhile two requests
in the same chat could both read an empty result and try to insert. Migration
0003 restores uniqueness within a conversation. Only the request that creates
the row sends the question. A repeat gets the saved reply or a 409 while
the first request is pending.

A lost response could cost us twice. The client generated a new key on every
attempt, so the provider couldn't replay work it had already finished. Each
question now keeps one key and body. The retry loop honors the provider's
wait time and checks the remaining time before sending or sleeping. Calling
sleep through the time module lets the test clock observe those waits.

A replay can be free at the provider and still count against our daily limit.
One conditional SQL update checks the limit and increments the count. The old
read and save could lose an increment when two workers read the same value.

The prompt used to take the oldest rows and sometimes included the new
question twice. It now takes recent completed pairs in conversation order
and appends the question once.

All three race tests failed before the fix. All 17 tests passed afterward.
This took about 2 minutes.

## Task 4. Outage recovery

I started with this plan.

1. Check where chat calls the breaker and when it opens.
2. Use elapsed time for cooldowns and ignore results from older calls.
3. Admit one recovery request under a lock.
4. Count failed questions and keep local answers available.
5. Check suggestions and the next question's history.
6. Repeat the thread tests and run all four stories together.

The chat never called the old breaker. It would have opened one failure late,
kept the failure count after success and let every waiting thread try again
at once. One lock now covers the state check and transition. It stays free
during HTTP. Opening the circuit changes a token so a slow earlier success
can't close it again.

A local budget refusal releases the recovery slot. It tells us nothing about
the provider's health. A question that fails after several attempts still
counts as one failure. Each process keeps its own breaker, so two processes
can each admit a recovery request.

For seven FAQ entries, counting shared words was enough to suggest up to
three titles. This can miss synonyms. The busy reply stays visible in chat
but doesn't go into the next prompt.

The missing integration blocked all 13 tests at first. All 13 passed after
the changes. Separate checks covered a late success and a cancelled trial.
The full local run passed 97 tests.
This took about 2 minutes.

## Remaining risk

A worker can die after saving the question and before saving the reply.
The next send then gets a 409 indefinitely. I'd persist the upstream key
and request body, then test how another worker can safely resume that send.
