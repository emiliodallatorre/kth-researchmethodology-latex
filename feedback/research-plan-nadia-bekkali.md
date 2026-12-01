# Feedback on the research plan

**From:** Nadia Bekkali

**On:** project plan (research plan)

---

Hello,

Thank you for the submission. The research plan is very clear and well structured my opinion. I have only a few recommendations:

- The project is very ambitious for a two-person project in the given the limited timeframe. I recommend explicitly defining a minimum viable experiment and a priority order for secondary components that can be removed if implementation exceed expectations or some unexpected problems accrued.
- If you choose the failed drone based on workload, the strategy will determine which drone fails. Therefore, the strategies may not be tested under the same failure, which makes the comparison unfair, hence it is not rigorous to say 'In every trial we evaluate all three methods under identical ... failure schedules' in my opinion
- In H2, you refer to failure of the coordinator, but the experimental design does not define or include a central-coordinator failure scenario. This should either be explicitly tested or removed from the hypothesis.
- You are fixing communication range at one value in the main model, however communication range may interact with strategy, especially decentralized strategy. You should either justify why you exclude this interaction or include communication range in the factorial model.
