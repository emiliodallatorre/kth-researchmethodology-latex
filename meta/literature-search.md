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
| 2 | S. Raja, G. Habibi, J. P. How, "Communication-aware consensus-based decentralized task allocation in communication constrained environments," *IEEE Access*, vol. 10, pp. 19753–19767, 2022. doi:10.1109/ACCESS.2021.3138857 | 37 | 3 | Provided; see below |
| 3 | H. Chakraa, F. Guérin, E. Leclercq, D. Lefebvre, "Optimization techniques for multi-robot task allocation problems: Review on the state-of-the-art," *Robotics and Autonomous Systems*, vol. 168, art. 104492, 2023. doi:10.1016/j.robot.2023.104492 | 250 | 1 | Provided; see below |
| 4 | D. Katikaridis et al., "Experimental comparative analysis of centralized vs. decentralized coordination of aerial–ground robotic teams for agricultural operations," *Robotics*, vol. 14, no. 9, art. 119, 2025. doi:10.3390/robotics14090119 | 4 | 3 and gap | In Crossref: compares a centralized (FMIS) and a decentralized (MAVLink) communication architecture in 120 field trials, measuring reliability, latency, energy, and responsiveness |
| 5 | J. Peng, H. Viswanath, A. Bera, "Graph-based decentralized task allocation for multi-robot target localization," *IEEE Robotics and Automation Letters*, vol. 9, no. 11, pp. 10676–10683, 2024. doi:10.1109/LRA.2024.3475013 | 22 | 1 or 2 | Provided; see below |
| 6 | S. Yan, J. Feng, F. Pan, "A distributed task allocation method for multi-UAV systems in communication-constrained environments," *Drones*, vol. 8, no. 8, art. 342, 2024. doi:10.3390/drones8080342 | 36 | 3 (optional) | In Crossref: extends the performance impact algorithm with conflict resolution under communication constraints and local reassignment of unallocated tasks |
| 7 | F. Zitouni, S. Harous, R. Maamri, "A distributed approach to the multi-robot task allocation problem using the consensus-based bundle algorithm and ant colony system," *IEEE Access*, vol. 8, pp. 27479–27494, 2020. doi:10.1109/ACCESS.2020.2971585 | 84 | 2 (optional) | Provided; see below |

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

### 2. Raja, Habibi, and How (2022)

Provided by the authors on 30 November 2026.

> Most of the consensus-based task allocation algorithms assume reliable and unlimited communication between the agents. However, this assumption can be easily violated in real environment with limited bandwidth and message collisions. This paper presents a deep reinforcement learning framework in which agents learn how to schedule and censor themselves amongst the other agents competing for access to a limited communication medium. In particular, the process learns to schedule the communication between agents to improve the performance of task allocation in environments with constrained communication in terms of limited bandwidth and message collision. The proposed approach, called Communication-Aware Consensus-Based Bundle Algorithm (CA-CBBA), extends the previous CBBA that the learned communication policy enables efficient utilization of the shared medium by prioritizing agents with messages that are important for the mission. Furthermore, agents in denser parts of the network are censored appropriately to alleviate the message collision and hidden node problems. We evaluate our approach in various task assignment scenarios, and the results show that CA-CBBA outperforms CBBA in terms of convergence time, rate of conflict resolution, and task allocation reward. Moreover, we show that CA-CBBA yields a policy that generalizes beyond the training set to handle larger team sizes. Finally, the results on time-critical problems, such as a search-and-rescue mission, show that CA-CBBA also outperforms the baselines considered (e.g., CBBA, MCDGA, and ACBBA) in terms of number of unassigned and conflicted tasks in most of the scenarios.

What the abstract states:
- Most consensus-based task allocation algorithms assume reliable and unlimited communication, which real environments with limited bandwidth and message collisions violate
- CA-CBBA extends CBBA with a learned (deep reinforcement learning) policy that schedules and censors messages: it prioritizes agents with mission-critical messages and censors agents in dense parts of the network to reduce collisions and hidden-node problems
- It outperforms CBBA in convergence time, conflict resolution, and allocation reward, generalizes to larger teams, and beats CBBA, MCDGA, and ACBBA on unassigned and conflicted tasks in most search-and-rescue scenarios
- The abstract does not state whether the evaluation is in simulation or on hardware, and it does not address agent failures

Relevance to our report:
- **Paragraph 3 (link failure):** a direct source for the statement that consensus-based allocation usually assumes reliable, unlimited communication. Our model makes the same assumption (lossless, instant messages), so this also belongs in the limitations (Section 4.2)
- **Communication cost (Section 4.1):** our auction sends 10 to 130 times more point-to-point data than the centralized strategy, and its traffic grows with network density. Raja et al. treat bandwidth and collisions in dense networks as a real constraint, which supports weighing our communication overhead against the robustness gain
- **Future work (Section 4.4):** message scheduling and censoring is a concrete way to reduce our overhead; a possible mitigation to name
- **Family link:** CBBA is the bundle extension of the consensus-based auction (CBAA) of Choi et al. that our strategy follows; check the paper for how they relate before writing this

### 3. Chakraa, Guérin, Leclercq, and Lefebvre (2023)

Provided by the authors on 30 November 2026.

> In the last years, Multi-Robot Systems (MRS) have experienced considerable recognition due to various possible real-world applications. Multi-Robot Task Allocation (MRTA) is among the most interesting MRS problems. This problem concerns the situation when a set of given tasks must be performed by a team of mobile robots with the intention of optimizing an objective function (e.g., minimizing the mission time). This paper aims to present MRTA applications and categorizes methods into market-based, behavior-based, and optimization-based approaches. The paper focus on the latter and review several works in order to point out their advantages and limitations and to identify possible future research opportunities. Furthermore, a statistical analysis is provided to identify the most used methods and the evolution of the topic over the years.

What the abstract states:
- MRTA: a set of tasks performed by a team of mobile robots while optimizing an objective function, for example minimizing the mission time
- Methods are categorized into market-based, behavior-based, and optimization-based approaches; the review focuses on optimization-based methods, their advantages, limitations, and research opportunities
- It includes a statistical analysis of the most used methods and of the topic's evolution
- The abstract says nothing about robustness to robot or coordinator failure

Relevance to our report:
- **Paragraph 1 (efficiency):** a recent, well-cited review (250 citations in Crossref) that gives the three-way categorization. It maps onto our study: the centralized strategy solves an optimization problem (linear assignment), the decentralized strategy is market-based (a consensus auction), and ALLIANCE in our related work is behavior-based. It can complement or update Aziz et al. (2022) and Dias et al. (2006)
- **Metric choice (Section 2.4):** it names minimizing the mission time as a typical MRTA objective, which supports mission time as our primary efficiency metric
- **Not for paragraphs 2 and 3:** the abstract gives no basis for claims about failure or communication; check the full review for a section on robustness before citing it there

### 5. Peng, Viswanath, and Bera (2024)

Provided by the authors on 30 November 2026.

> We introduce a new graph neural operator-based approach for task allocation in a system of heterogeneous robots composed of Unmanned Ground Vehicles (UGVs) and Unmanned Aerial Vehicles (UAVs). The proposed model, GATAR, or Graph Attention Task AllocatoR aggregates information from neighbors in the multi-robot system, with the aim of achieving globally optimal target localization. Being decentralized, our method is highly robust and adaptable to situations where the number of robots and the number of tasks may change over time. We also propose a heterogeneity-aware preprocessing technique to model the heterogeneity of the system. The experimental results demonstrate the effectiveness and scalability of the proposed approach in a range of simulated scenarios generated by varying the number of UGVs and UAVs and the number and location of the targets. We show that a single model can handle a heterogeneous robot team with a number of robots ranging between 2 and 12 while outperforming the baseline architectures.

What the abstract states:
- GATAR, a decentralized graph-attention (learned) task allocator for heterogeneous UGV and UAV teams that aggregates information from neighbours, aiming at globally optimal target localization
- The authors argue that being decentralized makes the method robust and adaptable when the number of robots and tasks changes over time
- Evaluation in simulation only, with 2 to 12 robots and varying numbers and locations of targets; it outperforms baseline architectures
- The abstract does not say whether robot loss is tested, and the baselines are learning architectures, not a centralized allocator

Relevance to our report:
- **Paragraph 1 or 2:** recent work on decentralized allocation for target localization, the same task class as ours, at a similar team size (2 to 12 robots against our 5 to 20)
- **Paragraph 2 (robot failure), with care:** it claims that decentralization brings robustness to a changing number of robots. This is the common expectation that H2 builds on, so it can be cited as an example of that claim. Our results test it and partly contradict it: with a station that reaches every drone, the centralized strategy recovered from drone loss slightly better. Check in the paper whether the robustness is measured or only argued before writing this
- **Gap:** it supports the point that decentralized methods are usually compared with other decentralized or learned baselines rather than with a centralized allocator under the same failures; confirm the baselines in the paper

### 7. Zitouni, Harous, and Maamri (2020)

Provided by the authors on 30 November 2026.

> We propose a distributed approach to solve the multi-robot task allocation problem. This problem consists of two distinct sets: robots and tasks. The objective is to assign tasks to robots while optimizing a given criterion. This problem is known to be NP-hard even with small numbers of robots and tasks. The field of survivors' search and rescue is adopted: i.e. some Unmanned Aerial Vehicles are used to rescue a number of survivors. We choose this problem, given its importance in everyday life: (a) survivors are the tasks; (b) Unmanned Aerial Vehicles are the robots; and (c) the objective is to rescue the maximum number of survivors while minimizing the makespan (time elapsed between rescuing the first and last survivors) and traveled distances. The approach is composed of two phases: inclusion and consensus. During the inclusion phase, each Unmanned Aerial Vehicle builds a bundle of survivors using the Ant Colony System. During the consensus phase, Unmanned Aerial Vehicles resolve conflicts in their bundles of survivors (i.e. a survivor is being chosen by more than two Unmanned Aerial Vehicles), using an adequate coordination mechanism. The approach is implemented using Java programming language and JADE multi-agent Framework. The performance of our approach is compared to five state-of-the-art multi-robot task allocation solutions. Simulation results show that the proposed approach outperforms these solutions, in terms of: (i) makespans; (ii) traveled distances; and (iii) exchanged messages.

What the abstract states:
- Distributed task allocation for UAVs in search and rescue (survivors are tasks); the problem is NP-hard even for small numbers of robots and tasks
- Two phases, as in CBBA: an inclusion phase in which each UAV builds a bundle of tasks with the Ant Colony System, and a consensus phase that resolves conflicting claims
- Objectives: maximize rescued survivors while minimizing makespan and travelled distance
- Simulation (Java, JADE), compared with five state-of-the-art solutions; better makespan, travelled distance, and number of exchanged messages
- The abstract does not mention robot failures, and does not say whether a centralized allocator is among the five baselines

Relevance to our report:
- **Paragraph 1 (efficiency):** an example of a consensus-based UAV allocation method evaluated on makespan, travelled distance, and exchanged messages, the same three kinds of measures as our mission time, total distance, and communication overhead. This supports our choice of metrics
- **Design choice (one task per drone):** it states that multi-task allocation is NP-hard and uses a heuristic (Ant Colony System) to build bundles. With one task per drone, our centralized strategy can solve each assignment exactly (linear assignment) and our auction follows the single-assignment consensus auction; this is a reason to cite for the simplification, and the bundle case belongs to future work
- **Not for paragraph 2:** no basis for claims about robot failure

## Reading notes (to be filled in by the authors)

| # | Main claim or finding | Evidence (simulation, hardware; size; metrics) | Agrees or disagrees with | Link to our design or results |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
