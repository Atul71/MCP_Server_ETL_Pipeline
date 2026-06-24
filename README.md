# MCP Server ETL Pipeline Project

MCP-powered data pipeline for the City of Gainesville Crime Responses dataset. Uses Model Context Protocol (MCP) servers for extraction, transformation, and loading, with an LLM (via NavigatorAI) orchestrating the ETL workflow.

---

## Setup and Usage Instructions

### Prerequisites

- **Python 3.11+**
- **uv** 
- **NAVIGATOR_API_KEY** — API key for NavigatorAI (UF). Obtain from your course or IT and set in `.env`.

### Clone and Install

```bash
git clone <your-repo-url>
cd assignment1
uv sync
```


### Environment

1. Copy the example env file and add your key:
   ```bash
   cp .env.example .env
   ```
2. Edit `.env` and set:
   ```
   NAVIGATOR_API_KEY=your_key_here
   ```
3. Ensure the **data/** directory exists (required for SQLite output):
   ```bash
   mkdir -p data
   ```

### Start MCP Servers and Run the Pipeline

The orchestration script **starts the MCP servers automatically** via stdio (no separate terminals needed). From the project root:

```bash
uv run python pipeline.py
```

This will:

1. Spawn the extract, transform, and load MCP servers
2. Connect to NavigatorAI and send the incidents schema (from the extract server resource) to the LLM
3. Let the LLM run the ETL: fetch data → detect anomalies → clean/transform → save to SQLite → generate summary

### Run the Full Pipeline End-to-End

- **Single command:** `uv run python pipeline.py`
- The LLM decides how much data to fetch, which transformations to apply, and what summary to produce. Completion is indicated by the log message `Pipeline orchestration complete!` and the final LLM response printed to the console.

### Run Tests

```bash
uv run pytest -v
```

Or with shorter tracebacks:

```bash
uv run pytest -v --tb=short
```

### Expected Output / Verification

- **Pipeline:** Console logs show connection to each MCP server, "Loaded resource: schema://incidents", then LLM tool calls (e.g. `fetch_incidents`, `detect_anomalies`, `clean_dates`, `save_to_sqlite`, `generate_summary`). Success: `Pipeline orchestration complete!` and a final summary from the LLM. Processed data is written to **data/incidents.db**.
- **Tests:** All tests in `tests/test_extract.py`, `tests/test_transform.py`, and `tests/test_load.py` should pass (mocked HTTP and DB).
- **Database:** After a successful run, you can inspect `data/incidents.db` with any SQLite client or: `uv run python -c "import sqlite3; print(sqlite3.connect('data/incidents.db').execute('SELECT name FROM sqlite_master WHERE type=\"table\"').fetchall())"`.

---

## Pipeline Comparison

### Flexibility

The LLM can adapt to data quality issues by choosing which tools to call and in what order (e.g. run `detect_anomalies` first, then decide whether to clean dates or categorize). It can retry or adjust when tools return errors (e.g. malformed JSON or missing columns). A traditional script would need hard-coded branches for each contingency.

### Transparency

Tool calls and their results are logged (e.g. "LLM calling tool: …"). The final response typically explains what the LLM did. For deeper transparency, you can log the full message history or the system prompt (including the schema) that was sent. Understanding *why* a specific tool was chosen still requires interpreting the model's behavior, since the reasoning is not step-by-step logged by default.

### Reliability

The LLM can occasionally make mistakes (e.g. wrong argument types, calling tools in a suboptimal order, or malformed JSON). This project mitigates that by: (1) validating and parsing tool arguments (JSON) and returning clear error messages on failure; (2) including the schema in the system prompt so the LLM knows the data shape; (3) instructing it not to call `fetch_incidents` repeatedly to avoid context overflow. When the LLM sends invalid input, the pipeline feeds the error back as tool result so the LLM can correct and continue.

### Performance

Execution time is dominated by LLM round-trips and token usage: each tool call requires a request/response cycle. A traditional ETL script would run in seconds with no API calls; this pipeline typically takes longer and consumes tokens for each decision and tool call. The trade-off is flexibility and natural-language steering versus predictable, fast, scripted execution.

---

## Known Bugs and Technical Limitations

1. **JSON argument instability (LLM syntax errors)**  
   With larger payloads (e.g. >10 incidents), the LLM often produces malformed JSON when passing data between tools, leading to `json.loads()` errors in `pipeline.py` (e.g. *Extra data*, *Expecting ',' delimiter*). The model must re-emit the full API response as a tool argument; longer strings increase the chance of syntax mistakes. **Workaround:** Use a small `$limit` (e.g. 5–10 records) so the JSON stays within a reliable generation size.

2. **Context window overflow (negative token error)**  
   The run can stop with a `BadRequestError` and a negative `max_tokens` value (e.g. *got -7867*) after the first or second tool call. Tool outputs (raw crime data) are appended to the message history, so the conversation can exceed the NavigatorAI/gpt-oss-120b context limit. **Mitigation:** System prompt instructs the LLM not to fetch recursively and to use a limited sample size so total history stays under the token cap.

3. **State management across MCP servers**  
   Transform and load servers run in separate processes and cannot access in-memory state in the extract server. The LLM must hold the full data payload in the chat history to pass it from Extractor → Transformer → Loader, which contributes to context bloat and the JSON errors above. There is no shared DB or file handoff; the LLM effectively acts as the transport layer.

---

## Bugs and Assumptions

- **data/ directory:** The load server writes to `data/incidents.db`. The `data/` directory must exist before running the pipeline or load steps will fail. The project does not create it automatically.
- **Extract server on failure:** If the Gainesville API request fails, `fetch_incidents` may return `None` and only print an error. Callers (e.g. `get_incident_types`) can then see empty or inconsistent state. Consider returning a structured error string or re-raising after logging.
- **API availability:** The pipeline depends on the Gainesville Open Data API (`https://data.cityofgainesville.org/resource/gvua-xt9q.json`) and the NavigatorAI endpoint. Failures or rate limits will affect extraction and orchestration.
- **NavigatorAI model:** The script uses a specific model (e.g. `gpt-oss-120b`). Behavior and token usage may differ if the model or API changes.
- **Single process:** MCP servers are launched as child processes by the pipeline. Running multiple pipeline instances concurrently may require care (e.g. different DB paths or ports if you later add network servers).
- **SQLite path:** The DB path is hard-coded as `data/incidents.db` relative to the current working directory. Running from a different directory can create or use a different file.
- **Dependencies:** `pipeline.py` uses `load_dotenv()`; if not using `uv sync` from this project, ensure `python-dotenv` is installed (and consider adding it to `pyproject.toml`).
