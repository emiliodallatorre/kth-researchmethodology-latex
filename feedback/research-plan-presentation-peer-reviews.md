# Peer feedback on the research plan presentation (ethics and sustainability)

**From:** two peer reviewers on Canvas (the first reviewer's name was not included in the pasted text; the second is Gabriele Bandino)

**On:** research plan presentation, including the ethics and sustainability slides (see [the transcribed slides](../exam-preparation/research-plan-presentation.md))

---

## Reviewer 1 (name not given)

### Presentation quality

The presentation follows a clear structure, moving from the research problem to the methods, ethics, and sustainability. The slides are readable and consistent. The three columns make the allocation methods easy to compare, while the sequence at the bottom of the methods slide helps explain the work plan. These elements support the speakers' explanations. The methods slide contains more information than the others. Visually separating the two primary measures from the additional metrics would help the audience identify the main focus of the evaluation.

### Ethics and sustainability

The ethics section is connected to the project through its discussion of military applications and research integrity. Keeping negative results and avoiding selective reruns are concrete commitments. The response to dual-use risks is less developed. Simulation avoids risks from physical testing, but the findings could still be used outside civilian settings. Explaining how this possibility would affect decisions about sharing the research would strengthen the discussion.

The sustainability section clearly distinguishes possible benefits from measured results. It considers both the computing resources used in the study and wider costs such as batteries and electronic waste. Pilot benchmarks, caching, and limiting unnecessary reruns are good a approach. A useful addition would be to explain how computing time or storage use will be tracked to assess whether these measures are effective.

## Reviewer 2: [Gabriele Bandino](https://canvas.kth.se/courses/63857/users/220987), 13 Oct 18:19

### Presentation quality

The presentation's logical flow, is clear. The comparison between static assignment, centralized coordination, and decentralized auctioning works well: it clearly highlights key trade-offs between resilience, message delays, and connectivity loss. Isolating the allocation logic from complex flight dynamics makes sense for the scope of the project, and using multiple metrics (recovery delay, workload balance, and communication overhead) gives a realistic picture of performance rather than focusing solely on speed.

One concrete improvement would be to walk the audience through a specific failure scenario step-by-step: illustrating exactly what happens when a drone drops out, how the timeout triggers, and how the remaining swarm coordinates to take over the unfinished work. Grounding the explanation in a clear, sequential example would make the trade-offs very clear.

### Ethics and sustainability

The ethics discussion is direct and honest about the potential dual-use risks of swarm coordination, especially given the defense context mentioned during the problem overview. The team makes strong, concrete commitments to research integrity by freezing experimental variables, reporting negative results, and maintaining transparency with their industrial partner. Acknowledging safe AI tool usage and data privacy is also a solid point.
