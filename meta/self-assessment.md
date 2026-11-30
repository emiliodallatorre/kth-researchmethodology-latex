# Self-assessment against the grading rubric

Assessment of `final-report/II2202-final-report.tex` against the criteria in `grading-rubric.md`, made with the `assess-report` skill. The levels are our own estimates to guide revision, not predicted grades; the mentor grades.

- **Date:** 30 November 2026
- **Commit:** `1467962` on branch `fix/grading-fixes`
- **Previous assessment:** 30 November 2026, commit `fac0b1e`

## Metrics

| Metric | Value |
|---|---|
| Main text | 10 pages (references on page 12), 4,889 words; abstract 280 words |
| Words per section | Introduction 835, Method 2,450, Results 811, Discussion 733, Conclusion 54 |
| Selected subsections | Related work 372, AI use 39, Validity 164, Ethics 120, Implications 90 |
| Sources | 15 in the bibliography, all cited; 2 published since 2020; 1 without a year (software) |
| Main-text figures and tables | 3 figures (including 2 TikZ diagrams), 1 table |
| Appendices | Parameters, deviations, feedback and response (10 rows), supplementary results, sensitivity |
| AI-use appendix | Missing |
| Open markers | 2 yellow notes, 2 TODO or placeholder markers, 6 hedges (probably, likely, may) |

## Summary

| # | Criterion | Previous | Now | What matters most |
|---|---|---|---|---|
| 1 | Problem, questions, related work | C | C | Related work still summarized rather than synthesized; H2 does not cover the second experiment |
| 2 | Methodology, design, execution | B | B | Unchanged; modelling choices still not justified against alternatives |
| 3 | Results, analysis, discussion, validity | B–C | B–C | H2 is extended after the fact to the limited station; explanations remain untested |
| 4 | Scientific writing and presentation | C, compliance risk | C, compliance risk | Text still AI-drafted; stale draft wording in Implications; 54-word conclusion |
| 5 | Process and use of feedback | C | B–C | Feedback now documented in Appendix C and pointed to from Method 2.1 |
| 6 | Ethics, society, sustainability | C | C | Unchanged; 120 words, partly generic |
| 7 | Seminar and oral examination | Individual | Individual | See the preparation list below |
| 8 | Opposition | Individual | Individual | — |

**Overall estimate: C.** Most criteria are at C with method at B; none is significantly worse. A B needs criteria 1, 3 and 6 to reach B, and the compliance issues below must be fixed in any case.

## Compliance (blocking, independent of level)

- **AI-generated text:** the report text was drafted with an AI tool; `revision-plan.md` records no rewritten section yet. The course does not allow auto-generated text in submissions
- **AI-use disclosure:** Section 2.5 lists only code writing and proofreading, which does not describe the actual use, and the required appendix with details is missing
- **Markers:** the placeholder "[URL to be added]" (Section 2.4) and a TODO comment on the Holm (1979) reference must be resolved before submission
- **Page limit:** met (10 pages)

## 1. Research problem, questions, theory, and related work — C (unchanged)

Deciding descriptor (C): "Some relevant literature is included and the project is reasonably positioned in relation to previous work, although parts may remain descriptive, the novelty is only partially demonstrated, or some choices are only partly motivated."

Evidence for:
- RQ1 and RQ2 are precise and derive from the aim (Section 1.3); two hypotheses with clear predictions
- The gap is stated at the end of Section 1.2: methods are rarely compared "under the same scenario and failures, including the loss of the coordinator itself"

Evidence against:
- Section 1.2 presents studies one by one (Reynolds, Olfati-Saber, Gerkey, Parker, Smith, MURDOCH, Choi) without comparing their findings; 372 words for related work
- Only 2 of 15 sources were published since 2020; nothing recent on allocation under communication constraints
- The literature is not used to justify design choices (consensus-based auction, one task per drone, heartbeat detection, station model)
- **New:** H2 (Section 1.3) predicts benefits "when the coordinator or a high-centrality drone fails"; it does not cover a station of limited range, which the second experiment tests and the discussion relies on
- **New:** Section 1.1 says FPV links "are lossy", while the model assumes lossless messages (Section 2.2); the framing and the scope do not match

Blocks B: a synthesized related-work section that motivates the design, and research questions and hypotheses that cover both experiments.

Change since last assessment: none.

## 2. Research methodology, design, and execution — B (unchanged)

Deciding descriptor (between A and C): the method is "appropriate" and "carried out competently" (C) and largely meets A's "systematic and sufficiently transparent to support reproducibility", but "some choices are weakly justified" and "alternatives are not fully considered" (C).

Evidence for:
- Paired design with shared seeds; pilots; power analysis for 40 seeds; factorial ARTool models with interactions; Holm correction; effect sizes with intervals (Section 2.4)
- Second experiment with analyses fixed before it ran; regression check against the first batch; configuration hashes and clean-code provenance (Sections 2.3 and 2.4)
- Alternatives at design level (physical tests, analytical model) in Section 2.1; deviations listed (Appendix B)

Evidence against:
- Lossless instant messages, a station without relaying, its position and ranges, the target layout and one task per drone are stated rather than justified against alternatives
- The station ranges are not related to realistic FPV link ranges
- The 200-drone runs are announced but not done

Blocks A: justification of the communication and station model against alternatives, and a decision on the 200-drone runs.

Change since last assessment: none.

## 3. Results, analysis, discussion, validity, and conclusions — B–C (unchanged)

Deciding descriptor (C): "Results are appropriately presented and generally analyzed correctly, but the analysis is more descriptive than deep … some interpretations are insufficiently examined, and/or uncertainty and limitations receive limited treatment."

Evidence for:
- Results report effect sizes, intervals and Holm-corrected tests; observations stay in Section 3, interpretation in Section 4
- H1 and H2 are answered explicitly, including where they are not supported; RQ2 is split into drone loss and coordination failure (Section 4.1)
- Validity covers internal, construct, statistical and external aspects (Section 4.2)

Evidence against:
- Explanations are stated but not tested: "A likely reason … is that the station plans only every 0.4 s"; targeted failures were not worse "probably because the swarm is fully connected"
- **New:** "H2 is therefore supported for failures of coordination" (Section 4.1) applies H2 to the limited station, which H2 did not predict; the conclusion should separate the pre-specified test from this extension
- The station-range result may depend on the centralized fallback design; this alternative explanation is not examined
- The communication cost is reported but not weighed against the robustness gain; no comparison with effect sizes from prior work
- Validity is 164 words

Blocks B: test at least one explanation with existing data, examine the fallback explanation, and state the H2 conclusion in proportion to what was pre-specified.

Change since last assessment: none.

## 4. Scientific writing and written presentation — C, with a compliance risk (unchanged)

Deciding descriptor (C): "The report is generally understandable and contains the expected parts … following the provided template and length requirements … but the presentation may occasionally be verbose, awkward, insufficiently integrated, or imprecise."

Evidence for:
- Template structure; 10-page limit met; figures, tables, TikZ diagrams and the appendix are referenced and integrated

Evidence against:
- AI-drafted text (see compliance)
- Unbalanced sections: Method 2,450 words against Results 811 and Discussion 733
- Number-dense Results paragraphs; sentences shortened to meet the page limit read abruptly
- **New:** Section 4.4 still says "For the final version, we will run 200-drone simulations", which is draft wording in the final report
- **New:** the conclusion has 54 words and no statement of significance

Blocks B: our own rewrite, rebalanced sections, and a conclusion that states what was established and why it matters.

Change since last assessment: none.

## 5. Research process and use of feedback — B–C (up from C)

Deciding descriptor (C, reaching towards B): "Important feedback was taken into account, and the project improved meaningfully during the course … major issues raised by teachers or peers were normally addressed."

Evidence for:
- Appendix C lists ten items with source, response and section: the three proposal comments (fewer RQs, interaction testing, number of seeds), four points from the internal review of the draft, and three own design decisions (radii after the pilot, the second experiment, keeping all station ranges)
- Method 2.1 points to it

Evidence against:
- Feedback from Canvas (research plan, video, peers, first draft) is not yet included
- No suggestion that we chose not to follow is listed with a reason, which A explicitly values
- Most process evidence (deadlines, seeking advice) is outside the report; it will come from the mentor's view and the self-reflection

Blocks B: the complete feedback record, including any rejected suggestion with its motivation.

Change since last assessment: the earlier gap "none of this is visible in the report" is closed.

## 6. Ethics, societal aspects, and sustainability — C (unchanged)

Deciding descriptor (C): "Relevant ethical, societal, and sustainability issues are identified and appropriately discussed, although the treatment may be relatively brief, generic for the topic area, or only partly integrated with the rest of the investigation."

Evidence for:
- Dual use named and tied to a scoping choice (civilian inspection tasks, no weapons, targeted failure not an attack); no participants; small computing footprint (Section 4.3)

Evidence against:
- 120 words; the military-transfer risk is judged low without an argument from our results
- The main finding (robustness to a lost or out-of-range coordinator) also makes swarms harder to stop; not discussed
- The 10–130 times higher communication load has an energy and spectrum cost; not discussed
- No mitigation measures (publication terms, scope of the released code)

Blocks B: connect dual use to the main finding, discuss mitigation, and add the communication-energy trade-off.

Change since last assessment: none.

## 7 and 8. Seminar, oral examination, and opposition — individual

Both authors must be able to explain and defend, without notes:
- the simulator: dynamics and damping, sensing and fusion, the auction table, leases and epochs, the station model and fallback, failure injection
- the statistics: aligned rank transform, why it replaced the parametric ANOVA, Holm correction, Cohen's d and rank-biserial effect sizes
- why H2 is supported for coordination failures although it was formulated before the limited station existed
- whether the station-range result is an artefact of the fallback design, and what relaying would change
- why the decentralized workload is uneven, and why the first experiment's centralized failure cost is sometimes negative
- how the code was written with AI tools and how it was verified

## History

| Date | Commit | C1 | C2 | C3 | C4 | C5 | C6 | Overall | Note |
|---|---|---|---|---|---|---|---|---|---|
| 2026-11-30 | `fac0b1e` | C | B | B–C | C | C | C | C | First assessment |
| 2026-11-30 | `1467962` | C | B | B–C | C | B–C | C | C | Feedback appendix added; four new gaps found |
