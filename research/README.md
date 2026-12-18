# Agent-led opening experiments

The first search space is the opening block move of the May 8 family. The agent can write an algorithm that inserts, removes, combines or retimes pulses and selects a compiled suffix. It can change the algorithm between batches. Its only executable output is a read-only SQLite query. A new construction arm or a different replication geometry needs a new adapter and reviewed verification rules.

Use Python 3.10+ on macOS or Linux, Golly 5.1 and `bgolly` on PATH. The runner uses POSIX signals, process groups and file locks. Commands below run from the repository root.

## Start a new investigation

Use a model endpoint that accepts OpenAI-compatible Chat Completions with JSON object output. Set `RESEARCH_MODEL` to a model available at that endpoint. The default base URL is `http://127.0.0.1:11434/v1`. Set `RESEARCH_BASE_URL` to select another endpoint and `RESEARCH_API_KEY` if it requires a bearer token. Only `--model` makes network requests. The endpoint receives the objective, local recipes, literature notes and the campaign summary, including prior proposals and results.

```sh
python3 -m research run build/live --model "$RESEARCH_MODEL" \
  --goal "Reduce May 8 width. Change the opening collisions and retain population trade-offs." \
  --target 30000 --seed 7 --seconds 600 --variants 3000 --calls 5 --checks 2 \
  --memory 512 --timeout 180
python3 -m research report build/live
```

The [prompt and response contract](agent.py) asks one agent to rank ideas, predict an outcome and implement a falsifiable test. After each batch the same agent sees the results, reviews the failures, states what would change its conclusion and can write the next generator. A final response with `"experiment": null` ends the campaign. Reserve a turn for that review. The model receives summaries of the closest failures, including the coordinates of small residues. Give a sufficiently large context window for the prior turns. Literature notes are curated inputs, with links. There is no automatic web access.

Two offline modes use the same protocol.

- For an agent already working in this checkout, omit `--model`. The runner writes `01.prompt.json` in the campaign directory and pauses. The agent writes `01.json` there and runs `python3 -m research resume build/live --seconds 300`. Repeat for `02.json`, etc. An unanswered prompt costs no turn. A new conversation can pick up the latest prompt and journal.
- For a reproducible run, use `--replies experiments/opening` with the [recorded agent responses](../experiments/opening/README.md). These include the generated queries and the evidence-based review. The runner performs the simulations again. The responses are specific to those inputs and budgets.

## Budgets and restarts

| Option | Scope |
| --- | --- |
| `--seconds` | Wall time for this invocation, including loop recovery and evaluation. Default 300. |
| `--calls` | Maximum agent turns for the journal, including failed requests and reviews. Default 3. |
| `--variants` | Maximum generated rows across turns, including duplicates. Default 2,000. |
| `--checks` | Maximum attempts at independent verification across turns. Default 1. Zero runs only the local pipeline. |
| `--memory` | HashLife cache in MB for each serial bgolly job. Default 512. This excludes Python and the model server. |
| `--timeout` | Seconds per bgolly or model invocation. Default 180. A generator gets at most 15 seconds and a 32 MiB SQLite heap. |

A campaign has one writer and one simulator at a time. **Ctrl-C**, SIGTERM or a deadline pauses work. A partially evaluated trial is retried from its recorded inputs. Completed trials survive. Stop or wait for the writer before replaying. Reports are available during a run.

```sh
python3 -m research resume build/live --model "$RESEARCH_MODEL" --seconds 300
python3 -m research report build/live --json
```

Use the same actor option when resuming. Reservations happen before a model call or full verification. An interrupted attempt still consumes that slot. `resume --add-checks 1` explicitly grants another attempt and requeues deferred candidates. Timeouts and infrastructure errors stop evaluation and remain retriable. Generator errors are shown to the agent on its next turn. Use a new directory for a fresh campaign.

## What gets executed

The [generator](generator.py) runs in an isolated interpreter with a private in-memory database. Its authorizer allows reads, CTEs and selected deterministic functions. It cannot attach the journal, write tables or load extensions. The SQL file for each experiment lives under `experiment-NN/generate.sql`. The exact source and its SHA-256 are in the journal. Keep the runner and verifier in a trusted checkout. This separation is designed for text-only agents, with no shell or file tools granted by the runner.

A query returns one row per variation. Its columns are a label, a suffix weight (0, 60 or 150), ticks gained over the optimized opening, and comma-separated absolute pulse times. The final wait is omitted. Labels do not affect identity. The available tables are `opening(i,t,gap,push,step)`, `pushes(push,step,gap)`, `numbers(n)` and `settings(seed,arrival,budget)`. The unchanged shortest control is

```sql
SELECT 'control', 0, 0, group_concat(t) FROM (SELECT t FROM opening ORDER BY i)
```

1. **Geometry.** Recalculate conditional width bounds from both decoded windows. Compile the selected suffix, enforce a whole number of gun intervals, the return time and at least 90 ticks between pulses. The target guides the agent. A conditional bound does not discard useful incremental improvements.
2. **Component.** Fire the NE gliders at a 2×2 block at (40, −43). At tick 17,000 every cell must match the block displaced by (154, −154). A shifted block or any residue fails.
3. **Context.** Include the following 72 unmodified arrivals. Align the candidate and original clocks at the first rewritten window and compare all coordinates, including moving gliders and debris. Check the required arrival times separately. This conservative filter may reject designs that deliberately carry debris into a later window.
4. **Assembly and promotion.** Assemble the entire seed and save its Macrocell file. A [fresh worker](certify.py) gets the seed, family, trim and resource limits. It reconstructs the original landmarks and calls the unchanged [verifier](../verify.py) under B3/S23. It checks the complete first lap and three successive copies, including older machines, the 168-row offset and 729-tick lead. The agent cannot specify the check depth or a verdict. Unreviewed families are unsupported. Only independent successes can enter the four-metric Pareto frontier. Saved reference reports appear separately.

## Journal and replay

`journal.sqlite` stores configuration, source and binary fingerprints, run budgets, prompts, answers, parent turns, generator hashes, batch labels, canonical inputs, outcomes, timings, attempts, scores and checkpoint hashes. `patterns/` holds assembled seeds, **including speculative ones**. Only use the verified list to identify successes. Equivalent pulse times, gains and suffix parameters reuse a result across queries within the same journal. Both rejections and successes are cached. Changing the data, runner, compiler, simulator, SQLite version or verification rules requires a fresh campaign or restoration of the recorded revision.

For the [recorded example](../experiments/opening/README.md), use these commands after the run finishes.

```sh
python3 -m research replay build/demo 896
python3 -m research replay build/demo 896 --prefix 59
python3 -m research replay build/demo 1954 --seconds 300
```

Replay bypasses cached outcomes, reruns the recorded pulse schedule in temporary storage and checks the result against the journal, including hashes for verified copies. A prefix inspection instead prints the isolated cells and digest at tick 17,000. Replay has a separate time budget and never promotes a candidate.
