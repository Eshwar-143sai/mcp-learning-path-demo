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
| TC-01 | Functional | Happy path with Notion | Select Notion. Goal: `I want to learn python basics in 3 days`. Click Generate. | Progress shown, Notion page created, playlist created. Output has a document link and a playlist link. All checks show ✅. | Progress steps completed and Notion page `Python Basics in 3 Days Learning Path` was created (`www.notion.so`), plus 3 direct YouTube watch links, but **playlist not created (see external limitations)**. Run Summary: `Time taken: 27s`, `Tool calls: 4`, `Tool errors: 1`; `✅ Document link found`, `❌ Playlist link missing`. | Blocked |
| TC-02 | Functional | Happy path with Drive | Select Drive. Same goal as TC-01. | Google Doc created, playlist created. Both links shown. All checks show ✅. | Initial run halted awaiting separate Google Docs OAuth (`Tool errors: 2`, `Time taken: 35s`). After linking Google Docs, retest created `Python Basics 3-Day Learning Path` (`docs.google.com`, `Time taken: 19s`, `Tool errors: 1`, `✅ Document link found`), but **playlist not created (see external limitations)**. *(A later Drive run in the updated UI reached `Status: Success` with a Google Doc and playlist link, though Drive mode used `COMPOSIO_REMOTE_WORKBENCH` so content-written check stayed at warning.)* | Blocked |
| TC-03 | Validation | Empty goal | Leave goal blank. Click Generate. | Warning: "Please enter your learning goal." No agent run. | Shown on screen: `Please enter your learning goal.` No agent run and no traceback/secrets shown. | Pass |
| TC-04 | Validation | Whitespace-only goal | Enter spaces only. Click Generate. | Same warning as TC-03 (input is trimmed). No agent run. | Entered 5 spaces. Shown on screen: `Please enter your learning goal.` No agent run. | Pass |
| TC-05 | Validation | Goal too short | Enter `abc`. Click Generate. | Warning asking for a clearer goal (at least 5 characters). | Shown on screen: `Please enter a clearer goal (at least 5 characters).` No agent run. | Pass |
| TC-06 | Validation | Goal too long | Paste 250+ characters. Click Generate. | Warning that the goal is too long (limit 200). No agent run. | Entered 260 characters. Shown on screen: `Your goal is too long. Please keep it under 200 characters.` No agent run. | Pass |
| TC-07 | Negative | Vague or nonsense goal | Enter `asdfg hjkl`. Click Generate. | App does not crash. Either a sensible path or a clear failure message. | App did not crash; agent interpreted input as touch-typing home-row keys and created 4-day Notion page `Typing Learning Path: asdfg hjkl` (`app.notion.com`) with 4 video links; playlist not created (see external limitations). Run Summary: `Time taken: 40s`, `Tool calls: 4`, `Tool errors: 1`. | Pass |
| TC-08 | Negative | Invalid Google API key | Type a wrong key in the "Override Google API Key" box. Click Generate. | Clean error message. No traceback, key, or URL shown on screen. | Shown generic error: `Something went wrong while generating the learning path. Please check your keys and MCP connections, then try again.` and caption `Error type: GoogleInvalidRequestError`. No traceback, real key, or URL shown. *(Note: Run before the sidebar and override boxes were removed.)* | Pass |
| TC-09 | Negative | Invalid MCP URL | Type a wrong URL in the YouTube MCP override. Click Generate. | Clean error message. No URL or token shown on screen. | Shown generic error: `Something went wrong while generating the learning path. Please check your keys and MCP connections, then try again.` and caption `Error type: ExceptionGroup`. No traceback, token, or URL shown in the error output. *(Note: Run before the sidebar and override boxes were removed.)* | Pass |
| TC-10 | Output | Day count matches request | Goal: `I want to learn SQL in 5 days`. | Document contains 5 days, one video per day. | Created Notion page `Learn SQL in 5 Days` (`app.notion.com`). Output overview listed 5 days (Day 1–Day 5) with 1 YouTube watch link per day (5 videos total); playlist not created (see external limitations). Run Summary: `Time taken: 27s`, `Tool calls: 5`, `Tool errors: 1`. *(Note: Notion page body itself was behind Notion login.)* | Pass (not verified in Notion UI) |
| TC-11 | Output | Links work | Open the document link and playlist link from the result. | Both open. Playlist contains the videos listed in the document. | TC-01 & TC-10 Notion links returned HTTP 200 to a Notion login screen (unauthenticated test browser); one tested YouTube watch link opened HTTP 200 with active player; **playlist not created (see external limitations)**. | Blocked |
| TC-12 | Output | Output check panel accuracy | Compare the ✅/❌ checks with the actual result text. | Checks match reality (link present means ✅, missing means ❌). | Initial failure was **BUG-02** (`app.notion.com` flagged as `❌ Document link missing` in TC-07, TC-10, TC-14, TC-15). **BUG-02 was fixed** (`notion.com` added) and retested live: `Python basics` (`3` days, `app.notion.com`) and `prepare for the amcat exam` (`2` days, `app.notion.com`) both showed `✅ Document link found` matching reality. *(Separate playlist-link false-positive fix BUG-06 is written and pending live retest.)* | Pass |
| TC-13 | Output | Tool errors counted | Run a goal where a tool call fails (for example a YouTube quota error). | "Tool errors" metric is greater than 0. Missing links flagged with a warning. | Observed `Tool errors: 1` (TC-01, TC-07, TC-10, TC-15, TC-02 retest) and `Tool errors: 2` (TC-02, TC-14) whenever tool calls failed, and the missing-link warning appeared each time. | Pass |
| TC-14 | Regression | Repeat same goal | Run TC-01 twice with the same goal. | App works both times. Note whether duplicate pages and playlists are created. | Ran `I want to learn python basics in 3 days` again. Completed (`Time taken: 45s`, `Tool calls: 5`, `Tool errors: 2`) and created a **duplicate Notion page** with a distinct page ID from TC-01; playlist not created (see external limitations). | Pass |
| TC-15 | Input | Special characters / non-English | Goal: `Python बेसिक्स in 3 days!?` | App handles it without crashing. | Handled Devanagari script and punctuation without crashing; created Notion page `Python Basics in 3 Days Learning Path (Notion)` (`app.notion.com`) with 3 days and 3 watch links; playlist not created (see external limitations). Run Summary: `Time taken: 18s`, `Tool calls: 3`, `Tool errors: 1`. | Pass |

*Note on TC-08 and TC-09:* Both negative tests were executed while the sidebar and key/URL override boxes were present, before the UI was refactored to read configuration exclusively from `.env`.

## 4. Observations from Code Review (verified by testing)

| ID | Observation | Related test | Suggested fix | Verification Status |
|---|---|---|---|---|
| OBS-01 | In `app.py`, `notion_mcp_url` and `drive_mcp_url` fall back to the YouTube URL when empty, so the "please configure ..." check for them can never trigger. With separate Pipedream URLs, the YouTube server may be registered under the wrong name. | TC-09 / TC-02 | Only fall back to the YouTube URL when it is a Composio URL. | **Confirmed** (in TC-02, `Drive URL` was empty in the sidebar yet the app fell back to the YouTube/Composio URL without triggering `Please configure DRIVE_MCP_URL...`). |
| OBS-02 | `prompt.py` requires a playlist link in the final answer, but the Composio guidance in `utils.py` says to skip the playlist on a YouTube quota error. The two instructions conflict. | TC-13 | Align the instructions. The output check panel now flags a missing link. | **Confirmed** (in TC-01, TC-07, TC-10, TC-14, TC-15, and TC-02 retest, quota errors caused the agent to skip playlist creation while the check panel flagged `❌ Playlist link missing`). |
| OBS-03 | The agent can create a new document and playlist on every run, so repeat runs create duplicates. | TC-14 | Document as a known limitation, or reuse existing items. | **Confirmed** (TC-14 created a second Notion page distinct from TC-01). |
| OBS-04 | There is no timeout around the agent call, so a stuck MCP call could hang the app. | (none) | Wrap the call in `asyncio.wait_for(...)`. | **Not tested** (no hung MCP call was simulated during this pass). |
| OBS-05 | `requirements.txt` is unpinned, so a fresh install may pull newer package versions that behave differently. | (none) | Pin versions with `pip freeze` once the app works. | **Not tested** (tested against existing `venv` only). |

## 5. Defects Found

*(Only real code/prompt defects are listed here. **BUG-01** and **BUG-03** from earlier drafts were reclassified as external limitations / setup notes in Section 9.)*

### BUG-02: Document link check reports false negative for `app.notion.com` URLs
| Field | Detail |
|---|---|
| Severity | Medium |
| Related test | TC-12 (observed in TC-07, TC-10, TC-14, TC-15) |
| Steps to reproduce | 1. Select Notion and run a goal such as `I want to learn SQL in 5 days`.<br>2. Observe the returned Notion URL (`https://app.notion.com/p/...`) and compare with Run Summary. |
| Expected result | Run Summary displays `✅ Document link found`. |
| Actual result | Run Summary displayed `❌ Document link missing` despite a valid `app.notion.com` Notion link being present. |
| Root cause | `render_run_summary()` checked only `("notion.so", "notion.site")` in `doc_keywords`, omitting `notion.com` / `app.notion.com`. |
| Fix | Updated `NOTION_URL_PATTERN` in `app.py` to match `notion.so`, `notion.site`, and `notion.com` (including `app.notion.com`). |
| Retest result | **Fixed** — Verified on live runs (`Python basics` 3 days and `prepare for the amcat exam` 2 days on 2026-12-14), both displaying `✅ Document link found` for `app.notion.com` URLs. |

### BUG-04: Tool Steps tab omits inner tool slugs and sanitized error reasons
| Field | Detail |
|---|---|
| Severity | Low |
| Related test | TC-01, TC-13 |
| Steps to reproduce | 1. Run any goal that produces `Tool errors > 0`.<br>2. Open `Tool Steps` as instructed by the warning banner. |
| Expected result | `Tool Steps` shows which inner tool failed and why (without leaking URLs, keys, or raw error text), and `Tool errors` matches that count. |
| Actual result | `Tool Steps` originally listed only wrapper names (`Result from COMPOSIO_MULTI_EXECUTE_TOOL`), and a later revision showed `Tool errors: 3` vs. 2 failed inner calls and `Failed (200)` when `status_code=200` accompanied `successful=false`. |
| Root cause | `app.py` did not parse `COMPOSIO_MULTI_EXECUTE_TOOL` `ToolMessage` JSON, counted `_is_tool_error` per `ToolMessage` independently of parsed inner steps, and surfaced `200` from `status_code`. |
| Fix | Added `_parse_tool_message()` and `_sanitize_reason()` in `app.py` to list inner `tool_slug` statuses (`Success` / `Failed (<reason>)`), keep `Tool errors` equal to failed step count, and ignore `2xx` status codes in favor of `"tool reported an error"`. |
| Retest result | **Fixed (partially verified)** — Inner slugs (`NOTION_CREATE_NOTION_PAGE: Success`, `YOUTUBE_CREATE_PLAYLIST: Failed (quotaExceeded)`) and matching `Tool errors` count (`1`) were verified on live runs (`Python basics` and `prepare for the amcat exam` on 2026-12-14); the HTTP `200` → `"tool reported an error"` wording replacement was compile-checked only and not seen live. |

### BUG-05: `"Document content written"` false warning when `NOTION_CREATE_NOTION_PAGE` writes content directly
| Field | Detail |
|---|---|
| Severity | Medium |
| Related test | Run Summary check (`prepare for the amcat exam`, 2 days, Intermediate, Notion) |
| Steps to reproduce | 1. Run `prepare for the amcat exam` (2 days, Intermediate, Notion).<br>2. Observe `NOTION_CREATE_NOTION_PAGE: Success` in `Tool Steps` and inspect `Run Summary`. |
| Expected result | `Run Summary` shows `✅ Document content written` when `NOTION_CREATE_NOTION_PAGE` succeeds and no content-writing tool fails. |
| Actual result | `Run Summary` showed `⚠️ Document created but content may be missing`. |
| Root cause | `app.py` required a separate `NOTION_ADD_MULTIPLE_PAGE_CONTENT` (or block-append) call to succeed, even though `NOTION_CREATE_NOTION_PAGE` accepts `markdown` directly and wrote the page content in one call. |
| Fix | Added `NOTION_CREATE_PAGE_SLUGS`, `DRIVE_CREATE_PAGE_SLUGS`, and `_is_content_write_slug()` in `app.py` so content is marked written when the page/doc-create call succeeds and no content-writing call fails. |
| Retest result | **Fixed (verified via tool response; not verified in Notion UI)** — On live run (`prepare for the amcat exam`, 2 days, Intermediate, Notion on 2026-12-14), `NOTION_CREATE_NOTION_PAGE: Success` yielded `✅ Document content written`; Notion page body was not opened in Notion UI. |

### BUG-06: Playlist link shown as valid when playlist creation or video-add calls failed
| Field | Detail |
|---|---|
| Severity | Medium |
| Related test | TC-12 (observed on `Python basics` 3-day Notion run) |
| Steps to reproduce | 1. Run a goal where `YOUTUBE_CREATE_PLAYLIST` or `YOUTUBE_ADD_VIDEO_TO_PLAYLIST` fails (`quotaExceeded`), but the LLM still outputs a `youtube.com/playlist?list=...` link.<br>2. Inspect `Plan` and `Run Summary`. |
| Expected result | Do not display `✅ Playlist link found`; flag the link as unverified or possibly empty. |
| Actual result | `Run Summary` displayed `✅ Playlist link found` and `Open Playlist` even though `YOUTUBE_CREATE_PLAYLIST: Failed (quotaExceeded)` occurred. |
| Root cause | `app.py` checked only whether a `youtube.com/playlist` URL matched via regex, without checking `playlist_create_failed`. |
| Fix | Added `playlist_create_failed` tracking in `app.py` to show `⚠️ Playlist link present but playlist creation failed; the link may be invalid` and `"Open Playlist (unverified)"`, alongside the existing `playlist_add_failed` (`"Open Playlist (may be empty)"`) check. |
| Retest result | **Not verified live** — Fix written and compile-checked (`python -m py_compile app.py`); `Open Playlist (may be empty)` was observed in the `SQL fundamentals` run, while the `playlist_create_failed` branch was not triggered in a live run after the edit. |

### BUG-07: Short-plan prompt flaws (merged interest formulas and leftover "no formulas" heading)
| Field | Detail |
|---|---|
| Severity | Low |
| Related test | 2-day AMCAT prompt test (`prompt.py`) |
| Steps to reproduce | 1. Run `prepare for the amcat exam` (2 days, Intermediate, Notion) with Short-Plan Mode enabled.<br>2. Inspect the `markdown` payload passed to `NOTION_CREATE_NOTION_PAGE`. |
| Expected result | Simple and Compound Interest appear on separate lines with accurate labels, and non-formula days omit the `Key formulas` heading completely. |
| Actual result | Day 1 merged both under `"Simple/Compound Interest: A = P(1 + r/100)^t"` (omitting `SI`), and Day 2 (Verbal Ability & Logical Reasoning) still printed `- Key formulas: (No mathematical formulas applicable...)`. |
| Root cause | Short-Plan Mode instructions in `prompt.py` did not forbid merged formula labels or explicit `"No formulas applicable"` placeholder text. |
| Fix | Updated `prompt.py` (`prompt_backup2.py` backup) to forbid merged labels (explicitly separating `SI` and `Compound Interest amount`), omit the `Key formulas` heading and line completely on non-formula days, and require brief conditions on formulas. |
| Retest result | **Not verified live** — Prompt fix written and compile-checked (`python -m py_compile prompt.py`); not retested live due to exhausted YouTube quota. |

## 6. Changes Made

| Change | Reason | Verification Outcome |
|---|---|---|
| Goal/topic trimmed and length-checked (5 to 200 characters) | Whitespace-only, tiny, and huge inputs were accepted (code review) | **Verified working** in TC-03, TC-04, TC-05, TC-06 |
| Raw exceptions replaced by generic message; details to terminal only | Error text could expose internal details (code review) | **Verified working** in TC-08, TC-09 *(with sidebar overrides prior to removal)* |
| Added run summary metrics (`Time taken`, `Tool calls`, `Tool errors`) | Makes failures and slow runs visible (code review) | **Verified working** in TC-01, TC-02, TC-07, TC-10, TC-13, TC-14, TC-15 |
| Updated Notion link check to match `notion.so`, `notion.site`, and `notion.com` | `app.notion.com` links were falsely flagged as missing (**BUG-02**) | **Verified working** live on `Python basics` and `prepare for the amcat exam` (`✅ Document link found`) |
| Parsed `COMPOSIO_MULTI_EXECUTE_TOOL` results into sanitized `Tool Steps` & aligned `Tool errors` count | Show inner tool slugs and sanitized reasons without secrets, and match `Tool errors` 1-to-1 (**BUG-04**) | **Verified working** live for `quotaExceeded` & `Success` slugs (`Tool errors` matched); HTTP `200` `"tool reported an error"` wording compile-checked only |
| Updated `"Document content written"` check to accept page-create tools when no content-write call fails | `NOTION_CREATE_NOTION_PAGE` writes markdown directly without a separate append call (**BUG-05**) | **Verified working** live on `prepare for the amcat exam` (`✅ Document content written`) |
| Added `playlist_create_failed` / `playlist_add_failed` playlist check guards | Prevent `✅ Playlist link found` on empty/failed playlists (**BUG-06**) | `Open Playlist (may be empty)` observed on `SQL fundamentals`; `playlist_create_failed` fix written and compile-checked only |
| Refined Short-Plan Mode formula rules in `prompt.py` | Separate paired formulas and omit `Key formulas` heading completely on non-formula days (**BUG-07**) | Compile-checked (`python -m py_compile prompt.py`); not tested live |

## 7. Summary

| Metric | Count |
|---|---|
| Test cases planned | 15 |
| Passed | 12 |
| Failed | 0 |
| Blocked | 3 |
| Defects found | 5 (`BUG-02`, `BUG-04`, `BUG-05`, `BUG-06`, `BUG-07`) |
| Defects fixed and retested | 2 fully retested (`BUG-02`, `BUG-05`); 1 partially verified (`BUG-04` — HTTP `200` wording compile-checked only); `BUG-06` and `BUG-07` fixes written, not verified live |

**Overall conclusion:** All 12 non-blocked test cases pass (`TC-03`–`TC-10`, `TC-12`, `TC-13`, `TC-14`, `TC-15`), covering input validation, secret/error sanitization, `app.notion.com` link detection (`BUG-02`), sanitized inner `Tool Steps` with matching `Tool errors` counts (`BUG-04`, partially verified for the HTTP `200` wording change), and `"Document content written"` checks (`BUG-05`, verified via tool results; not verified in Notion UI). The 3 blocked cases (`TC-01`, `TC-02`, `TC-11`) are gated by external YouTube Data API quota limits (`403 quotaExceeded`) and unauthenticated Notion links in the test browser, while the fixes for `BUG-06` (failed playlist creation guard) and `BUG-07` (Short-Plan Mode formula formatting) are written and compile-checked but still need live verification.

## 8. Next Steps

- Add an `asyncio.wait_for(...)` timeout around the agent call (`OBS-04`).
- Pin dependency versions in `requirements.txt` (`OBS-05`).
- Add automated `streamlit.testing.v1.AppTest` tests with mocked MCP responses for validation, output checks, and failure handling.
- Run a live recheck of **BUG-06** (`Open Playlist (unverified)` when `YOUTUBE_CREATE_PLAYLIST` fails) and **BUG-07** (Short-Plan Mode separated interest formulas and omitted `Key formulas` heading on non-formula days) once YouTube API quota resets.

## 9. Known External Limitations and Setup Notes

- YouTube Data API daily quota (`403 quotaExceeded`) prevents playlist creation. External service limit, not a code defect.
- Google Docs must be authorized separately in Composio for Drive mode. Setup step, resolved by linking it.
- The `"Document content written"` check infers success from tool results and does not read the page itself.
