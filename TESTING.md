# QA Test Report — MCP Learning Path Generator

**Application:** Model Context Protocol (MCP) — Learning Path Generator  
**Stack:** Python 3.11, Streamlit, LangGraph, `langchain-mcp-adapters`, `langchain-google-genai` (`gemini-2.5-flash`), Composio Connect MCP  
**Environment:** Windows, local virtual environment (`venv`), `http://localhost:8501`

---

## 1. Test Scope

- **Functional Testing:** Input validation, `.env` credential loading, secondary tool selection (`Notion` / `Drive`), and learning path generation.
- **Integration Testing:** Gemini LLM API connectivity, Composio MCP server tool discovery (`streamable_http`), active OAuth account bindings (`YouTube`, `Notion`, `Google Drive`), and end-to-end tool execution.
- **Error Handling & Resilience:** Handling third-party API quota limits (`403 quotaExceeded`), non-string Gemini content block payloads, and legacy/deprecated endpoint migration.
- **Security Testing:** Secret isolation via `.env`, `.gitignore` enforcement, and `git status` verification before committing.

---

## 2. Test Cases & Execution Results

| ID | Category | Test Case | Expected Result | Actual Result / Notes | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Security | Verify `.env` and `venv/` are excluded by `.gitignore` | `git status` does not show `.env` or `venv/` as untracked/staged | Verified with `git status`; `.env` and `venv/` are ignored | **Pass** |
| **TC-02** | Integration | Verify `GEMINI_API_KEY` loads from `.env` and authenticates with `gemini-2.5-flash` | LLM returns a valid text response without exposing keys | Verified via `google-genai` and `ChatGoogleGenerativeAI` | **Pass** |
| **TC-03** | Integration | Verify Composio Connect MCP endpoint (`https://connect.composio.dev/mcp`) with `x-consumer-api-key` | MCP client retrieves available Composio meta-tools | Retrieved 12 MCP tools (`COMPOSIO_SEARCH_TOOLS`, `COMPOSIO_MULTI_EXECUTE_TOOL`, etc.) | **Pass** |
| **TC-04** | Integration | Verify active OAuth connections for YouTube, Notion, and Google Drive | All three toolkits report `active` default accounts | Verified `youtube`, `notion`, and `googledrive` active in Composio | **Pass** |
| **TC-05** | Functional | End-to-end run with goal `"I want to learn Python basics in 2 days"` and secondary tool `Notion` | Agent searches YouTube videos, creates a Notion page, and outputs links | Notion page created (`Python Basics in 2 Days Learning Path`); YouTube search returned real video IDs | **Pass** |
| **TC-06** | Output Format | Parse LangChain `AIMessage.content` list blocks cleanly in Streamlit | UI renders clean markdown text instead of raw dict payloads (`[{'type': 'text', ...}]`) | Fixed via `_extract_text()` helper in `app.py` | **Pass** |
| **TC-07** | Error Handling | Handle YouTube `YOUTUBE_LIST_CHANNELS` / playlist `403 quotaExceeded` gracefully | Agent falls back to verified `YOUTUBE_SEARCH_YOU_TUBE` `watch?v=` URLs instead of fabricating links | Observed `403 quotaExceeded` on shared OAuth quota; added fallback guidance in `utils.py` | **Pass (Mitigated)** |
| **TC-08** | Functional | Missing learning goal / missing required config validation in UI | Button shows warning/error message and keeps `is_generating` reset | Validation logic & `finally` guard implemented in `app.py` (pending manual UI click check) | **Pending** |
| **TC-09** | Functional | End-to-end run with secondary tool `Drive` selected | Agent creates and populates a Google Drive document | Pending manual UI run (Drive account verified active) | **Pending** |

---

## 3. Key Defects Found & Fixed During Testing

1. **Legacy Pipedream/Composio v3 Endpoints Deprecated (`503 DEPLOYMENT_PAUSED` / UI removed):**
   - *Root Cause:* The starter repo targeted legacy per-app Pipedream URLs, which are no longer served on `mcp.pipedream.com`.
   - *Fix:* Adapted `utils.py` to support Composio's `https://connect.composio.dev/mcp` endpoint (`streamable_http` + `x-consumer-api-key` header) while keeping standalone MCP URL compatibility.
2. **Raw Dictionary Output & Progress Section Bug in `app.py`:**
   - *Root Cause:* `langchain-google-genai` returns `AIMessage.content` as a list of content blocks containing signature metadata, and `app.py` updated `last_section` before comparing it.
   - *Fix:* Added `_extract_text()` to extract clean text, filtered `AIMessage` / `ToolMessage` cleanly, and fixed `prev_section` tracking + `finally` reset.
3. **YouTube Shared OAuth Quota Limit (`403 quotaExceeded`):**
   - *Root Cause:* Calling `YOUTUBE_LIST_CHANNELS` on shared managed OAuth credentials returned HTTP `403 quotaExceeded`, causing the agent to emit a generic YouTube search link.
   - *Fix:* Updated system guidance in `utils.py` so the agent preserves real `watch?v=<videoId>` URLs returned by `YOUTUBE_SEARCH_YOU_TUBE` if playlist creation hits quota limits.
