## Look at the workloads I created in added_negation and negate_existing_atoms. Wou

_2026-11-20 15:13 · 21 messages_

**User:**

Look at the workloads I created in added_negation and negate_existing_atoms. Would it make sense for a real benchmark to change the scripts that generate them so that the amounts each table is in a negated atom is similar?

**Copilot:**

Yes—for a **controlled benchmark**, I’d reduce the skew in which tables are negated, but I wouldn’t force equal counts within or across the two workloads. They share the same 40 base queries, but `added_negation` only negates tables absent from the base, while `negate_existing_atoms` can only negate tables already in it and must keep the remaining join graph connected.

The skew is visible even at `.1`, where each workload has 40 queries with exactly one negated atom. `added_negation` negates `votes` 10 times but `users` and `badges` only 3 times each. `negate_existing_atoms` negates `comments` 12 times but `users` only twice and `badges` once. Some of that is structural: `users` is already present in 31 of the 40 bases, so it can be added to at most nine. Some comes from the generators: the added workload balances **templates**, not tables, and the existing workload breaks ties between equally long valid sequences by `FROM` order.

I’d keep the same bases and validity rules, but make **physical-table coverage at each emitted negation depth** a soft target. Balance tables first and templates second in `added_negation`; in `negate_existing_atoms`, use coverage to choose among equally long valid sequences. Measure coverage in the emitted queries, not just where each atom is introduced, because early atoms carry forward into later variants.

For a head-to-head comparison, report results separately by negation depth and, where there’s enough overlap, by table. Also report anti-join selectivity and empty-result rates: equal table counts alone won’t make the workloads equally difficult.

**User:**

Ok. Then adjust the scripts accordingly

**Copilot:**

I’ll keep the shared base queries and validity rules, and change how each generator chooses among eligible negation sequences.

**Copilot:**

Updated both generators and regenerated the workloads. They now favor more even **physical-table coverage at each negation depth**, counting atoms carried forward from earlier levels. `added_negation` uses template balance as a secondary criterion; `negate_existing_atoms` balances only among equally long sequences that preserve the existing join constraints.

At depth 1, each eligible table in `added_negation` now appears **6–7 times**. In `negate_existing_atoms`, every table except `tags` appears **5–6 times**; `tags` appears once. The 40 shared base queries and all query IDs are unchanged, but some derived queries changed under the same IDs, so old and new benchmark results shouldn’t be matched by ID alone.

**User:**

Run the scripts and give me a statistic for both query workloads how many times each table is negated before and after the changes

**Copilot:**

I reran both generators. The table shows how many times each physical table appears in a negated atom across the emitted queries. An atom carried forward to a later depth counts again there; equivalent SQL rewrites are not counted separately.

| Table | `added_negation` before → after | `negate_existing_atoms` before → after |
|---|---:|---:|
| `badges` | 53 → 72 | 11 → 19 |
| `comments` | 86 → 72 | 29 → 22 |
| `postHistory` | 71 → 76 | 31 → 26 |
| `postLinks` | 94 → 75 | 10 → 12 |
| `posts` | 0 → 0 | 27 → 25 |
| `tags` | 0 → 0 | 2 → 2 |
| `users` | 21 → 33 | 14 → 22 |
| `votes` | 75 → 72 | 30 → 26 |
| **Total** | **400 → 400** | **154 → 154** |

`added_negation` now has **72–76 occurrences per eligible table** except `users`, which can only be added to nine base queries. In `negate_existing_atoms`, the change redistributes exposure across depths: **the number of times each table is introduced stayed the same**, but the order changed how often each table carries forward.

**User:**

Why are posts and tags never negated for added_negation? And why is tags only negated 2 times in negate_existing_atoms?

**Copilot:**

**`added_negation`:** Every base query contains `posts AS p`, and the generator only adds negated atoms for tables absent from the base. That makes `posts` ineligible. `tags` is absent from 39 of the 40 bases, but the generator has no `tags` template, so it’s never considered.

**`negate_existing_atoms`:** Only one of the 40 base queries contains `tags`: query `17.0`, which joins it through `p.Id = t.ExcerptPostId`. The generator negates `tags` at `17.1` and carries that same atom forward to `17.2`. So the count of **2** comes from **one negated atom in one base-query family**, not two distinct negations.

**User:**

Can you make both scripts standalone and also not make the query selection hard coded in negate_existing_atoms, but implement the same method for choosing the base queries?

**Copilot:**

I’ll extract the common code into a shared module so both entry points can run independently and use exactly the same base-query selector.

**Copilot:**

Both generators now run independently without importing each other. They use the same `negation_common.py` module to select base queries directly from `stats_CEB.sql`, replacing the hard-coded line numbers in `negate_existing_atoms`.

The shared selector picks 40 eligible queries: 1 with two relations, 19 with three, and 20 with four, using round-robin selection across relation sets within each size. With the current source file, both workloads and their negation counts are unchanged.

**User:**

How does the negate_existing_atoms workload generator choose the atoms to negate?

**Copilot:**

`negate_existing_atoms` chooses the **longest valid sequence of existing relation aliases** for each base query. At every step, a candidate can be negated only if at least one positive alias remains, the positive join graph stays connected, the candidate still joins to a positive alias, and no original join connects two negated aliases. The search tries all valid orders rather than greedily taking the first eligible alias.

When several sequences are equally long, the generator chooses among them to reduce skew in **physical-table counts at each negation depth** across the workload. It counts carried-forward atoms too: `.1` negates the first alias, `.2` negates the first two, and so on. For example, `17.1` negates `tags`, and `17.2` keeps that negation and adds `votes`.

**User:**

So if I imagine a join tree, it always chooses the longest path up the tree that can be negated. Why does it not choose multiple leaves instead? Just answer, you do not need to change the code

**Copilot:**

It **does choose multiple leaves**. “Longest sequence” means the most aliases it can negate one at a time, not the longest path through the join graph.

For example, query `17` has the join graph `tags — posts — votes`. The generator negates `tags` first, then `votes`, leaving `posts` positive. Both leaves can be negated because they don’t join to each other, and the remaining positive graph stays connected. It **can’t** move from a negated leaf up to its neighbor: that would put both ends of a join in the negated set.

**User:**

I want to use all base queries for negate_existing_atoms and added_negation. Can you adjust the scripts accordingly?

**Copilot:**

I’ll add templates that can use post or user keys from the base query, then regenerate both workloads and compare their per-table counts.

**Copilot:**

Both workloads now use **all 146 CardEst base queries**, up from 40, and every base has at least one negated variant. `added_negation` now uses post or user keys from other tables when `posts` is absent, and adds templates targeting `posts` and `tags`. It generates **638 queries**; `negate_existing_atoms` generates **568 queries per SQL form** under the same join constraints as before.

| Negated table | `added_negation` before → after | `negate_existing_atoms` before → after |
|---|---:|---:|
| `badges` | 72 → 153 | 19 → 145 |
| `comments` | 72 → 134 | 22 → 149 |
| `postHistory` | 76 → 151 | 26 → 154 |
| `postLinks` | 75 → 166 | 12 → 127 |
| `posts` | 0 → 134 | 25 → 77 |
| `tags` | 0 → 166 | 2 → 14 |
| `users` | 33 → 82 | 22 → 61 |
| `votes` | 72 → 144 | 26 → 153 |
| **Total** | **400 → 1,130** | **154 → 880** |

These counts include atoms carried forward into deeper variants but don’t count equivalent SQL rewrites separately. **At depth 1**, all eight tables appear **18–19 times** in `added_negation`. In `negate_existing_atoms`, seven tables appear **20–21 times** each; `tags` appears **5 times**, once for every base that contains it. Deeper levels are less even because each base has a different set of eligible negations.

**User:**

Why users negated less than the other tables for added_negation and why are tags, posts and users negated less than the others in negate_existing_atoms?

**Copilot:**

**`added_negation`:** `users` is already present in 118 of the 146 base queries, and the generator only adds negated atoms for tables absent from the base. That leaves just **28 eligible bases**. Even if `users` were placed first in all 28, so it carried forward into every later variant, it could contribute at most **92 occurrences**. The generated workload has **82**.

**`negate_existing_atoms`:** `tags` appears in only **5 bases** and is negated first in all five, yielding **14 occurrences** after carry-forward. `posts` and `users` are common, but they often connect other tables. Negating them can disconnect the remaining positive joins or prevent a longer valid sequence. Of the **105** bases containing `posts`, only **32** have a longest valid sequence that negates it. For `users`, it’s **29 out of 118**. The balancer can choose among valid sequences, but it can’t override those constraints.

