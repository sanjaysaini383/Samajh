# Pipeline evaluation runs

Every file here is written by `scripts/eval_pipeline.py`, which runs chapters through a Samajh
server and records what the pipeline reports for each one: check pass rate on the first try and
after the retry, paragraphs that need review, second-model flags, unofficial terms, items written
and items flagged by the answerability check, token usage, estimated cost and seconds per stage.

```bash
python scripts/eval_pipeline.py --api http://localhost:8000 --samples chemical_reactions motion
python scripts/eval_pipeline.py --api http://localhost:8000 --files ch1.txt ch2.txt --title-prefix "NCERT 11"
```

The script prints a Markdown table and writes `pipeline_<timestamp>.json` next to this file.
A run against the mock provider describes the mock, not a model, and the file says so.

**No run against a real model has been recorded yet.** When one has, its JSON file sits here and
every number on a slide points at it.
