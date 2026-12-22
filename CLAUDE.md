# Working on PolicyFlip

- This project may become a research paper. Update `docs/RESEARCH_LOG.md` in the same change as the work: decisions, alternatives,
  reasons, problems and outcomes, including bad results. Add corrections; don't rewrite old entries.
- Write the plan and pass/fail line before a run, and the result after it.
- `insurance` is held out. Never use it in training data, prompt examples or to choose settings.
- Choose settings on `data/dev.jsonl`, never on `data/pilot.jsonl` or the final test.
- Run `python -m unittest` before committing.
- No AI co-author or "generated with" lines in commits or pull requests. AI help is disclosed in the research log.
