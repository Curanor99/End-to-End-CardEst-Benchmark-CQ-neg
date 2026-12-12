## Look at the custom query workloads I generated for added_negation and negate_exi

_2026-11-20 12:13 · 12 messages_

**User:**

Look at the custom query workloads I generated for added_negation and negate_existing_atoms. I want to make up a third workload called negate_central_atom where the twenty shortest base queries are used from #file:stats_CEB.sql and then the most central atom is identified in the Join Tree and negated. This should be done using NOT EXISTS. Also add the conjunctive query form in a separate file and save all the artifacts similar to the other query workloads with the base query first with <id>.0 and then the one that contains the negation after that with <id>.1.

**Copilot:**

I’ll check how the existing workloads store their SQL and conjunctive queries, then use the same layout for `negate_central_atom`.

**Copilot:**

The selection yields six two-atom queries and fourteen three-atom queries. For the three-atom queries, removing the highest-degree atom leaves two outer relations with no join between them. I’ll preserve that behavior rather than add a join that would change the negation’s meaning.

**Copilot:**

Created `workloads\cardest_workload_and_protocol\cardest_negate_central_atom` with 20 query pairs. Both `not_exists.sql` and `cq.txt` use `id||query` format, with the original `<id>.0` immediately followed by its negated `<id>.1`. The folder also includes `manifest.csv`, the generator, and regeneration instructions.

The workload selects bases by atom count, then SQL length. Each variant negates the atom with the most direct join neighbors, breaking ties by `FROM` order. Its original filters and joins move into one correlated `NOT EXISTS`. No new joins are added, so removing the central atom can leave a Cartesian product in the outer query.

**User:**

Look at my thesis. What I want to do with this new workload is to show that although nest-set width low (or 1), relational database systems struggle to evaluate them when the negated atom is in the middle. Do you think the workload currently achieves that?

**Copilot:**

**Yes as a stress test; not yet as a controlled demonstration that negation in the middle is the cause.** All 14 genuinely central variants have nest-set width 1 under the thesis’s hypergraph definition, using the filtered, projected atoms in `cq.txt`. Their hypergraph is `{{x}, {x,y}, {y}}`, so either variable can be eliminated first as a singleton. The other six variants have only two atoms, so neither atom is in the middle; report those separately.

A DuckDB 2.0.0 pilot shows the behavior you’re looking for. With 10,000 rows from each outer relation, `9.1` took about **4.3 s**, and its plan passed **100 million candidate pairs** to the anti-join. An equivalent count that subtracts matching pairs from the total computed the **same result in 0.79 s**. That is stronger evidence than comparing `9.1` with `9.0`: the rewrite preserves bag-count semantics, while the original positive query counts a different set of rows. This is one pilot, not yet a result for the full workload or PostgreSQL.

For **RQ2**, keep the positive baseline, but add a leaf-negated variant from each of the same 14 bases and record actual intermediate row counts alongside runtime on both engines. For the strongest cases, include the equivalent count rewrite to show that enumerating the pairs was avoidable. Frame the conclusion as **“width-one query structure does not guarantee efficient execution of a direct SQL bag count,”** not as a contradiction of the Boolean CQ¬ tractability result in §3.3. If you want to make the claim about Boolean evaluation itself, benchmark `SELECT EXISTS (...)` separately.

**User:**

I think I can use the other query workloads for the comparison between when leaves are negated and when central atoms are negated. What do you think?

**Copilot:**

Yes. For **RQ2**, use `negate_existing_atoms` as the leaf-negation comparison. It already gives you **10 matched three-atom pairs**: source IDs `7, 9, 17, 18, 19, 81, 89, 92, 93, 94`. Compare `.1` from each workload’s `not_exists.sql` for the same source ID. This holds the base query, SQL representation, and number of negated atoms fixed. Exclude `6.1`: it has only two atoms, and both workloads negate the same one. `added_negation` is a separate comparison because it adds a predicate without removing an atom from the positive join.

Report **paired runtimes and actual intermediate row counts**. The variants are not semantically equivalent: the leaf variant keeps the positive join connected, while the central variant disconnects it; the negated table and selectivity can also differ. That makes the pairs useful for showing **whether and how central negation leads to larger intermediates in this workload**, not for claiming that position alone explains every slowdown.

**User:**

Do you think it would make sense to change the central negation workload so that the queries would have to contain at least 3 atoms?

**Copilot:**

Yes. I’d require **at least three atoms** for `negate_central_atom`. A two-atom join has no middle: both atoms are leaves, so those six cases don’t test what the workload is meant to measure. Keep them out of the central-negation results.

With your current ranking, the cutoff would give you **20 three-atom queries**. Each has a unique center, and **12** already have a matched leaf-negated variant in `negate_existing_atoms`. Use those 12 for the paired comparison and all 20 to characterize how the engines handle central negation.

**User:**

Change the used base queries so that not the 20 shortest are used, but that the 20 shortest that contain at least 3 atoms are used

**Copilot:**

`negate_central_atom` now selects the **20 shortest base queries with at least three atoms**, keeping the existing ranking by atom count, then SQL length. All 20 selected queries have exactly three atoms.

Regenerated `not_exists.sql`, `cq.txt`, and `manifest.csv`. Each base `<id>.0` still immediately precedes its central-negation variant `<id>.1`.

