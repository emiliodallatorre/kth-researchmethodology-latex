# Revision plan for the final report

Actions from `self-assessment.md`, to be tackled one at a time. Tick an item when it is done and note where it landed.

## Order of work (updated 30 November, assessment at `8e8d757`)

Estimate now C (C1 B–C, C2 B, C3 B–C, C4 C, C5 B–C, C6 C). A B needs criteria 1, 3, 4 and 6 at B with none below C. The main text has about 14 lines to spare, so every addition must be paid for by moving method detail to Appendix A.

1. **Compliance first (blocking):** rewrite the AI-use section and add the AI-use appendix with the actual use (code, literature search, related-work outline and draft, proofreading) and how each output was verified; resolve the three TODO comments
2. **Correctness fixes (C3 and C1, small text, large effect):** the sensitivity sentence in Section 3.3; the Dias et al. contradiction between Sections 1.2 and 4.1
3. **Make room (C4):** move parameter-level detail from Sections 2.2 and 2.3 to Appendix A (target: Method under 2,000 words)
4. **Deepen the discussion (C3):** test one explanation with existing trial data; separate the H2 test from the limited-station extension; examine the fallback explanation
5. **Ethics (C6):** dual use tied to the main finding, mitigation, communication-energy trade-off (about 100 extra words)
6. **Conclusion (C4):** what was established, for which conditions, and why it matters (about 120 words)
7. **Process (C5):** Canvas feedback and at least one rejected suggestion with its reason in Appendix C
8. **Method justification (C2, towards A):** argue the lossless and no-relay assumptions against the alternatives

## 5. Research process and use of feedback

- [ ] Collect all feedback received: proposal (Nadia, `feedback/research-proposal-nadia-bekkali.md`), research plan, video presentation, peer feedback, first draft, Andy's review of the draft. Partly done: proposal feedback, Andy's review and our own design decisions are in; the Canvas feedback is still missing
- [x] Point from Method 2.1 to the appendix, in one sentence (kept short by choice)
- [x] Appendix C table: source, feedback, our response, section (10 entries). Add Canvas feedback, and any suggestion we did not follow with the reason, when available
- [ ] Add the second revision round to Appendix C: related-work rewrite after the self-assessment, and the decision to keep hypothesis 2 as written (a reasoned non-change)
- [ ] Keep a running feedback log for the seminar and the self-reflection

## 1. Research problem, questions, and related work

- [x] Rewrite Section 1.2 from the outline in `related-work-outline.md`, as a synthesis organized by question (landed 30 November: Section 1.2, 573 words, setting, efficiency, robot failure, coordinator and link failure, gap)
- [ ] Check every claim of Section 1.2 against the full papers (Chakraa, Zitouni, Raja, Otte, Peng were checked against abstracts only), then remove the TODO comment
- [x] Add three to five recent, verified sources on decentralized allocation under communication constraints (six added: Chakraa 2023, Zitouni 2020, Peng 2024, Raja 2022, Otte 2020, Katikaridis 2025; Tavares 2023 dropped)
- [x] Word the gap around Katikaridis et al. (2025) (Section 1.2, end of paragraph 3 and closing paragraph)
- [x] Link the literature to design choices: one task per drone (Zitouni), heartbeat and leases (MURDOCH), consensus-based auction (Choi, Otte), communication radius (Raja), metrics (Chakraa, Zitouni)
- [x] Resolve the contradiction with Dias et al.: Section 1.2 cites it for lower communication cost of market-based methods, Section 4.1 for agreeing with our 10 to 130 times higher cost. Say in Section 4.1 that our result goes against this expectation and why (consensus forwarding of whole tables to every neighbour, versus single auctioneer messages) (landed 2 December after checking the full paper: Section 1.2 now cites Dias et al. for market-based methods lying between centralized and distributed coordination, with communication cost depending on the mechanism; Section 4.1 says our result goes against their view that centralized approaches have high communication demands, and why)
- [ ] Ground H2 in a source that predicts it, or state that it follows from the single-point-of-failure argument (Aziz et al.)
- [x] Decision (30 November): hypothesis 2 stays as written; the limited-station result is presented as a planned extension beyond it
- [ ] Motivate the limited station in Section 1.2 (paragraph 3) or 1.3 as an extension beyond H2, as the decision above requires
- [ ] Align the background with the scope: Section 1.1 calls FPV links lossy, the model assumes lossless messages (one clause: "lossy, which we leave to future work")

## 2. Methodology

- [ ] Justify the communication and station model against alternatives (relaying, packet loss, task bundles); cite Raja and Otte for why loss matters and say why we isolate reach first
- [ ] Explain the station ranges: relate 15 to 25 units to the target field (14 to 27 units) rather than to physical FPV ranges, and say so
- [x] Decide on the 200-drone runs: dropped from the main text (Section 4.4 no longer announces them)
- [ ] Record the 200-drone decision in Appendix B, and say why Table 6 benchmarks 200 drones (or drop that row)

## 3. Results, analysis, and discussion

- [x] Reword the sensitivity sentence in Section 3.3: mission times agree with the main experiment, but the failure-cost ranking is reversed in every variant and inconclusive with 10 seeds (TODO comment in the source) (landed 2 December: centralized faster in every variant; failure-cost ranking reversed but inconclusive)
- [ ] Check at least one stated explanation with existing data. Candidates: planning interval (time from a completion to the next assignment, from `completion_steps` and the event logs); targeted versus random at \(R_c = 2\) or 4, where the swarm is not fully connected (already in `main/trials.csv`)
- [ ] Discuss whether the station-range result depends on the centralized fallback design, and what relaying would change
- [ ] Weigh the communication cost against the robustness gain (for example seconds saved per MB at each range)
- [ ] Compare effect sizes with numbers from prior work where possible
- [ ] Reword Section 4.1: hypothesis 2 is supported for coordinator loss; the limited-station result goes beyond hypothesis 2 (replace "H2 is therefore supported for failures of coordination")

## 4. Scientific writing

- [ ] Rebalance: move parameter-level method detail to the appendix, give the space to the discussion (Method 2,314 words; target under 2,000)
- [ ] Update the AI-use section and add the appendix with the actual use of AI tools: code (Claude Code, Copilot), literature search through Crossref (`literature-search.md`), related-work outline and draft, proofreading; for each, what was produced and how it was verified (blocking)
- [x] Remove draft wording: "For the final version, we will run 200-drone simulations" (Section 4.4) and the yellow notes (removed 30 November)
- [ ] Expand the conclusion (54 words) with what was established and why it matters
- [x] Resolve the placeholder "[URL to be added]" (Section 2.4; repository link added 30 November)
- [ ] Change "We will publish the code" to the present or past tense, since the repository exists
- [ ] Resolve the TODO on the Holm (1979) reference (check the details on JSTOR)

## 6. Ethics, societal aspects, and sustainability

- [ ] Connect dual use to the main finding: robustness to a lost coordinator also makes swarms harder to stop
- [ ] Discuss mitigation and the decision to publish the code
- [ ] Add the energy and spectrum cost of decentralized communication as a sustainability trade-off

## 7 and 8. Seminar, oral examination, and opposition

- [ ] Both authors can explain the simulator, the auction, the station model, the failure schedule, and the statistics without notes
- [ ] Both authors have read the sources of Section 1.2 in full and can say what each showed
- [ ] Prepare answers to likely hard questions (see `self-assessment.md`)
- [ ] Update the slides once the report is rewritten
