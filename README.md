# Incident Triage Agent

An agent that takes a bug report or incident alert, works out what kind of problem it is, gathers context from
several systems through MCP servers, and drafts a triage comment with a resolution plan. **Nothing is written to
the tracker until a person approves the draft.**

Built with Python, LangGraph, the official MCP Python SDK, Chroma, rdflib, FastAPI and pytest.

## How it works

```mermaid
flowchart LR
    A[incident] --> B[classify]
    B -- low confidence --> X[ask for details]
    B --> C[retrieve_context]
    C -- retryable tool error --> C
    C --> D[plan]
    D --> E{human approval}
    E -- approved --> F[execute: add_comment]
    E -- rejected --> G[summarize]
    F --> G

    C -.MCP.-> T[tracker server]
    C -.MCP.-> K[docs server]
    C -.MCP.-> I[ci server]
    K --- R[(Chroma runbook index)]
    K --- O[(OWL ontology)]
```

| Phase | What it does |
|---|---|
| classify | Picks a category (build_failure, outage, performance, auth_issue, data_issue, config_error), the service, a severity and a confidence score. Below 0.5 confidence the agent asks for more details and stops. |
| retrieve_context | Calls the MCP tools: runbook search, service lookup, similar past issues, and build status and logs when a build id is given. Retryable tool errors loop back (up to 3 attempts). If a tool keeps failing, the plan is built from what is available and says so. |
| plan | Builds the suggested steps and the draft comment. |
| human_approval | The graph pauses here (LangGraph `interrupt`). The state is saved in a checkpoint database, so you can quit and resume later. |
| execute | Posts the comment through the tracker server. |

## Setup

You need Python 3.10 or newer.

```bash
# 1. create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. install the dependencies
pip install -r requirements.txt

# 3. check that everything works (takes about 15 seconds)
python -m pytest -q
```

No API keys are needed. By default the agent uses a small keyword-based classifier (`rules-v1`) so that the tests
and evals give the same result on every run. See "Using Claude" below to switch to a real model.

With Docker instead: `docker compose up` runs the eval suite. `docker compose run --rm tests` runs the tests.

## Running it

### Triage one incident

```bash
python -m agent.cli --file data/sample_incident.json
```

or pass your own:

```bash
python -m agent.cli --id INC-910 --title "checkout-web build error" --body "yarn build fails" --build-id b-2008
```

The agent prints its draft comment and asks `Post this comment to the tracker? [y/N]`. Approved comments are
written to `data/out/comments.json`. Useful flags:

| Flag | Meaning |
|---|---|
| `--yes` | approve without asking |
| `--resume INC-910` | continue a run that was paused at the approval step |
| `--model rules-v2` | use another model version |
| `--backend claude` | use Claude instead of the rule-based classifier |

Try an incident with too little detail (`--title "something is wrong"`) to see the clarification path.

### Run the web demo locally

```bash
uvicorn web.main:app --reload
```

Open http://localhost:8000. Pick an example or write your own incident, read what the agent did phase by phase,
and approve or reject the draft comment. The API behind the page:

| Endpoint | Purpose |
|---|---|
| `POST /api/triage` | run an incident until it reaches the approval step |
| `POST /api/approve` | approve or reject a waiting run (`thread_id`, `approve`) |
| `GET /api/examples`, `GET /api/about`, `GET /health` | examples, eval summary, health check |

### Run the evaluation suite

```bash
python -m evals.run_eval                       # run the 50 golden cases and compare with evals/baseline.json
python -m evals.run_eval --model rules-v2      # model swap test: shows which cases regress
python -m evals.run_eval --update-baseline     # accept the current results as the new baseline
python -m evals.failure_analysis evals/results/rules-v2.json   # label each failure as agent, tool or data
```

The command exits with code 1 when a case that passed in the baseline now fails, which is what the GitHub Actions
workflow in `.github/workflows/eval.yml` uses to block a pull request.

### Run the chunking and embedding experiment

```bash
python -m knowledge.experiments
```

The table is saved to `docs/experiment_results.md`.

## The built-in functions (MCP tools)

Each server can also be started on its own, for example `python -m mcp_servers.tracker_server`, and connected to
any MCP client. Every tool returns `{"ok": true, "data": ...}` or
`{"ok": false, "error": {"type", "message", "retryable"}}`. Tools never raise.

| Server | Tool | What it does |
|---|---|---|
| tracker | `search_issues(query, limit=5)` | find past issues that look like the query |
| tracker | `get_issue(issue_id)` | issue body and resolution notes |
| tracker | `add_comment(issue_id, body)` | post a comment (the only tool that writes) |
| docs | `search_runbooks(query, top_k=3)` | RAG search over the runbooks, returns steps |
| docs | `get_service_info(service)` | owning team, default severity, dependencies and dependents from the ontology |
| ci | `get_build_status(build_id)` | status, branch and commit of a build |
| ci | `fetch_failure_logs(build_id, max_lines=40)` | last lines of the build log |

Error types: `timeout`, `rate_limited`, `upstream_error` (retried with exponential backoff, 0.5s then 1s),
`auth_error`, `not_found` (not retried) and `internal`. The shared code for this is in `mcp_servers/common.py`.

## Project layout

```
agent/          LangGraph graph, nodes, LLM backends, MCP client, CLI
web/            FastAPI app and the demo page (web/static/index.html)
mcp_servers/    tracker, docs and ci MCP servers, plus common.py (retry, auth, errors)
knowledge/      chunking, embedders, Chroma runbook store, ontology helpers, experiments
data/           runbooks, ontology.ttl, mock issues, builds and logs
evals/          golden.json (50 cases), eval runner, failure analysis, baseline
tests/          unit tests, an MCP integration test and web API tests
render.yaml     deployment settings for Render
DECISIONS.md    why each kind of fact lives in the ontology, the RAG index or the prompt
PLAYBOOK.md     patterns and problems found while building this
```

## Deploy for free on Render

Render's free web service runs this project as it is (about 300 MB of memory, under the 512 MB limit).
Vercel is not a good fit because it runs short-lived serverless functions, and this app keeps three MCP server
processes running.

1. Open `web/static/index.html` and change `GITHUB_URL` near the bottom to your repository link.
2. Push the project to a public GitHub repository (the `.gitignore` already leaves out local files).
3. On https://render.com sign in with GitHub and choose **New > Blueprint**, then pick your repository.
   Render reads `render.yaml` and sets everything up: install command, start command, health check, Python 3.11.
   (Without the Blueprint: **New > Web Service**, runtime Python, build command `pip install -r requirements.txt`,
   start command `uvicorn web.main:app --host 0.0.0.0 --port $PORT`, instance type Free.)
4. Wait for the first build (a few minutes). Your site is at `https://<service-name>.onrender.com`.
5. Put that link and the repository link at the top of your resume and in the repository description.

Things to know about the free plan:

- The service goes to sleep after about 15 minutes without traffic, and the first request afterwards takes
  30 to 60 seconds. Open the link yourself a minute before you send it or before an interview.
- Files are not kept between restarts. Approved comments are only stored until the next restart.
- Do not add `ANTHROPIC_API_KEY` or a `GITHUB_TOKEN` to the public service. The demo is meant to run on the
  offline classifier and fake data, so nobody can spend your money or write to your repositories.

## Using Claude or GitHub instead of the local defaults

Copy `.env.example` to `.env` and export the variables you need.

- **Claude:** set `ANTHROPIC_API_KEY`, then run with `--backend claude` (the model name is read from `LLM_MODEL`).
  The prompts are in `agent/llm.py`. I have not run this path against the live API in this repo's test suite.
- **GitHub issues:** set `TRACKER_BACKEND=github`, `GITHUB_REPO=owner/repo` and `GITHUB_TOKEN`. The tracker server
  then reads and comments on real issues. Its error handling is tested with a mocked HTTP transport.

## Limits

- The default classifier is keyword based. It exists to make the pipeline testable offline, not to be smart.
- Auth to GitHub uses a bearer token from the environment. OAuth flows are not implemented.
- The runbook index is rebuilt in memory when the docs server starts. That is fine for a few dozen runbooks.
- The model comparison (`rules-v1` vs `rules-v2`) uses a version that was changed on purpose, to show how the
  regression report works.
