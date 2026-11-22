# Offline evaluation

The query set is based on the 15 lessons listed in [Illustrative Mathematics, Grade 7, Unit 2](https://im.kendallhunt.com/MS_ES/students/2/2/index.html). It contains 20 tuning and 20 held-out Spanish queries, including clarification requests and out-of-scope cases. Positive examples accept either a lesson number from the API catalog or a listed exact activity ID.

Run against a locally started API:

```powershell
python eval/run.py --base-url http://127.0.0.1:8000
```

The runner calls `GET /actividades`, posts each query to `POST /evaluacion/recuperar` and `POST /buscar`, and writes JSON plus a Markdown summary. Set `--baseline-path` to change the direct retrieval route. A disabled or failing route is recorded per query as an error; it is not counted as a successful abstention. Generated `results.json` and `results.md` are ignored by Git. No benchmark results are checked in or claimed until a real run is made.

Win criteria: on answerable queries, top-3 retrieval includes an accepted activity and the full flow returns `found` with an accepted activity. Clarification and no-evidence cases count as successful when the returned status matches the expected status. The report also includes latency, correct and false abstentions, and reported model calls.
