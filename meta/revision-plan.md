# Revision plan for the final report

Actions from `self-assessment.md`, to be tackled one at a time. Tick an item when it is done and note where it landed.

## 5. Research process and use of feedback

- [ ] Collect all feedback received: proposal (Nadia, `Research proposal feedback.md`), research plan, video presentation, peer feedback, first draft, Andy's review of the draft. Partly done: proposal feedback, Andy's review and our own design decisions are in; the Canvas feedback is still missing
- [x] Point from Method 2.1 to the appendix, in one sentence (kept short by choice)
- [x] Appendix C table: source, feedback, our response, section (10 entries). Add Canvas feedback, and any suggestion we did not follow with the reason, when available
- [ ] Keep a running feedback log for the seminar and the self-reflection

## 1. Research problem, questions, and related work

- [ ] Rewrite Section 1.2 from the outline in `related-work-outline.md`, as a synthesis organized by question
  - 30 November: an AI-written draft of Section 1.2 is in the report (marked with a TODO comment); the authors must rewrite it in their own words and check its claims against the full papers (efficiency; robustness to robot loss; robustness to coordinator or link loss), ending in the gap (structure agreed 30 November: setting in one or two sentences; efficiency; recovery from robot failure; coordinator and link failure; gap)
- [x] Add three to five recent, verified sources on decentralized allocation under communication constraints (six added: Chakraa 2023, Zitouni 2020, Peng 2024, Raja 2022, Otte 2020, Katikaridis 2025; Tavares 2023 dropped). Search done with Claude (option B): shortlist and reading-notes table in `literature-search.md`; abstracts of papers 1, 2, 3, 5 and 7 to be provided; read papers 1–4 first
- [ ] Word the gap around Katikaridis et al. (2025), the closest centralized-versus-decentralized comparison found
- [ ] Link the literature to design choices: consensus-based auction, one task per drone, heartbeat detection, range-limited station
- [ ] Ground H2 in a source that predicts it
- [x] Decision (30 November): hypothesis 2 stays as written; the limited-station result is presented as a planned extension beyond it
- [ ] Align the background with the scope: Section 1.1 calls FPV links lossy, the model assumes lossless messages

## 2. Methodology

- [ ] Justify the communication and station model against alternatives (relaying, packet loss, task bundles)
- [ ] Explain why the station ranges are realistic for FPV links
- [ ] Decide on the 200-drone runs: optimize and run, or declare out of scope

## 3. Results, analysis, and discussion

- [ ] Check at least one stated explanation with existing data (planning interval, idle time per drone, targeted versus random failure)
- [ ] Discuss whether the station-range result depends on the centralized fallback design, and what relaying would change
- [ ] Weigh the communication cost against the robustness gain
- [ ] Compare effect sizes with numbers from prior work where possible
- [ ] Reword Section 4.1: hypothesis 2 is supported for coordinator loss; the limited-station result goes beyond hypothesis 2 (replace "H2 is therefore supported for failures of coordination")

## 4. Scientific writing

- [ ] Rewrite every section in our own words (blocking: required by the course AI rules)
- [ ] Rebalance: move parameter-level method detail to the appendix, give the space to the discussion
- [ ] Use only the prescribed language prompt for AI feedback on our text
- [ ] Update the AI-use section and add the appendix with the actual use of AI tools
- [x] Remove draft wording: "For the final version, we will run 200-drone simulations" (Section 4.4) and the yellow notes once settled (removed 30 November; the 200-drone decision above is still open)
- [ ] Expand the conclusion (54 words) with what was established and why it matters
- [ ] Resolve the placeholder "[URL to be added]" (Section 2.4) and the TODO on the Holm (1979) reference (URL done 30 November: repository link; consider changing "We will publish" to past tense; Holm TODO still open)
- [ ] Reword the sensitivity sentence in Section 3.3: it says the study "mostly confirmed" the main results, but its failure costs favour the decentralized auction in every variant (TODO comment in the source)

## 6. Ethics, societal aspects, and sustainability

- [ ] Connect dual use to the main finding: robustness to a lost coordinator also makes swarms harder to stop
- [ ] Discuss mitigation and the decision to publish the code
- [ ] Add the energy and spectrum cost of decentralized communication as a sustainability trade-off

## 7 and 8. Seminar, oral examination, and opposition

- [ ] Both authors can explain the simulator, the auction, the station model, the failure schedule, and the statistics without notes
- [ ] Prepare answers to likely hard questions (see `self-assessment.md`)
- [ ] Update the slides once the report is rewritten
