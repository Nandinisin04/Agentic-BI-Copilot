# Agentic BI Copilot

Ask your data questions in plain English and get back a real answer — the
SQL that was run, a chart, and a plain-language explanation, all checked
against the actual numbers before you see them.

Upload a CSV or connect a Postgres database, type something like *"why did
revenue drop in Q3?"*, and the system figures out the schema, writes and
validates the SQL, runs the numbers, builds a chart, and explains what it
found.

![Home screen](docs/screenshots/home.jpg)

## The one rule everything follows

The LLM never does math. It reads your question, writes SQL, and writes the
explanation — but every number that ends up on screen was calculated in
Python or SQL, not guessed by the model. SQL gets validated before it runs.
Every numeric claim in the final explanation gets checked against the real
computed values before it's shown. If a claim doesn't check out, the
explanation gets rewritten with the correct numbers instead of just being
shipped anyway.

That's really the whole pitch: an LLM that plans and explains, and a
deterministic engine underneath that actually does the work.

![Connected to a database, ready to ask](docs/screenshots/connected-query.jpg)

## How it's put together

A React frontend talks to a FastAPI backend. The backend orchestrates a few
cooperating pieces through a LangGraph workflow:

- **SQL agent** — turns your question into SQL, checks it for safety and
  correctness (no destructive statements, only real tables/columns), runs
  it, and retries with the error fed back in if something's wrong.
- **Analysis agent** — once there's a result set, runs the relevant stats on
  it (trends, comparisons, correlations, outliers, growth rates...) in
  Pandas, then picks and renders a chart.
- **RAG agent** — pulls in any business documents you've uploaded so answers
  can reflect context that isn't in the database.
- **Validation agent** — extracts every number the LLM claims in its
  explanation and cross-checks it against what was actually computed.

Uploaded CSVs get loaded into an in-memory SQLite database on the fly, so
the same SQL agent that queries your Postgres database can query a
spreadsheet too — no separate code path.

## Features

- Upload a CSV/Excel file or connect a live Postgres database
- Automatic schema and column profiling
- Natural-language questions → validated, executed SQL
- Automatic statistical analysis and interactive Plotly charts
- Business documents (txt/md/pdf) as extra context for answers
- Every answer comes with a validation report showing which claims checked out
- A 50-question benchmark suite with known ground-truth answers, so you can
  actually measure accuracy instead of eyeballing it

![Benchmark suite](docs/screenshots/benchmark.jpg)

## Tech stack

React (Vite) · FastAPI · Anthropic API · LangGraph · Pandas/NumPy ·
PostgreSQL · ChromaDB + LlamaIndex · Plotly · MCP · Docker

## Running it

```bash
git clone <this-repo>
cd agentic-bi-copilot
cp .env.example .env   # add your ANTHROPIC_API_KEY
docker-compose up
```

Then open **http://localhost:5173**. The backend runs at `:8000`
(`/health` for a quick check), ChromaDB at `:8001`.

For a production-style build (nginx-served frontend, non-root backend
container):

```bash
docker compose -f docker-compose.prod.yml up --build
```

## Try the benchmark

There's a fixed-seed sample sales dataset with known correct answers built
in. Run all 50 questions through the system and see how it scores:

```bash
curl http://localhost:8000/benchmark/run
```

or just hit **Run Benchmark** on the `/benchmark` page. It breaks accuracy
down by question type (aggregation, filtering, joins, time trends, etc.)
and shows exactly which questions it got wrong and why.
