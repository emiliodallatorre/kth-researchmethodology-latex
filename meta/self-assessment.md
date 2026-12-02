# Self-assessment against the grading rubric

Assessment of `final-report/II2202-final-report.tex` against the criteria in `grading-rubric.md`, made with the `assess-report` skill. The levels are our own estimates to guide revision, not predicted grades; the mentor grades.

The report source was split into separate files on 2 December 2026 without changing its content. This structural revision does not address the rubric issues below; pagination has not been rechecked.

On 2 December 2026, the bibliography was migrated to BibTeX using the same sources and citation keys. The assessment and page metrics below predate that change; pagination has not been rechecked.

On 2 December 2026, the author confirmed that the Section 1.2 claims attributed below to abstract-only checks had been checked against the full papers. Section 1.2 was also edited for style; the assessment below predates these changes.

- **Date:** 30 November 2026
- **Commit:** `8e8d757` on branch `fix/grading-fixes`
- **Previous assessment:** 30 November 2026, commit `1467962`

## Metrics

| Metric | Value |
|---|---|
| Main text | 10 pages (references on page 12; page 11 about three quarters full), 4,924 words; abstract 280 words |
| Words per section | Introduction 1,036, Method 2,314, Results 811, Discussion 703, Conclusion 54 |
| Selected subsections | Related work 573, AI use 35, Validity 164, Ethics 120, Implications 75 |
| Sources | 20 in the bibliography, all cited; 7 published since 2020; 1 without a year (software) |
| Main-text figures and tables | 3 figures (including 2 TikZ diagrams), 2 tables (results, AI use) |
| Appendices | Parameters, deviations, feedback and response (10 rows), supplementary results, sensitivity |
| AI-use appendix | Missing |
| Open markers | 0 yellow notes, 3 TODO comments (Section 1.2 claims, sensitivity sentence, Holm reference), 5 hedges |

## Summary

| # | Criterion | Previous | Now | What matters most |
|---|---|---|---|---|
| 1 | Problem, questions, related work | C | B–C | Section 1.2 rewritten by question and linked to design choices; claims still checked against abstracts only |
| 2 | Methodology, design, execution | B | B | Unchanged; communication and station model still not justified against alternatives |
| 3 | Results, analysis, discussion, validity | B–C | B–C | Unchanged; the sensitivity sentence contradicts its own table, and the communication result contradicts the cited literature without comment |
| 4 | Scientific writing and presentation | C | C | Draft wording removed; 54-word conclusion and the AI-use section remain |
| 5 | Process and use of feedback | B–C | B–C | Unchanged; Canvas feedback and rejected suggestions still missing |
| 6 | Ethics, society, sustainability | C | C | Unchanged; 120 words, partly generic |
| 7 | Seminar and oral examination | Individual | Individual | See the preparation list below |
| 8 | Opposition | Individual | Individual | — |

**Overall estimate: C.** Most criteria are at C or B–C with method at B, and none is significantly worse. A B needs criteria 3, 4 and 6 to reach B and criterion 1 to be confirmed at B; the compliance issues below must be fixed in any case.

## Compliance (blocking, independent of level)

- **AI-use disclosure:** Section 2.5 and Table 2 list only code writing and proofreading. The actual use now also includes an AI-assisted literature search (`literature-search.md`), the outline of Section 1.2, and an AI-written draft of Section 1.2 (its own TODO comment says so). The disclosure is therefore inaccurate, not only incomplete, and the required appendix with details is still missing
- **Markers:** three TODO comments remain: the Section 1.2 claims to check against the full papers, the sensitivity sentence in Section 3.3, and the Holm (1979) reference. The URL placeholder is resolved
- **Page limit:** met (10 pages), with about 14 lines to spare; every addition below must be paid for by cuts, mainly in the Method (2,314 words)

## 1. Research problem, questions, theory, and related work — B–C (up from C)

Deciding descriptor (C, reaching towards A): related work is now partly "critically synthesized and used to justify the investigation and the chosen method" (A), but "the novelty is only partially demonstrated" and "some choices are only partly motivated" (C).

Evidence for:
- Section 1.2 (573 words) is organized by question: setting, efficiency of the allocation families, recovery from robot failure, coordinator and link failure, gap
- The literature now justifies design choices: "We therefore let each drone hold one task at a time"; "our heartbeat and lease mechanisms follow this idea" (MURDOCH); "this is why we use a consensus-based auction where the coordinator can be lost"; metrics "Following common evaluations"
- Seven sources since 2020 (Chakraa, Zitouni, Peng, Raja, Otte, Aziz, Katikaridis); the gap is stated as "we found few", and contrasted with Katikaridis et al. (2025)
- RQ1, RQ2 and H1 follow from paragraph 1; the open question at the end of paragraph 2 ("whether decentralization recovers faster from the loss of a robot, or mainly avoids depending on a coordinator") sets up the main finding well

Evidence against:
- Claims from Chakraa, Zitouni, Raja, Otte and Peng were checked against abstracts only (TODO in Section 1.2); a wrong claim would weaken the criterion more than a thin section
- **New:** Section 1.2 cites Dias et al. for market-based methods having "lower computation and communication costs", while Section 4.1 reports 10 to 130 times more data for the decentralized auction and says this "agrees with the trade-off … in the literature" citing the same source. The two statements contradict each other
- The synthesis is still mostly additive: it rarely says how strong the evidence of each source is (simulation or hardware, which failures) or where sources disagree
- H2 is not grounded in a source that predicts it; Peng et al. only "present" robustness as a benefit
- The limited station is not motivated in Section 1.2 or 1.3 as a planned extension beyond H2, as decided on 30 November
- Section 1.1 still says FPV links "are lossy", while the model assumes lossless messages

Blocks B: verify the abstract-only claims against the full papers, resolve the Dias contradiction, and motivate the limited station as an extension; Section 1.1 should match the scope.

Change since last assessment: the gaps "summarized rather than synthesized", "only 2 of 15 sources since 2020" and "literature not used to justify design choices" are largely closed.

## 2. Research methodology, design, and execution — B (unchanged)

Deciding descriptor (between A and C): the method is "appropriate" and "carried out competently" (C) and largely meets A's "systematic and sufficiently transparent to support reproducibility", but "some choices are weakly justified" and "alternatives are not fully considered" (C).

Evidence for:
- Paired design with shared seeds; pilots; power analysis for 40 seeds; factorial ARTool models with interactions; Holm correction; effect sizes with intervals (Section 2.4)
- Second experiment with analyses fixed before it ran; configuration hashes and clean-code provenance (Sections 2.3 and 2.4)
- Design-level alternatives (physical tests, analytical model) in Section 2.1; one task per drone is now justified from the literature (Section 1.2); deviations listed (Appendix B)

Evidence against:
- Lossless instant messages, a station without relaying, its position, and the target layout are stated rather than justified against alternatives; Section 1.2 itself cites Raja and Otte on lossy links, which makes the lossless choice more visible
- The station ranges (15 to 25 units) are not related to anything physical; the report calls them "a modelling choice"
- The 200-drone runs are no longer announced, but Table 6 still benchmarks 200 drones without saying why, and Appendix B does not record the decision

Blocks A: justification of the communication and station model against alternatives, with the lossless assumption explicitly argued.

Change since last assessment: the 200-drone promise was removed from the main text; the decision is not yet recorded.

## 3. Results, analysis, discussion, validity, and conclusions — B–C (unchanged)

Deciding descriptor (C): "Results are appropriately presented and generally analyzed correctly, but the analysis is more descriptive than deep … some interpretations are insufficiently examined, and/or uncertainty and limitations receive limited treatment."

Evidence for:
- Effect sizes, intervals and Holm-corrected tests; observations in Section 3, interpretation in Section 4
- H1 and H2 answered explicitly, including where they are not supported; RQ2 split into drone loss and coordination failure (Section 4.1)
- Validity covers internal, construct, statistical and external aspects (Section 4.2)

Evidence against:
- Explanations are stated but not tested, although the trial data hold the fields to test them (for example `completion_steps`, `workloads`, `outbids`, `recovery_latency`): "A likely reason … is that the station plans only every 0.4 s"; targeted failures were not worse "probably because the swarm is fully connected"
- "H2 is therefore supported for failures of coordination" (Section 4.1) still covers the limited station, which H2 did not predict
- **New:** "The sensitivity study … mostly confirmed the main results" (Section 3.3) is not supported by Table 7: the decentralized auction has the lower failure cost in every variant, the opposite of the main experiment; with 10 seeds the intervals (up to ±9.2%) make this comparison inconclusive, which the text should say
- **New:** the communication result is presented as agreeing with Dias et al., which Section 1.2 cites for the opposite claim (see criterion 1); a surprising result is hidden instead of discussed
- Whether the station-range result depends on the centralized fallback design is not examined; the communication cost is not weighed against the robustness gain
- Validity is 164 words

Blocks B: correct the sensitivity sentence and the Dias comparison, test at least one explanation with existing data, and state the H2 conclusion in proportion to what was pre-specified.

Change since last assessment: none closed; two new problems found.

## 4. Scientific writing and written presentation — C (unchanged)

Deciding descriptor (C): "The report is generally understandable and contains the expected parts … following the provided template and length requirements … but the presentation may occasionally be verbose, awkward, insufficiently integrated, or imprecise."

Evidence for:
- Template structure; figures, tables, TikZ diagrams and appendices are referenced and integrated
- Draft wording and yellow notes are gone; the repository link replaces the placeholder

Evidence against:
- Unbalanced sections: Method 2,314 words against Results 811 and Discussion 703
- The conclusion has 54 words and no statement of significance
- Section 2.3 says "We will publish the code" next to a link to a repository that already exists
- The AI-use section (35 words) and its table do not describe the actual use (see compliance)

Blocks B: rebalanced sections, a conclusion that states what was established and why it matters, and an accurate AI-use section.

Change since last assessment: the gap "stale draft wording in Implications" is closed.

## 5. Research process and use of feedback — B–C (unchanged)

Deciding descriptor (C, reaching towards B): "Important feedback was taken into account, and the project improved meaningfully during the course … major issues raised by teachers or peers were normally addressed."

Evidence for:
- Appendix C lists ten items with source, response and section, pointed to from Method 2.1
- The literature search is documented with queries and dates (`literature-search.md`), which supports the process outside the report

Evidence against:
- Feedback from Canvas (research plan, video, peers, first draft) is not yet included
- No suggestion that we chose not to follow is listed with a reason, which A explicitly values
- The second-round changes (related-work rewrite, hypothesis 2 decision) are not yet in Appendix C

Blocks B: the complete feedback record, including any rejected suggestion with its motivation.

Change since last assessment: none.

## 6. Ethics, societal aspects, and sustainability — C (unchanged)

Deciding descriptor (C): "Relevant ethical, societal, and sustainability issues are identified and appropriately discussed, although the treatment may be relatively brief, generic for the topic area, or only partly integrated with the rest of the investigation."

Evidence for:
- Dual use named and tied to a scoping choice; no participants; small computing footprint (Section 4.3)

Evidence against:
- 120 words; the military-transfer risk is judged low without an argument from our results
- The main finding (robustness to a lost or out-of-range coordinator) also makes swarms harder to stop; not discussed
- The 10 to 130 times higher communication load has an energy and spectrum cost; not discussed
- No mitigation measures (publication terms, scope of the released code)

Blocks B: connect dual use to the main finding, discuss mitigation, and add the communication-energy trade-off.

Change since last assessment: none.

## 7 and 8. Seminar, oral examination, and opposition — individual

Both authors must be able to explain and defend, without notes:
- the simulator: dynamics and damping, sensing and fusion, the auction table, leases and epochs, the station model and fallback, failure injection
- the statistics: aligned rank transform, why it replaced the parametric ANOVA, Holm correction, Cohen's d and rank-biserial effect sizes
- every source in Section 1.2, from the full paper: what it showed, how, and why we cite it
- why the decentralized auction used more data although the literature expects market-based methods to communicate less
- why H2 is supported for coordinator loss, and why the limited station is an extension beyond it
- whether the station-range result is an artefact of the fallback design, and what relaying or lossy links would change
- why the sensitivity study shows the opposite failure-cost ranking to the main experiment
- how AI tools were used for code, literature search and text, and how their output was verified

## History

| Date | Commit | C1 | C2 | C3 | C4 | C5 | C6 | Overall | Note |
|---|---|---|---|---|---|---|---|---|---|
| 2026-11-30 | `fac0b1e` | C | B | B–C | C | C | C | C | First assessment |
| 2026-11-30 | `1467962` | C | B | B–C | C | B–C | C | C | Feedback appendix added; four new gaps found |
| 2026-11-30 | `8e8d757` | B–C | B | B–C | C | B–C | C | C | Related work rewritten by question; Dias contradiction and sensitivity claim found |
