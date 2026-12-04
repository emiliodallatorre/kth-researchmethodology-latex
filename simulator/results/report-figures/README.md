# Report figures

Built from `../main/trials.csv` and `../sensitivity/` with:

```sh
uv run python -m drone_swarm_sim.analysis.report_figures --main results/main/trials.csv --sensitivity results/sensitivity --output results/report-figures
```

Each figure is available as PDF (for LaTeX) and PNG, with the plotted values in a CSV of the same name. Means are drawn as markers, not joined by lines, because swarm size is discrete. Error bars are 95% t intervals of the mean over seeds (40 in the main batch, 10 in the sensitivity batches). Mission time, distance and failure cost use completed missions only; decentralized results are at the reference radius `R_c = 8` unless stated.

| Figure | Content | Research question |
|---|---|---|
| `rq1_efficiency` | Nominal mission time and total distance against swarm size | RQ1 |
| `rq2_failure_cost` | Failure cost under random and targeted failure, centralized and decentralized | RQ2 |
| `rq2_completion` | Share of targets localized under drone failure, all strategies | RQ2 |
| `rq2_coordinator` | Mission time with and without the centralized station | RQ2 |
| `communication` | Data per mission against swarm size, point-to-point and broadcast counting | Supporting |
| `communication_range` | Decentralized mission time and false re-auctions for each communication radius | Supporting |
| `sensitivity` | Nominal mission time and targeted failure cost for each one-factor variation (N = 10) | Appendix |
