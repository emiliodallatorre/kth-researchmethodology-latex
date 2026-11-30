# Literature search for the related-work rewrite

Record of the AI-assisted literature search (option B in the revision plan), kept as the course requires for AI use that provides useful information. The candidates below are leads, not claims: each paper must be read in the original before anything from it is used in the report, and the report must cite the original source.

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

Bibliographic details are from Crossref and must still be checked against the publisher page when the paper is read. "What it seems to offer" is based only on the title and, where Crossref has one, the abstract.

| # | Reference | Citations | Paragraph | What it seems to offer | What to check when reading |
|---|---|---|---|---|---|
| 1 | M. Otte, M. Kuhlman, D. Sofge, "Auctions for multi-robot task allocation in communication limited environments," *Autonomous Robots*, vol. 44, no. 3–4, pp. 547–584, 2020 (online 2019). doi:10.1007/s10514-019-09828-5 | 166 | 3 | How auction-based allocation degrades when messages are lost or limited | Which auction variants, which communication model (loss, range), and whether centralized allocation is compared |
| 2 | S. Raja, G. Habibi, J. P. How, "Communication-aware consensus-based decentralized task allocation in communication constrained environments," *IEEE Access*, vol. 10, pp. 19753–19767, 2022. doi:10.1109/ACCESS.2021.3138857 | 37 | 3 | An extension of consensus-based allocation (the family of our auction, from the same group as Choi et al.) for constrained communication | How limited communication is modelled, and what it costs in assignment quality; supports our communication-radius factor |
| 3 | H. Chakraa, F. Guérin, E. Leclercq, D. Lefebvre, "Optimization techniques for multi-robot task allocation problems: Review on the state-of-the-art," *Robotics and Autonomous Systems*, vol. 168, art. 104492, 2023. doi:10.1016/j.robot.2023.104492 | 250 | 1 | A recent review that could replace or complement older surveys for the centralized versus market-based comparison | What it says about the efficiency of exact or centralized assignment against auctions, and about robustness |
| 4 | D. Katikaridis et al., "Experimental comparative analysis of centralized vs. decentralized coordination of aerial–ground robotic teams for agricultural operations," *Robotics*, vol. 14, no. 9, art. 119, 2025. doi:10.3390/robotics14090119 | 4 | 3 and gap | Field experiments (120 trials) comparing a centralized and a decentralized communication architecture; per the abstract, the centralized system delivered more messages (97%) | It compares communication architectures, not task allocation under failure; it is the closest centralized-versus-decentralized comparison found, so the gap must be worded around it |
| 5 | J. Peng, H. Viswanath, A. Bera, "Graph-based decentralized task allocation for multi-robot target localization," *IEEE Robotics and Automation Letters*, vol. 9, no. 11, pp. 10676–10683, 2024. doi:10.1109/LRA.2024.3475013 | 22 | 1 or 2 | Decentralized allocation for target localization, the same task class as ours | Whether it compares with a centralized baseline, and how it handles robot loss |
| 6 | S. Yan, J. Feng, F. Pan, "A distributed task allocation method for multi-UAV systems in communication-constrained environments," *Drones*, vol. 8, no. 8, art. 342, 2024. doi:10.3390/drones8080342 | 36 | 3 (optional) | Per the abstract, a distributed heuristic (performance impact algorithm) with conflict resolution and reassignment of unallocated tasks under communication constraints | Whether reassignment after a UAV loss is evaluated; a drone-specific source |
| 7 | F. Zitouni, S. Harous, R. Maamri, "A distributed approach to the multi-robot task allocation problem using the consensus-based bundle algorithm and ant colony system," *IEEE Access*, vol. 8, pp. 27479–27494, 2020. doi:10.1109/ACCESS.2020.2971585 | 84 | 2 (optional) | A consensus-based bundle algorithm combined with ant colony optimization | Lower priority; use only if it reports robustness to robot failure |

Suggested reading order: 1, 2, 3, 4, then 5; papers 6 and 7 only if paragraph 3 or 2 still lacks evidence. Three to five papers in the final text are enough.

## Reading notes (to be filled in by the authors)

| # | Main claim or finding | Evidence (simulation, hardware; size; metrics) | Agrees or disagrees with | Link to our design or results |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |

## Disclosure

The AI-use section of the report must mention that Claude was used to search Crossref for candidate literature, and that the authors read and selected the sources themselves.
