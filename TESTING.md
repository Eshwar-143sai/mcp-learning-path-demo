# Testing Report: Learning Path Generator (MCP)

## 1. Scope

This document covers functional, negative, and output-quality testing of the Streamlit Learning Path Generator. The app takes a learning goal, uses a Gemini agent with MCP tools to build a day-wise plan, writes it to Notion or Google Drive, and creates a YouTube playlist.

**Out of scope:** load/performance testing, security penetration testing, and testing of the third-party services themselves (Gemini, YouTube, Notion, Google Drive).

## 2. Test Environment

| Item | Value |
|---|---|
| OS | Microsoft Windows NT 10.0.26300.0 (Windows 11) |
| Browser | Built-in Chromium webview browser (against `http://localhost:8501`) |
| Python | 3.11.1 (`Streamlit 1.68.0`) |
| App run command | `streamlit run app.py` |
| Model | Gemini (`gemini-2.5-flash` via `GEMINI_MODEL` default) |
| MCP provider | Composio Connect MCP (using active YouTube, Notion, Google Drive, and later Google Docs connections) |
| Date tested | 2026-12-14 |

## 3. Test Cases

Status values: **Not run**, **Pass**, **Fail**, **Blocked**.

| ID | Area | Test Case | Steps / Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-01 | Functional | Happy path with Notion | Select Notion. Goal: `I want to learn python basics in 3 days`. Click Generate. | Progress shown, Notion page created, playlist created. Output has a document link and a playlist link. All checks show ✅. | Progress steps reached `All steps completed! 🎉`. Notion page `Python Basics in 3 Days Learning Path` created (`www.notion.so`), plus 3 direct YouTube watch links, but **no playlist was created** due to YouTube API quota limits. Run Summary: `Time taken: 27s`, `Tool calls: 4`, `Tool errors: 1`; `✅ Document link found`, `❌ Playlist link missing` + missing-link warning. | Fail |
| TC-02 | Functional | Happy path with Drive | Select Drive. Same goal as TC-01. | Google Doc created, playlist created. Both links shown. All checks show ✅. | Initial run halted requesting Google Docs OAuth (`Please authenticate Google Docs...`). Run Summary: `Time taken: 35s`, `Tool calls: 6`, `Tool errors: 2`; `❌ Document link missing`, `❌ Playlist link missing` + warning. *(Retest after user linked Google Docs: created Google Doc `Python Basics 3-Day Learning Path`, `Time taken: 19s`, `Tool calls: 4`, `Tool errors: 1`, `✅ Document link found`, `❌ Playlist link missing` due to YouTube quota.)* | Fail |
| TC-03 | Validation | Empty goal | Leave goal blank. Click Generate. | Warning: "Please enter your learning goal." No agent run. | Shown on screen: `Please enter your learning goal.` No agent run and no traceback/secrets shown. | Pass |
| TC-04 | Validation | Whitespace-only goal | Enter spaces only. Click Generate. | Same warning as TC-03 (input is trimmed). No agent run. | Entered 5 spaces. Shown on screen: `Please enter your learning goal.` No agent run. | Pass |
| TC-05 | Validation | Goal too short | Enter `abc`. Click Generate. | Warning asking for a clearer goal (at least 5 characters). | Shown on screen: `Please enter a clearer goal (at least 5 characters).` No agent run. | Pass |
| TC-06 | Validation | Goal too long | Paste 250+ characters. Click Generate. | Warning that the goal is too long (limit 200). No agent run. | Entered 260 characters. Shown on screen: `Your goal is too long. Please keep it under 200 characters.` No agent run. | Pass |
| TC-07 | Negative | Vague or nonsense goal | Enter `asdfg hjkl`. Click Generate. | App does not crash. Either a sensible path or a clear failure message. | App did not crash; agent interpreted input as touch-typing home-row keys and created 4-day Notion page `Typing Learning Path: asdfg hjkl` (`app.notion.com`) with 4 video links. Run Summary: `Time taken: 40s`, `Tool calls: 4`, `Tool errors: 1`; `❌ Document link missing` (false negative on `app.notion.com`), `❌ Playlist link missing` + warning. | Pass |
| TC-08 | Negative | Invalid Google API key | Type a wrong key in the "Override Google API Key" box. Click Generate. | Clean error message. No traceback, key, or URL shown on screen. | Shown generic error: `Something went wrong while generating the learning path. Please check your keys and MCP connections, then try again.` and caption `Error type: GoogleInvalidRequestError`. No traceback, real key, or URL shown. | Pass |
| TC-09 | Negative | Invalid MCP URL | Type a wrong URL in the YouTube MCP override. Click Generate. | Clean error message. No URL or token shown on screen. | Shown generic error: `Something went wrong while generating the learning path. Please check your keys and MCP connections, then try again.` and caption `Error type: ExceptionGroup`. No traceback, token, or URL shown in the error output. | Pass |
| TC-10 | Output | Day count matches request | Goal: `I want to learn SQL in 5 days`. | Document contains 5 days, one video per day. | Created Notion page `Learn SQL in 5 Days` (`app.notion.com`). Output overview listed 5 days (Day 1–Day 5) with 1 YouTube watch link per day (5 videos total); no playlist created due to quota. Run Summary: `Time taken: 27s`, `Tool calls: 5`, `Tool errors: 1`; `❌ Document link missing` (false negative), `❌ Playlist link missing` + warning. *(Note: Notion page body itself was behind Notion login.)* | Pass |
| TC-11 | Output | Links work | Open the document link and playlist link from the result. | Both open. Playlist contains the videos listed in the document. | TC-01 & TC-10 Notion links returned HTTP 200 to a Notion login screen (unauthenticated test browser); tested YouTube watch link (`kbKty5ZVKMY`) opened HTTP 200 with active player. **No playlist link existed to open or verify** (playlist creation failed). | Fail |
| TC-12 | Output | Output check panel accuracy | Compare the ✅/❌ checks with the actual result text. | Checks match reality (link present means ✅, missing means ❌). | Matched in TC-01 (`www.notion.so` → ✅), but **failed in TC-07, TC-10, TC-14, and TC-15** where valid Notion links on `app.notion.com` were flagged as `❌ Document link missing`. | Fail |
| TC-13 | Output | Tool errors counted | Run a goal where a tool call fails (for example a YouTube quota error). | "Tool errors" metric is greater than 0. Missing links flagged with a warning. | Observed `Tool errors: 1` (TC-01, TC-07, TC-10, TC-15, TC-02 retest) and `Tool errors: 2` (TC-02, TC-14) whenever YouTube playlist or Google Docs calls failed, and the missing-link warning appeared each time. | Pass |
| TC-14 | Regression | Repeat same goal | Run TC-01 twice with the same goal. | App works both times. Note whether duplicate pages and playlists are created. | Ran `I want to learn python basics in 3 days` again. Completed (`Time taken: 45s`, `Tool calls: 5`, `Tool errors: 2`; `❌ Document link missing`, `❌ Playlist link missing`) and created a **duplicate Notion page** with a new ID (`...81839f16ec73a92a86dd` vs TC-01's `...8180827ff1f0e538c23a`). No playlists created. | Pass |
| TC-15 | Input | Special characters / non-English | Goal: `Python बेसिक्स in 3 days!?` | App handles it without crashing. | Handled Devanagari script and punctuation without crashing; created Notion page `Python Basics in 3 Days Learning Path (Notion)` (`app.notion.com`) with 3 days and 3 watch links. Run Summary: `Time taken: 18s`, `Tool calls: 3`, `Tool errors: 1`; `❌ Document link missing`, `❌ Playlist link missing` + warning. | Pass |

## 4. Observations from Code Review (verified by testing)

| ID | Observation | Related test | Suggested fix | Verification Status |
|---|---|---|---|---|
| OBS-01 | In `app.py`, `notion_mcp_url` and `drive_mcp_url` fall back to the YouTube URL when empty, so the "please configure ..." check for them can never trigger. With separate Pipedream URLs, the YouTube server may be registered under the wrong name. | TC-09 / TC-02 | Only fall back to the YouTube URL when it is a Composio URL. | **Confirmed** (in TC-02, `Drive URL` was empty in the sidebar yet the app fell back to the YouTube/Composio URL without triggering `Please configure DRIVE_MCP_URL...`). |
| OBS-02 | `prompt.py` requires a playlist link in the final answer, but the Composio guidance in `utils.py` says to skip the playlist on a YouTube quota error. The two instructions conflict. | TC-13 | Align the instructions. The output check panel now flags a missing link. | **Confirmed** (in TC-01, TC-07, TC-10, TC-14, TC-15, and TC-02 retest, quota errors caused the agent to skip playlist creation while the check panel flagged `❌ Playlist link missing`). |
| OBS-03 | The agent can create a new document and playlist on every run, so repeat runs create duplicates. | TC-14 | Document as a known limitation, or reuse existing items. | **Confirmed** (TC-14 created a second Notion page distinct from TC-01). |
| OBS-04 | There is no timeout around the agent call, so a stuck MCP call could hang the app. | (none) | Wrap the call in `asyncio.wait_for(...)`. | **Not tested** (no hung MCP call was simulated during this pass). |
| OBS-05 | `requirements.txt` is unpinned, so a fresh install may pull newer package versions that behave differently. | (none) | Pin versions with `pip freeze` once the app works. | **Not tested** (tested against existing `venv` only). |

## 5. Defects Found

### BUG-01: YouTube playlist creation fails due to shared OAuth quota limit
| Field | Detail |
|---|---|
| Severity | High |
| Related test | TC-01, TC-11 (also observed in TC-02 retest, TC-07, TC-10, TC-14, TC-15) |
| Steps to reproduce | 1. Select Notion (or Drive).<br>2. Enter `I want to learn python basics in 3 days`.<br>3. Click Generate Learning Path. |
| Expected result | A public YouTube playlist is created and a `youtube.com/playlist?list=...` link is returned. |
| Actual result | Playlist creation failed (`Tool errors >= 1`), `❌ Playlist link missing` shown, and only individual `youtube.com/watch?v=...` links were returned. |
| Root cause | Composio's managed YouTube OAuth app quota returned `403 quotaExceeded` on YouTube Data API playlist/channel operations (`YOUTUBE_LIST_CHANNELS` / playlist creation). |
| Fix | Not modified during testing (code frozen). Needs independent YouTube API / custom OAuth credentials or updated product requirement. |
| Retest result | Not fixed (reproduced across all test runs on 2026-12-14). |

### BUG-02: Document link check reports false negative for `app.notion.com` URLs
| Field | Detail |
|---|---|
| Severity | Medium |
| Related test | TC-12 (observed in TC-07, TC-10, TC-14, TC-15) |
| Steps to reproduce | 1. Select Notion and run a goal such as `I want to learn SQL in 5 days`.<br>2. Observe the returned Notion URL (`https://app.notion.com/p/...`) and compare with Run Summary & Output Checks. |
| Expected result | Run Summary displays `✅ Document link found`. |
| Actual result | Run Summary displays `❌ Document link missing` and a missing-link warning despite a valid Notion link being present. |
| Root cause | `render_run_summary()` in `app.py` checks only `("notion.so", "notion.site")` in `doc_keywords`, omitting `"app.notion.com"`. |
| Fix | Not modified during testing (code frozen). Add `"app.notion.com"` to `doc_keywords` in `app.py`. |
| Retest result | Not fixed (pending code change). |

### BUG-03: Drive mode fails when Google Docs OAuth is not separately authorized
| Field | Detail |
|---|---|
| Severity | High |
| Related test | TC-02 |
| Steps to reproduce | 1. Authorize Google Drive in Composio (without Google Docs).<br>2. Select `Drive` in the sidebar and run `I want to learn python basics in 3 days`. |
| Expected result | Learning path document is created in Google Drive/Docs and its link is returned. |
| Actual result | Agent halted with `Please authenticate Google Docs by clicking the link below...`; `Tool errors: 2`, `❌ Document link missing`, `❌ Playlist link missing`. |
| Root cause | The agent selected Google Docs (`googledocs`) tools for creating the learning path document, which requires its own Composio OAuth connection separate from `googledrive`. |
| Fix | Authorized Google Docs in Composio (no code change). |
| Retest result | Partial Pass on 2026-12-14 — Google Doc `Python Basics 3-Day Learning Path` (`docs.google.com`) created (`✅ Document link found`, `Time taken: 19s`, `Tool errors: 1`), while playlist creation still failed due to BUG-01. |

### BUG-04: MCP Tool Execution Steps expander omits error details
| Field | Detail |
|---|---|
| Severity | Low |
| Related test | TC-01, TC-13 |
| Steps to reproduce | 1. Run any goal that produces `Tool errors > 0`.<br>2. Expand `MCP Tool Execution Steps` as instructed by the warning banner. |
| Expected result | The expander helps the user see which tool failed and why. |
| Actual result | The expander lists only tool/result names (e.g., `Result from COMPOSIO_MULTI_EXECUTE_TOOL`) with no error details or status indicator. |
| Root cause | `app.py` appends only `tc.get("name")` and `f"Result from {msg.name}"` to `tool_steps`. |
| Fix | Not modified during testing (code frozen). Display sanitized per-step pass/error status in the expander. |
| Retest result | Not fixed (pending code change). |

## 6. Changes Made After Code Review (Before Formal Test Execution)

These improvements were implemented in `app.py` after code review and then verified during this test pass:

| Change | Reason | Verification Outcome |
|---|---|---|
| Goal is trimmed and length-checked (5 to 200 characters) | Whitespace-only, tiny, and huge inputs were accepted | **Verified working** in TC-03, TC-04, TC-05, TC-06 |
| Raw exceptions replaced by a generic message; details go to the terminal only | Error text could expose internal details such as MCP URLs | **Verified working** in TC-08, TC-09 |
| Added run summary: time taken, tool calls, tool errors | Makes failures and slow runs visible | **Verified working** in TC-01, TC-02, TC-07, TC-10, TC-13, TC-14, TC-15 |
| Added automatic output checks for the document link and playlist link | A run could look successful while a link was missing | **Partially verified** in TC-01 & TC-02 retest; **BUG-02 found** in TC-12 (`app.notion.com` not matched) |

## 7. Summary

| Metric | Count |
|---|---|
| Test cases planned | 15 |
| Passed | 11 |
| Failed | 4 |
| Blocked | 0 |
| Defects found | 4 |
| Defects fixed and retested | 0 (BUG-03 OAuth retested with Doc created, playlist still blocked by BUG-01; code defects kept unedited during frozen test pass) |

**Overall conclusion:** Input validation, secret/error sanitization, Notion & Google Docs page creation (once Google Docs OAuth was linked), and tool error counting all work reliably without crashing across valid, invalid, special-character, and repeat inputs. The main blockers are external YouTube Data API quota limits (`403 quotaExceeded` preventing playlist creation) and a minor domain-matching bug in `app.py` (`app.notion.com` missed by `doc_keywords`). Next, I would add `"app.notion.com"` to `doc_keywords`, show sanitized per-step error status in the execution expander, wrap agent execution in `asyncio.wait_for(...)`, and add automated `streamlit.testing.v1.AppTest` unit tests with mocked MCP responses.

## 8. Next Steps

- Fix BUG-02 (`"app.notion.com"` in `doc_keywords`) and BUG-04 (sanitized error indicator in tool steps expander) in `app.py`.
- Add automated tests for validation logic, output checks, and simulated MCP failures.
- Pin dependency versions in `requirements.txt` and add an `asyncio.wait_for(...)` timeout around the agent call.
