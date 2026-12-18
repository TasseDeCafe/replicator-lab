"""One text-only model turn per experiment. No tools, database or filesystem access."""
import json
import os
from urllib.request import Request, urlopen

from compiler import PUSHES
from research.opening import NEXT, OPENING, PUSHES_308
from research.generator import FUNCTIONS

INSTRUCTIONS = """You are one Life researcher, engineer and reviewer. Work in that order.
Use the goal, remaining budget, prior evidence and literature in the supplied JSON.
Review the last result critically, including failure stages, trade-offs vs references,
what would reverse your conclusion, and a follow-up that responds to the evidence.
Then rank at least two fresh ideas by likely width savings, uncertainty and test cost.
Implement the best as a deterministic SQLite generator. You control the algorithm.
You cannot verify results. Only the independent 3-copy verifier can do so.
Reply with exactly one JSON object. No Markdown. Format:
{"review":"evidence and limitations","would_change":"...","next":"...",
 "experiment":{"ideas":[{"idea":"...","savings":"...","uncertainty":"...","cost":"..."}, ...],
 "hypothesis":"...","assumption":"...","prediction":"...","test":"...",
 "sources":["..."],"sql":"..."}}
Set experiment to null to finish, including when there are no variants or only
one call left. Reserve a review call. Use a LIMIT to share variants across turns.

Only May 8 opening replacements are supported (family defaults to "may8").
Other family values are marked unsupported. Each starts at time zero with a
NE glider and must push a block by (154,-154) without debris by tick 17000.
Keep all gaps >=90 including the transition to the first unchanged pulse at
arrival - gain. Gain in ticks must be a multiple of 120. Gain 120 shortens
width and height by 15 and the copy period by 240. Fewer pulses save population.
Compare the *whole* local state after the following instructions. All suffix
pulses move earlier by gain, preserving order and relative timing.
A push of size p advances the block by p/2 on each axis. A final gap is
a minimum wait, not an extra pulse. Vary, merge, delete or invent pushes.
SQLite tables: opening(i,t,gap,push,step) indexed from 0, optimized opening
absolute times and recipe gaps including terminal waits; pushes(push,step,gap)
for every recipe; numbers(n) from -256 to 256; settings(seed,arrival,budget).
Return four columns per row: text label (<=128 chars), integer suffix weight
(0 shortest, 60 intermediate, 150 fewest cells), integer gain vs optimized
opening, and comma-separated absolute pulse times (max 160, no terminal wait).
Example control: SELECT 'control',0,0,group_concat(t) FROM
(SELECT t FROM opening ORDER BY i). Order aggregations and rows deterministically.
Only a single read-only SELECT with optional CTEs. Allowed functions: """ + ", ".join(sorted(FUNCTIONS))

SOURCES = {
    "https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/p120_backwards/how_to_use_oncoming.md":
        "Test equivalent intermediate states, then schedule viable alternatives. Check follow distance.",
    "https://conwaylife.com/forums/viewtopic.php?p=236178#p236178":
        "Provenance of the block pushes transcribed in compiler.PUSHES.",
}


def prompt(summary):
    return dict(instructions=INSTRUCTIONS, literature=SOURCES, opening=OPENING,
                pushes=PUSHES, sequence=PUSHES_308, arrival=NEXT, research=summary)


def ask(model, message, timeout):
    """Use a tool-free OpenAI-compatible chat endpoint. No shell or code execution."""
    url = os.environ.get("RESEARCH_BASE_URL", "http://127.0.0.1:11434/v1")
    headers = {"Content-Type": "application/json"}
    if key := os.environ.get("RESEARCH_API_KEY"):
        headers["Authorization"] = "Bearer " + key
    data = dict(model=model, messages=[dict(role="user", content=json.dumps(message))],
                response_format={"type": "json_object"}, max_tokens=4096)
    request = Request(url.rstrip("/") + "/chat/completions", json.dumps(data).encode(), headers)
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read(262144))["choices"][0]["message"]["content"]


def validate(answer):
    def fields(obj, names):
        if not isinstance(obj, dict) or not all(isinstance(obj.get(k), str) and obj[k].strip()
                                                for k in names.split()):
            raise ValueError("Expected text fields: " + names)
    fields(answer, "review would_change next")
    exp = answer["experiment"]
    if exp is None:
        return
    fields(exp, "hypothesis assumption prediction test sql")
    if len(exp["sql"]) > 16384:
        raise ValueError("Generator too large")
    if not isinstance(exp["ideas"], list) or len(exp["ideas"]) < 2:
        raise ValueError("Rank at least two ideas")
    for idea in exp["ideas"]:
        fields(idea, "idea savings uncertainty cost")
    if not isinstance(exp["sources"], list) or not exp["sources"] or not all(
            isinstance(link, str) and link for link in exp["sources"]):
        raise ValueError("Expected a list of sources")
