# Pakistan Jobs Briefing Desk

Multi-agent research system focused on **tech / AI jobs in Pakistan**, with city coverage for **Islamabad, Lahore, and Rawalpindi**.

Inspired by a course multi-agent research layout, but **not a copy**: Groq instead of OpenAI, prompt files, multi-URL reading, critic **rewrite loop**, and a tri-city jobs domain.

---

## How it runs (pipeline)

```text
Topic
  → Scout      (web search via Tavily)
  → Librarian  (scrape 2–3 URLs)
  → Editor     (structured briefing)
  → Reviewer   (score + OK / NEEDS_REVISION)
  → Editor     (rewrite, max 2 rounds)
  → outputs/report.md
```

| Part | File(s) | What it handles |
|------|---------|-----------------|
| **LLM** | `llm.py` | Shared Groq chat model for every agent/chain |
| **Tools** | `src/tools/tools.py` | `web_search` (Tavily), `scrape_url` (trafilatura / readability / BeautifulSoup) |
| **Prompts** | `prompts/*.md` | System instructions per role (not LangChain Hub) |
| **Scout** | `src/agents/agents.py` → `build_scout_agent` | Finds sources; must think about all three cities |
| **Librarian** | `build_librarian_agent` | Picks URLs and scrapes deeper content |
| **Editor** | `build_editor_chain` / `build_rewrite_chain` | Writes / revises the tri-city report |
| **Reviewer** | `build_reviewer_chain` | Quality check; can send report back to Editor |
| **Pipeline** | `src/pipelines/pipeline.py` | Runs steps in order, saves markdown |
| **CLI** | `main.py` | `uv run python main.py` or pass a custom topic |
| **UI** | `app.py` | Streamlit desk: topic input, live pipeline cards, search/scrape expanders, report + download |
| **Outputs** | `outputs/` | `report.md` (+ timestamped copies) |

---

## Setup

```bash
uv sync
```

`.env`:

```dotenv
GROQ_API_KEY=...
TAVILY_API_KEY=...
```

---

## Note on Groq limits

Free-tier Groq caps output tokens tightly. Briefings are kept short on purpose; if you see `429` / OTPM errors, wait ~1 minute and re-run.

## Run

```bash
# CLI (default tri-city AI/software jobs topic)
uv run python main.py

# Custom topic
uv run python main.py "Fresh graduate software jobs in Lahore and Islamabad"

# Streamlit UI
uv run streamlit run app.py
```

---

## Vs course example

| Course | This project |
|--------|----------------|
| Generic world research | Pakistan jobs · ISB / LHE / RWP |
| OpenAI | Groq |
| Inline prompts only | `prompts/` markdown files |
| Critic stops after feedback | Rewrite loop (max 2) |
| Often 1 scrape | Librarian aims for 2–3 URLs |
| Report mainly in UI | Also saved under `outputs/` |

---

## Project tree

```text
.
├── app.py
├── main.py
├── llm.py
├── prompts/
│   ├── scout.md
│   ├── librarian.md
│   ├── editor.md
│   └── reviewer.md
├── outputs/
├── src/
│   ├── agents/agents.py
│   ├── tools/tools.py
│   └── pipelines/pipeline.py
└── pyproject.toml
```
