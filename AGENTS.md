# Agent instructions

## Repository conventions

- Never compile LaTeX. Do not run `latexmk`, `pdflatex`, or any other LaTeX compilation commands
- Use sentence case for all headings and titles
- Do not end `itemize` or `enumerate` items with periods or commas
- Appendix space is not constrained; tables and visual artifacts may use `[htbp]` or `[h!]` placement and detailed schematic layouts
- Keep language simple, formal, and objective. Do not invent data or claims; clarify uncertainty
- Store videos (`*.mp4`) with Git LFS, as configured in `.gitattributes`; do not commit simulator event logs or trajectories

## Git workflow

- For large, self-contained edits requested by the user, commit the completed work using conventional commit messages
- Split independent changes into separate conventional commits
- Do not include unrelated pre-existing changes in a commit
- Always keep the remote updated: push each commit to the current branch's remote as soon as it is made
