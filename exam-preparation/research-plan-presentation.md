# Research plan presentation (submitted)

> Transcribed from `II2202_Research_Plan.pptx.pdf` (5 slides), the research plan presentation that we submitted earlier in the course. It is a historical snapshot. Several statements, such as the planned levels, have been revised since, so the current report is authoritative for the design. It is kept as the record of the ethical and sustainability concerns we raised at the time, and of our answers to them.

---

## Slide 1: Decentralized auction-based task allocation and resilience to drone failure in FPV swarms

Andy Duly · Emilio Dalla Torre

II2202 · Research Plan

Project partner: RSI Europe

Simulation-based study · Civilian inspection scenarios

## Slide 2: Research problem: who takes over when a drone fails?

| Fixed assignment | Centralized allocation | Decentralized auctions |
| --- | --- | --- |
| Initial task assignments | Coordinator-led reassignment | Reachable drones bid for tasks |
| No online reassignment | Depends on delivered network information | Unfinished tasks can be re-auctioned |

RQ1: How does allocation architecture affect mission efficiency and resilience?

RQ2: How do swarm size and communication range change these trade-offs?

Compare completed work, recovery, and coordination cost.

Decentralization is a hypothesis to test, not an assumed winner.

## Slide 3: Research method and work plan

**Controlled experiment**

- Architectures: fixed, centralized, decentralized
- Planned swarm sizes: 5, 10, 20\*
- Connectivity: dense, moderate, sparse\*
- Conditions: no failure, random loss, connectivity-based loss
- Matched scenarios and shared movement rules

**Measures**

- Task-completion fraction
- Mission duration capped at a common deadline
- Recovery latency
- Workload balance
- Communication cost

Specify & build → Verify → Pilot & freeze → Main experiments → Analyse & report

Synthetic 2D inspection tasks; independent scenario blocks.

\*Planned levels, subject to final-plan confirmation and pilot calibration.

## Slide 4: Key ethical issues

*Civilian scope, dual-use implications*

- Dual use: coordination methods may transfer beyond civilian inspection.
- Safety: simulation only; no physical flights or weapon functions.
- Research integrity: retain negative results; avoid selective reruns.
- Independence: separate partner interests from interpretation.
- AI and confidentiality: disclose assistance, verify outputs, protect material.

No human participants or personal data required.

## Slide 5: Key sustainability issues

*Potential benefits are not measured benefits*

- Research footprint: compute time, storage, and unnecessary reruns.
- Resource efficiency: pilot benchmarks, cached inputs, bounded logging.
- Possible applications: inspection, environmental monitoring, disaster mapping.
- Lifecycle trade-offs: batteries, electronics, replacement, and e-waste.
- Claim boundary: coordination metrics alone cannot prove environmental benefits.

Better coordination ≠ proven lower environmental impact.
