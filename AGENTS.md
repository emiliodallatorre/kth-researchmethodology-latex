# Agent instructions

## Repository conventions

- Compile LaTeX only to produce a preview PDF for the user, with LuaLaTeX, in a directory outside the repository (for example a scratchpad). Never commit compiled PDFs or LaTeX build files; figure PDFs in a document's `figures/` folder are sources and are committed
- Use sentence case for all headings and titles
- Do not end `itemize` or `enumerate` items with periods or commas
- Appendix space is not constrained; tables and visual artifacts may use `[htbp]` or `[h!]` placement and detailed schematic layouts
- Keep language simple, formal, and objective. Do not invent data or claims; clarify uncertainty
- Check report work against the course rubric in `meta/grading-rubric.md`, and update `meta/self-assessment.md` after each revision round.
- Also check report, slide, and opposition work against the course guidance in `exam-preparation/` (assignment instructions, common teacher comments, and writing lectures); add new course material there as Markdown transcriptions
- Store feedback received on the project (teachers, peers, partners) in `feedback/` as Markdown, one file per piece of feedback
- Store videos (`*.mp4`) with Git LFS, as configured in `.gitattributes`; do not commit simulator event logs or trajectories

## Git workflow

- For large, self-contained edits requested by the user, commit the completed work using conventional commit messages
- Split independent changes into separate conventional commits
- Do not include unrelated pre-existing changes in a commit
- Always keep the remote updated: push each commit to the current branch's remote as soon as it is made
