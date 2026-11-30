# Literature search for the related-work rewrite

Record of the AI-assisted literature search (option B in the revision plan), kept as the course asks for prompts that provide useful information. The candidates below are leads, not claims: each paper must be read in the original before anything from it is used in the report, and the report must cite the original source.

## Search

- **Date:** 30 November 2026
- **Tool:** Claude (Claude Code), querying the Crossref API (`api.crossref.org/works`) for journal articles published from 2016 onward, ranked by Crossref relevance; citation counts are Crossref's
- **Purpose:** recent sources for the three questions of the planned related-work structure (efficiency of centralized versus market-based allocation; recovery from robot failure; coordinator and link failure)
- **Queries:**
  - consensus-based bundle algorithm task allocation limited communication
  - auctions multi-robot task allocation communication-limited environments
  - decentralized task allocation multi-UAV communication constraints robustness
  - survey task allocation multi-UAV systems
  - review multi-robot task allocation methods centralized decentralized market-based
  - fault tolerant multi-robot task allocation robot failure
  - single point of failure centralized coordination swarm robotics resilience
  - comprehensive taxonomy multi-robot task allocation
  - optimization techniques multi-robot task allocation review state of the art
- **Not found:** no recent paper that tests the loss of a central coordinator in task allocation directly; this supports the gap, but must be stated as "we found few" rather than "none"

## Shortlist

Bibliographic details are from Crossref and must still be checked against the publisher page. The selection is based on the titles and Crossref citation counts only; the content of each paper is unknown until its abstract or text is read. Abstracts marked "needed" are to be provided by the authors.

| # | Reference | Citations | Paragraph | Abstract |
|---|---|---|---|---|
| 1 | M. Otte, M. Kuhlman, D. Sofge, "Auctions for multi-robot task allocation in communication limited environments," *Autonomous Robots*, vol. 44, no. 3–4, pp. 547–584, 2020 (online 2019). doi:10.1007/s10514-019-09828-5 | 166 | 3 | Provided; see below |
| 2 | S. Raja, G. Habibi, J. P. How, "Communication-aware consensus-based decentralized task allocation in communication constrained environments," *IEEE Access*, vol. 10, pp. 19753–19767, 2022. doi:10.1109/ACCESS.2021.3138857 | 37 | 3 | Needed |
| 3 | H. Chakraa, F. Guérin, E. Leclercq, D. Lefebvre, "Optimization techniques for multi-robot task allocation problems: Review on the state-of-the-art," *Robotics and Autonomous Systems*, vol. 168, art. 104492, 2023. doi:10.1016/j.robot.2023.104492 | 250 | 1 | Needed |
| 4 | D. Katikaridis et al., "Experimental comparative analysis of centralized vs. decentralized coordination of aerial–ground robotic teams for agricultural operations," *Robotics*, vol. 14, no. 9, art. 119, 2025. doi:10.3390/robotics14090119 | 4 | 3 and gap | In Crossref: compares a centralized (FMIS) and a decentralized (MAVLink) communication architecture in 120 field trials, measuring reliability, latency, energy, and responsiveness |
| 5 | J. Peng, H. Viswanath, A. Bera, "Graph-based decentralized task allocation for multi-robot target localization," *IEEE Robotics and Automation Letters*, vol. 9, no. 11, pp. 10676–10683, 2024. doi:10.1109/LRA.2024.3475013 | 22 | 1 or 2 | Needed |
| 6 | S. Yan, J. Feng, F. Pan, "A distributed task allocation method for multi-UAV systems in communication-constrained environments," *Drones*, vol. 8, no. 8, art. 342, 2024. doi:10.3390/drones8080342 | 36 | 3 (optional) | In Crossref: extends the performance impact algorithm with conflict resolution under communication constraints and local reassignment of unallocated tasks |
| 7 | F. Zitouni, S. Harous, R. Maamri, "A distributed approach to the multi-robot task allocation problem using the consensus-based bundle algorithm and ant colony system," *IEEE Access*, vol. 8, pp. 27479–27494, 2020. doi:10.1109/ACCESS.2020.2971585 | 84 | 2 (optional) | Needed |

Suggested reading order: 1, 2, 3, 4, then 5; papers 6 and 7 only if a paragraph still lacks evidence.

## Abstracts

### 1. Otte, Kuhlman, and Sofge (2020)

Provided by the authors on 30 November 2026.

> We consider the problem of multi-robot task allocation using auctions, and study how lossy communication between the auctioneer and bidders affects solution quality. We demonstrate both analytically and experimentally that even though many auction algorithms have similar performance when communication is perfect, different auctions degrade in different ways as communication quality decreases from perfect to nonexistent. Thus, if a multi-robot system is expected to encounter lossy communication, then the auction algorithm that it uses for task allocation must be chosen carefully. We compare six auction algorithms including: standard implementations of the Sequential Auction, Parallel Auction, Combinatorial Auction; a generalization of the Prim Allocation Auction called G-Prim; and two multi-round variants of a Repeated Parallel Auction. Variants of these auctions are also considered in which award information from previous rounds is rebroadcast by the auctioneer during later rounds. We consider a variety of valuation functions used by the bidders, including: the total and maximum distance traveled (for distance based cost functions), the expected profit or cost to a robot (assuming robots' task values are drawn from a random distribution). Different auctioneer objectives are also evaluated, and include: maximizing profit (max sum), minimizing cost (min sum), and minimizing the maximum distance traveled by any particular robot (min max). In addition to the cost value functions that are used, we are also interested in fleet performance statistics such as the expected robot utilization rate, and the expected number of items won by each robot. Experiments are performed both in simulation and on real AscTec Pelican quad-rotor aircraft. In simulation, each algorithm is considered across communication qualities ranging from perfect to nonexistent. For the case of the distance-based cost functions, the performance of the auctions is compared using two different communication models: (1) a Bernoulli model and (2) the Gilbert–Elliot model. The particular auction that performs the best changes based on the the reliability of the communication between the bidders and the auctioneer. We find that G-Prim and its repeated variant perform relatively well when communication is poor, and that re-sending winner data in later rounds is an easy way improve the performance of multi-round auctions, in general.

What the abstract states:
- Auctions with an auctioneer and bidders; communication loss between them, from perfect to nonexistent, modelled as Bernoulli and Gilbert–Elliot loss
- Six auction algorithms perform similarly with perfect communication but degrade differently as communication worsens; the best auction depends on communication reliability
- G-Prim and its repeated variant do relatively well with poor communication; rebroadcasting winner data in later rounds helps multi-round auctions
- Evidence: analysis, simulation, and real quadrotors (AscTec Pelican); metrics include distance-based costs, utilization, and items won per robot

Relevance to our report:
- **Paragraph 3 (link failure):** evidence that communication quality changes which allocation method performs best. Our station-range result is consistent with this: which strategy is best depends on how reliably drones reach the coordinator
- **Contrast with our design:** their auctions rely on an auctioneer, which is itself a central point; our consensus-based auction has none. This can motivate why we chose a consensus-based auction for the coordinator-loss conditions
- **Limitation (Section 4.2):** they model message loss; we assume lossless messages and model only reach. Their result suggests that adding loss could change our ranking, which supports the future-work item on lossy links
- **Design parallel:** rebroadcasting award information resembles our forwarding of table entries to neighbours; check the paper before claiming this

## Reading notes (to be filled in by the authors)

| # | Main claim or finding | Evidence (simulation, hardware; size; metrics) | Agrees or disagrees with | Link to our design or results |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
