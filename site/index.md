---
layout: default
course: II2202 Research Methodology and Scientific Writing · KTH · Autumn 2026
paper_title: Decentralized auction-based task allocation and resilience to drone failure in FPV swarms
authors:
  - Andy Duly
  - Emilio Dalla Torre
links:
  - label: Report (first draft)
    url: documents/II2202-report.pdf
  - label: Seminar slides
    url: documents/II2202-seminar.pdf
  - label: Source code
    url: https://github.com/emiliodallatorre/kth-researchmethodology-latex
figures:
  - file: rq1_efficiency.png
    label: RQ1
    caption: Nominal mission time and total distance against swarm size
  - file: rq2_failure_cost.png
    label: RQ2
    caption: Failure cost under random and targeted failure
  - file: rq2_completion.png
    label: RQ2
    caption: Share of targets localized under drone failure
  - file: rq2_coordinator.png
    label: RQ2
    caption: Mission time with and without the centralized coordinator
  - file: communication.png
    label: Communication
    caption: Data per mission against swarm size, with point-to-point and broadcast counting
  - file: communication_range.png
    label: Communication range
    caption: Decentralized mission time and false re-auctions for each radius
footer: Course project for II2202 at KTH Royal Institute of Technology. All results come from simulation.
---

## Abstract

Small FPV drone swarms must keep completing their missions when drones fail. We used a test-driven Python simulation to compare non-cooperative, centralized, and decentralized auction-based task allocation in terms of mission efficiency (RQ1) and resilience to random, targeted, and coordinator failures (RQ2). In each mission, 5, 10, or 20 drones localize twice as many stationary targets with noisy sensing. We varied the strategy, the swarm size, the communication range, and the failure condition over 40 seeds, giving 2,400 paired trials, and ran a second experiment of 5,760 trials in which the centralized station had a limited range and up to 40% of the drones failed. We analyzed the results with factorial aligned rank transform ANOVAs followed by Holm-corrected paired tests.

Under nominal conditions, both cooperative strategies completed their missions in 13 to 16 s, against 18 to 38 s for the non-cooperative baseline, and centralized allocation was the fastest only with 10 drones. When one drone failed after a third of the tasks, both cooperative strategies still completed every mission, with the largest mean failure cost being 7.3%, and the centralized strategy recovered slightly better (1.5% against 3.7% on average). When the coordinator failed, centralized missions took 7 to 33% longer, while the decentralized auction, which has no coordinator, was unaffected. When the station could not reach the target field, the decentralized auction was faster at every swarm size, by up to 11 s without failures and up to 23 s with 40% of the drones failing, while losing more drones alone did not favour it. In exchange, the decentralized auction transmitted 10 to 130 times more data.

Our results show that the main benefit of decentralized allocation is its robustness to failures of coordination, a lost or out-of-range coordinator, rather than a faster recovery from the loss of individual drones.

This text is from the first draft of the report and may change in the final version.
{: .note}

## Simulated trials

### Harsher failures

Seed 0, twenty drones, and 8 of them (40%) failing at milestones from a sixth to two thirds of the targets. The centralized station sits at the launch point with a range of 20, and the decentralized auction uses communication radius 8. The three trials run on a shared simulated clock; in the centralized panel, the station's range is drawn and out-of-range drones are hollow dots.

<figure class="wide">
  <video controls preload="metadata" muted playsinline src="videos/comparison-multiple40-n20-seed0-station20.mp4"></video>
  <figcaption><strong>Non-cooperative:</strong> 32 of 40 targets; the failed drones' targets are never reassigned. <strong>Centralized:</strong> complete in 24.9 s; the station falsely declared out-of-range drones failed 6 times. <strong>Decentralized:</strong> complete in 15.5 s</figcaption>
</figure>

### One drone failure

Seed 0, ten drones, and a targeted failure of one drone after a third of the tasks, with the same settings as the first experiment. The comparison shows three strategies on a shared simulated clock.

<figure class="wide">
  <video controls preload="metadata" muted playsinline src="videos/comparison-targeted-n10-seed0-rc8.mp4"></video>
  <figcaption>Non-cooperative, centralized, and decentralized (communication radius 8) allocation, side by side</figcaption>
</figure>

<div class="grid two">
  <figure>
    <video controls preload="metadata" muted playsinline src="videos/targeted-n10-seed0-non-cooperative.mp4"></video>
    <figcaption><strong>Non-cooperative.</strong> 19 of 20 targets; the failed drone's target is never reassigned</figcaption>
  </figure>
  <figure>
    <video controls preload="metadata" muted playsinline src="videos/targeted-n10-seed0-centralized.mp4"></video>
    <figcaption><strong>Centralized.</strong> Complete in 13.2 s; the failed drone's task was reassigned 1.12 s after the failure</figcaption>
  </figure>
  <figure>
    <video controls preload="metadata" muted playsinline src="videos/targeted-n10-seed0-decentralized-rc2.mp4"></video>
    <figcaption><strong>Decentralized, radius 2.</strong> Complete in 16.5 s; a drone in a separate component already held the failed drone's task, so recovery was immediate</figcaption>
  </figure>
  <figure>
    <video controls preload="metadata" muted playsinline src="videos/targeted-n10-seed0-decentralized-rc8.mp4"></video>
    <figcaption><strong>Decentralized, radius 8.</strong> Complete in 15.7 s; the task was reclaimed 1.52 s after the failure</figcaption>
  </figure>
</div>

## Results

Error bars are 95% t intervals of the mean over 40 seeds. Mission time, distance, and failure cost use completed missions only; decentralized results use communication radius 8 unless stated.

<div class="grid">
{% for figure in page.figures %}
  <figure>
    <a href="figures/{{ figure.file }}"><img src="figures/{{ figure.file }}" alt="{{ figure.caption }}" loading="lazy"></a>
    <figcaption><strong>{{ figure.label }}.</strong> {{ figure.caption }}</figcaption>
  </figure>
{% endfor %}
</div>

## Documents

Compiled from the LaTeX sources in the repository on every deployment.

| Document | Date |
|---|---|
| [Research proposal](documents/II2202-proposal.pdf) | 16 September 2026 |
| [Research plan](documents/II2202-research-plan.pdf) | 1 October 2026 |
| [Quantitative analysis assignment](documents/quantitative-analysis-report.pdf) | Sailing performance analysis |
| [Final report, first draft](documents/II2202-report.pdf) | 26 November 2026 |
| [Final seminar slides](documents/II2202-seminar.pdf) | Draft |

## Reproduce the results

The simulator is in [`simulator/`](https://github.com/emiliodallatorre/kth-researchmethodology-latex/tree/main/simulator). From that directory, install the locked dependencies and run the checks:

```sh
uv sync --locked
uv run check
```

The frozen experiment settings are in `configs/main.json`, and the main batch results with their provenance are in `results/main/RESULTS.md`.
