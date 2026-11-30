# Outline for the related-work rewrite (Section 1.2)

Notes for the authors to write Section 1.2 in their own words. The points are facts and links, not text to copy. Sources marked "abstract only" must be read in full before the claim is written; check each claim against the paper.

- **Structure (agreed 30 November):** setting, efficiency, recovery from robot failure, coordinator and link failure, gap
- **Length:** about 450 to 550 words (now 372); the space comes from moving method detail to the appendix
- **Hypothesis 2 stays as written.** The section should lead to both hypotheses as they are; the limited-station condition is motivated as an extension in paragraph 3, not as part of hypothesis 2
- **Synthesis moves in every paragraph:** what sources agree or disagree on; how strong their evidence is (simulation or hardware, which metrics, which failures); one link of the form "following X, we …" to a design choice

## Paragraph 0: setting (one or two sentences, or move to Section 2.2)

- Flocking (Reynolds 1987; Olfati-Saber 2006; Vásárhelyi et al. 2018) and cooperative localization (Roumeliotis and Bekey 2002) only provide the scenario
- Point to make: they are context, not the object of study; no need to describe each

## Paragraph 1: efficiency of the allocation families

Question: what does the literature expect about efficiency when tasks are allocated centrally versus through markets?

- Problem class: Gerkey and Matarić (2004) taxonomy; our case is single-task robots, single-robot tasks, with assignments repeated as tasks complete
- Three families of methods: optimization-based, market-based, behavior-based (Chakraa et al. 2023, abstract only). Map onto our study: centralized strategy = optimization (linear assignment); decentralized = market-based (consensus auction); ALLIANCE (paragraph 2) = behavior-based
- Expected trade-off: centralized optimization gives good global assignments but has a single point of failure and high communication demands (Aziz et al. 2022); market-based methods are a compromise between solution quality and computation and communication cost (Dias et al. 2006)
- Typical objective and metrics: mission time as objective (Chakraa et al. 2023, abstract only); makespan, travelled distance, and exchanged messages as evaluation measures (Zitouni et al. 2020, abstract only). Link: "following these studies, we measure mission time, total distance, and communication"
- Multi-task allocation is NP-hard and is solved with heuristics (Zitouni et al. 2020, abstract only). Link: we allow one task per drone, so the centralized strategy can solve each assignment exactly and the comparison is not confounded by a heuristic
- Leads to research question 1 and hypothesis 1 (centralized expected fastest)

## Paragraph 2: recovery from robot failure

Question: how do allocation methods recover when a robot is lost, and how well is this shown?

- Behavior-based: ALLIANCE redistributes tasks through impatience and acquiescence, without a coordinator (Parker 1998)
- Market-based: the Contract Net Protocol (Smith 1980) and MURDOCH, which monitors contracts and re-auctions tasks of failed robots (Gerkey and Matarić 2002). Link: our heartbeat detection and leases follow this monitoring idea
- Consensus-based auctions agree on winners without an auctioneer and in networks that are not fully connected (Choi et al. 2009). Link: our decentralized strategy follows this design
- A common claim: decentralization makes allocation robust to a changing number of robots (Peng et al. 2024, abstract only; check whether robustness is measured or argued)
- Synthesis point: these works present robustness as a property of decentralized designs, but rarely measure recovery against a centralized allocator facing the same failure (check in Peng et al. which baselines are used)
- Leads to the drone-failure part of research question 2 and hypothesis 2
- This paragraph is the thinnest; one more source on reallocation after robot failure would help (optional further search)

## Paragraph 3: coordinator and link failure

Question: what happens when the coordinator or the communication fails?

- A centralized allocator has a single point of failure (Aziz et al. 2022)
- Most consensus-based allocation algorithms assume reliable and unlimited communication, which real environments violate through limited bandwidth and message collisions (Raja et al. 2022, abstract only)
- Auctions that perform alike with perfect communication degrade differently as communication worsens, so the best method depends on communication quality; shown in simulation and on real quadrotors (Otte et al. 2020, abstract only)
- Disagreement or nuance: Otte et al. still rely on an auctioneer, a central point; consensus-based auctions remove it (Choi et al. 2009). Link: this is why we use a consensus-based auction when the coordinator can be lost
- Communication cost: consensus methods exchange many messages, and dense networks cause collisions (Raja et al. 2022, abstract only). Link: we record communication overhead and vary the communication radius
- Field comparison of a centralized and a decentralized architecture, focused on communication reliability, latency, and energy rather than task allocation under failure; the centralized system delivered more messages (Katikaridis et al. 2025, abstract)
- Leads to the coordinator-loss part of hypothesis 2, and motivates the limited-station conditions as a planned extension beyond hypothesis 2

## Gap (closing sentences)

- Studies usually evaluate one family, or compare methods without failures, or compare architectures on communication rather than on allocation under failure (Katikaridis et al. 2025)
- Decentralized methods tend to be compared with other decentralized or learned baselines (Peng et al. 2024; check), not with a centralized allocator under the same failures
- We found few comparisons of non-cooperative, centralized, and decentralized allocation under the same scenario and failure schedule that include the loss of the coordinator and of its reach
- Phrase as "we found few", not "none"

## Consistency checks after writing

- Section 1.1 calls FPV links lossy, while the model assumes lossless messages: either name this in paragraph 3 as the assumption we make (supported by Raja et al.), or adjust Section 1.1
- Every new source appears in the bibliography with details checked against the publisher (Crossref details are in `literature-search.md`)
- The section ends where Section 1.3 begins: the gap should lead directly to the research problem and the two research questions
