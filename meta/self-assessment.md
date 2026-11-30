# Self-assessment against the grading rubric

Assessment of `final-report/II2202-final-report.tex` as of 30 November 2026 (commit after `c3968e8`), against the criteria in `grading-rubric.md`. The levels are our own estimates to guide revision, not predicted grades; the mentor grades. Update this file after each revision round.

## Summary

| # | Criterion | Estimated level now | Main gap | Reachable with the actions below |
|---|---|---|---|---|
| 1 | Problem, questions, related work | C | Related work summarized rather than synthesized; novelty only stated | B |
| 2 | Methodology, design, execution | B | Some modelling choices not justified against alternatives | A–B |
| 3 | Results, analysis, discussion, validity | B–C | Discussion compressed; alternative explanations only partly examined | B |
| 4 | Scientific writing and presentation | C, with a compliance risk | Text drafted by an AI tool; sections unbalanced (Method 2,776 words, Results 860, Discussion 761) | B, after our own rewrite |
| 5 | Process and use of feedback | C (evidence not yet in the report) | Response to the proposal feedback not documented | B |
| 6 | Ethics, society, sustainability | C | Brief and partly generic; little on trade-offs and mitigation | B |
| 7 | Seminar and oral examination | Individual; not assessable yet | Command of the simulator code and statistics | Preparation |
| 8 | Opposition | Individual; not assessable yet | — | Preparation |

Overall, the report currently reads as a C-level project with a strong method. A B is realistic if criteria 1, 4 and 6 move up. The AI-use issue under criterion 4 is not a quality question but a requirement: it must be fixed before submission, whatever the grade.

## 1. Research problem, questions, theory, and related work — estimated C

Strengths:
- RQ1, RQ2, H1 and H2 are stated precisely and derive from the aim; the proposal feedback on too many RQs was addressed (five RQs reduced to two)
- The gap is stated: methods are rarely compared under the same scenario and failures, including the loss of the coordinator

Gaps against A:
- Related work (Section 1.2) lists studies one by one; it does not compare their findings or show where they disagree about centralized versus market-based robustness
- The literature is not used to justify specific choices: why a consensus-based auction (Choi et al.), why one task per drone, why heartbeat-based detection, why a range-limited station
- Only 15 references, mostly from the research plan; nothing recent on drone-swarm task allocation under communication loss
- H2 is not linked to a source that predicts it

Actions:
- Rewrite Section 1.2 as a synthesis organized by question (efficiency of centralized vs market-based; robustness to robot loss; robustness to coordinator or link loss), ending in the gap
- Add three to five recent, verified sources on decentralized allocation under communication constraints (for example the CBBA line of work after Choi et al.) and connect each to a design choice

## 2. Research methodology, design, and execution — estimated B

Strengths:
- Paired design with shared seeds, pilots, a power analysis for the number of seeds, factorial models with interactions (addresses the proposal feedback), aligned-rank fallback with residual checks, Holm correction, effect sizes with intervals
- A sensitivity study, a second experiment whose analyses were fixed before it ran, a regression check that the new code reproduces the first batch, and code, data and configuration hashes for reproducibility
- Alternatives considered at the level of the design (physical tests, analytical model), deviations from the plan listed

Gaps against A:
- Several modelling choices are stated rather than justified against alternatives: lossless and instant messages, a station without relaying, the station position and ranges, the target layout, the timeout, one task per drone
- The station range is a modelling choice that drives the strongest result; the report says so, but does not explain why the chosen ranges are realistic for FPV links
- The 200-drone runs announced for the presentation are not done

Actions:
- Add a short paragraph that motivates the communication and station model and names the main alternative for each choice (relaying, packet loss, task bundles)
- Either run the 200-drone simulations or state clearly that they are out of scope

## 3. Results, analysis, discussion, validity, and conclusions — estimated B–C

Strengths:
- Quantitative results with uncertainty and effect sizes; hypotheses answered explicitly, including where they are not supported
- Observations kept in Results and interpretation in Discussion; RQ2 split into drone loss and coordination failure
- Validity addressed (internal, construct, statistical, external)

Gaps against A:
- The discussion is compressed by the page limit; several explanations are stated as "probably" or "a likely reason" without a check (the 0.4 s planning interval, targeted versus random failure)
- An alternative explanation for the station-range result is not examined: it depends on how the centralized fallback behaves out of range, which is our design
- The communication cost is reported but not weighed against the robustness gain (for example, energy or bandwidth of an FPV link)
- No comparison of the effect sizes with numbers reported in prior work

Actions:
- Test at least one stated explanation with existing data (for example, mission time against the planning interval, or idle time per drone)
- Add a paragraph on the fallback-design explanation and on what would change with relaying
- Win space for this by moving method detail to the appendix (see criterion 4)

## 4. Scientific writing and written presentation — estimated C, with a compliance risk

Strengths:
- Template structure followed; main text within 10 pages; figures, tables and diagrams integrated and referenced; consistent notation

Gaps against A:
- **The report text was drafted with an AI tool from our results.** The course does not allow auto-generated text in submissions and treats it as plagiarism. The text must be rewritten by us; the AI tool may then only be used through the prescribed language prompt
- Unbalanced sections: the Method takes about half the main text, while the rubric rewards a discussion that critically examines the results
- Dense, number-heavy paragraphs in Results; some sentences shortened to fit the page limit read abruptly

Actions:
- Rewrite every section in our own words, using the figures, tables and result files as material; then use the prescribed language prompt where helpful
- Move parameter-level method detail (Numba benchmark, pilot details, metric list) to the appendix to make room for discussion

## 5. Research process and use of feedback — estimated C (evidence missing from the report)

Strengths:
- The proposal feedback was acted on: five RQs reduced to two with metrics as measures; factorial ANOVA with interactions instead of averaged pairwise tests; the number of seeds justified by a pilot power analysis (40 instead of 30)
- Mid-course decisions that strengthened the work: harsher failures after the first results favoured the centralized strategy; the second experiment's analysis fixed before it ran; all four station ranges kept instead of choosing one; Andy's review of the draft (milestone wording, noise seeds, RQ2 split, sensitivity wording) applied
- All deviations from the plan are listed with reasons

Gaps against A:
- None of this is visible in the report; the rubric rewards being able to explain why changes were made and why suggestions were rejected

Actions:
- Add two or three sentences (Method 2.1 or the appendix of deviations) on how the proposal feedback shaped the design
- Keep a short log of mentor and peer feedback on the draft and our response, for the self-reflection and the seminar

## 6. Ethics, societal aspects, and sustainability — estimated C

Strengths:
- Dual use named and connected to a scoping choice (civilian inspection tasks, no weapons or countermeasures, targeted failure not modelled as an attack); no human participants; small computing footprint

Gaps against A:
- Brief and partly generic; the dual-use risk is judged low without an argument that follows from our own results
- Our main finding (robustness to a lost or jammed coordinator) is exactly what makes swarms harder to stop; this trade-off is not discussed
- Sustainability is limited to compute; the 10–130 times higher communication load has an energy cost on small drones that is not discussed
- No mitigation measures (release terms, scope of the published code)

Actions:
- Connect the dual-use discussion to the coordination-failure result, and discuss mitigation and the decision to publish the code
- Add the energy and spectrum cost of decentralized communication as a sustainability trade-off

## 7 and 8. Seminar, oral examination, and opposition — individual

- Both of us must be able to explain the simulator, the auction protocol, the station model, the failure schedule, and the statistics (aligned rank transform, Holm correction, effect sizes) without notes; the course states that code written with AI help must be fully explainable
- Prepare answers to the likely hard questions: why the station has no relaying, why one task per drone, why the decentralized workload is uneven, whether the station-range result is an artefact of the fallback design, why the first experiment's centralized failure cost is sometimes negative
