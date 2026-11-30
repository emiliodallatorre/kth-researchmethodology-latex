---
name: assess-report
description: Assess the final report (final-report/II2202-final-report.tex) against the II2202 grading rubric in meta/grading-rubric.md, compare with the previous assessment, and update meta/self-assessment.md and meta/revision-plan.md. Use when the user asks to assess, grade, score, or check the report against the rubric or grading criteria, or to see how a revision changed the expected grade.
---

# Assess the report against the grading rubric

Produce a repeatable, evidence-based assessment of the final report against the eight criteria of the course rubric, and record it so that successive assessments can be compared. The levels are estimates to guide revision; the mentor grades.

## Rules

- Do not edit the report text. The course does not allow AI-generated text in submissions; this skill only assesses. Fixes go into `meta/revision-plan.md` as actions for the authors
- Judge against the descriptors in `meta/grading-rubric.md`, quoting the descriptor that decides each level. A level needs evidence from the report (section and a short quote or a metric), not an impression
- Be strict and specific. Name what blocks the next level up. Do not raise a level because the work grew; raise it only when a gap named in the previous assessment is closed
- Treat compliance separately from quality: AI-generated text, a missing AI-use appendix, or a main text over 10 pages are blocking issues regardless of level
- Use simple, formal language and sentence case, as in `AGENTS.md`

## Steps

1. Read `meta/grading-rubric.md` (criteria and AI rules), `meta/self-assessment.md` (previous assessment, including its date and commit), and `meta/revision-plan.md` (open actions).
2. Record the state being assessed: `git log -1 --format='%h %cs'` and the current branch.
3. Compile a preview outside the repository, as `AGENTS.md` allows, and collect the metrics:
   ```sh
   S=<scratchpad>/assess && rm -rf "$S" && cp -r final-report "$S" && (cd "$S" && latexmk -lualatex -interaction=nonstopmode -halt-on-error II2202-final-report.tex > build.log 2>&1)
   python3 .claude/skills/assess-report/metrics.py final-report/II2202-final-report.tex --pdf "$S/II2202-final-report.pdf"
   ```
   If the build fails, report that as a blocking issue and assess from the source.
4. Read the whole report. For each of criteria 1 to 6, decide the level (A, B, C, D, E, or below E) with:
   - the deciding rubric descriptor
   - evidence for and against, with section references
   - the gaps that block the next level up
   - the change since the previous assessment, naming which earlier gaps were closed
5. Criteria 7 and 8 are individual and cannot be assessed from the report. List what the authors must be able to explain or defend at the seminar, based on the weakest points found in step 4.
6. Check compliance: main text at most 10 pages (references start on page 12 at the latest, with the abstract on page 1); AI use described in the main text and detailed in an appendix; no AI-generated text (ask the user whether each section has been rewritten by the authors, unless `meta/revision-plan.md` records it); no TODO markers or placeholder URLs in a submitted version.
7. Estimate the overall grade with the rule in the rubric: most criteria at the level or better and none significantly worse.
8. Update `meta/self-assessment.md`: the date, commit, branch, metrics table, summary table, and per-criterion sections. Keep a short "History" section at the end with one line per assessment (date, commit, levels for criteria 1 to 6, overall estimate), adding the new line rather than replacing earlier ones.
9. Update `meta/revision-plan.md`: tick actions that the report now satisfies, with where they landed, and add new actions for newly found gaps, under the matching criterion.
10. Commit both files with a conventional commit message (`docs(meta): ...`) and push to the current branch, following `AGENTS.md`. Never commit compiled PDFs.

## Reply to the user

Keep it short:
- a table with criteria 1 to 6: previous level, new level, and the one change that matters most
- blocking compliance issues, if any
- the overall estimate, and the two or three actions that would raise it most
