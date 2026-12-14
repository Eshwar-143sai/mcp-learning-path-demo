import csv
import io
import json
import os
import re
import time
import traceback
from datetime import datetime

from dotenv import load_dotenv
import streamlit as st
from langchain_core.messages import AIMessage, ToolMessage
from utils import run_agent_sync

load_dotenv()

MIN_TOPIC_LENGTH = 5
MAX_TOPIC_LENGTH = 200

NOTION_URL_PATTERN = re.compile(
    r"https?://(?:[\w.-]+\.)?(?:notion\.so|notion\.site|notion\.com)/[^\s\)\]>\"']+",
    re.IGNORECASE,
)
DRIVE_URL_PATTERN = re.compile(
    r"https?://(?:[\w.-]+\.)?(?:docs\.google\.com|drive\.google\.com)/[^\s\)\]>\"']+",
    re.IGNORECASE,
)
PLAYLIST_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?youtube\.com/playlist\?[^\s\)\]>\"']+",
    re.IGNORECASE,
)
WATCH_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?youtube\.com/watch\?[^\s\)\]>\"']+",
    re.IGNORECASE,
)

NOTION_CREATE_PAGE_SLUGS = {
    "NOTION_CREATE_NOTION_PAGE",
}
NOTION_CONTENT_WRITE_SLUGS = {
    "NOTION_CREATE_NOTION_PAGE",
    "NOTION_ADD_MULTIPLE_PAGE_CONTENT",
    "NOTION_APPEND_BLOCK_CHILDREN",
    "NOTION_ADD_PAGE_CONTENT",
}
DRIVE_CREATE_PAGE_SLUGS = {
    "GOOGLEDOCS_CREATE_DOCUMENT_MARKDOWN",
    "GOOGLEDOCS_CREATE_DOCUMENT",
    "GOOGLEDRIVE_CREATE_FILE_FROM_TEXT",
    "GOOGLEDRIVE_UPLOAD_FILE",
}
DRIVE_CONTENT_WRITE_SLUGS = {
    "GOOGLEDOCS_CREATE_DOCUMENT_MARKDOWN",
    "GOOGLEDOCS_UPDATE_DOCUMENT_MARKDOWN",
    "GOOGLEDOCS_INSERT_TEXT",
    "GOOGLEDOCS_BATCH_UPDATE",
    "GOOGLEDRIVE_CREATE_FILE_FROM_TEXT",
    "GOOGLEDRIVE_UPDATE_FILE",
    "GOOGLEDRIVE_UPLOAD_FILE",
}

st.set_page_config(
    page_title="Learning Path Builder",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CUSTOM_CSS = """
<style>
.block-container {
    max-width: 1120px;
    margin: 0 auto;
    padding-top: 2rem;
    padding-bottom: 2.75rem;
    color: #1F1B16;
}
h1 {
    font-size: 1.9rem !important;
    font-weight: 650 !important;
    letter-spacing: -0.01em;
    color: #1F1B16 !important;
    margin-bottom: 0.25rem !important;
}
h2, h3 {
    font-size: 1.15rem !important;
    font-weight: 600 !important;
    color: #1F1B16 !important;
}
a {
    color: #B4532A !important;
    text-decoration: underline;
    text-underline-offset: 2px;
}
a:hover {
    color: #8E3F1E !important;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 8px;
    border: 1px solid #DDD5C9;
    background-color: #F1ECE4;
    padding: 0.75rem 0.95rem;
    box-shadow: none !important;
}
div.stButton > button,
div.stDownloadButton > button,
div[data-testid="stFormSubmitButton"] > button,
a[data-testid="stBaseLinkButton-secondary"],
a[data-testid="stBaseLinkButton-primary"] {
    border-radius: 6px !important;
    box-shadow: none !important;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"],
div.stButton > button[kind="primary"] {
    background-color: #B4532A !important;
    border-color: #B4532A !important;
    color: #FAF7F2 !important;
}
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover,
div.stButton > button[kind="primary"]:hover {
    background-color: #9A4320 !important;
    border-color: #9A4320 !important;
}
div.stButton > button[kind="secondary"]:hover,
div.stDownloadButton > button:hover,
div[data-testid="stFormSubmitButton"] > button[kind="secondaryFormSubmit"]:hover {
    border-color: #B4532A !important;
    color: #B4532A !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #B4532A !important;
}
div[data-baseweb="tab-highlight"] {
    background-color: #B4532A !important;
}
div[data-testid="stSlider"] [role="slider"] {
    background-color: #B4532A !important;
    border-color: #B4532A !important;
    box-shadow: none !important;
}
.neutral-note {
    background-color: #EFECE6;
    border: 1px solid #DDD5C9;
    border-radius: 6px;
    padding: 0.75rem 0.95rem;
    color: #4A4238;
    font-size: 0.95rem;
    line-height: 1.5;
    margin: 0.4rem 0 0.75rem 0;
}
@media (max-width: 768px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }
    div[data-testid="stHorizontalBlock"] {
        flex-direction: column;
        gap: 0.75rem;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
        width: 100% !important;
        flex: 1 1 100% !important;
    }
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# Initialize session state
for key, default in {
    "is_generating": False,
    "topic_input": "",
    "last_run": None,
    "run_history": [],
    "run_snapshots": [],
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


def _extract_text(content) -> str:
    """Convert string or LangChain content-block list into clean markdown text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(p for p in parts if p)
    return str(content) if content else ""


def _is_tool_error(msg) -> bool:
    """Return True if a tool result looks like a failure."""
    if getattr(msg, "status", "") == "error":
        return True
    content = _extract_text(msg.content).lower()
    return '"successful": false' in content or '"successful":false' in content


def _sanitize_reason(error_text: str = "", status_code=None) -> str:
    """Map raw tool error details into a short, safe reason without URLs or tokens."""
    lower = (error_text or "").lower()
    if "quotaexceeded" in lower or ("exceeded your" in lower and "quota" in lower):
        return "quotaExceeded"
    if "ratelimit" in lower or "rate limit" in lower or status_code == 429:
        return "429"
    if "unauthorized" in lower or "invalid_api_key" in lower or status_code == 401:
        return "401"
    if "forbidden" in lower or status_code == 403:
        return "403"
    if "not found" in lower or status_code == 404:
        return "404"
    if "timeout" in lower or "timed out" in lower:
        return "timeout"
    if status_code is not None:
        try:
            code_int = int(status_code)
            if not (200 <= code_int < 300):
                return str(code_int)
        except (ValueError, TypeError):
            pass
    return "tool reported an error"


def _is_content_write_slug(slug: str, secondary_tool: str) -> bool:
    """Return True if a tool slug writes/modifies page or document content."""
    upper = (slug or "").upper()
    if secondary_tool == "Drive":
        if upper in DRIVE_CONTENT_WRITE_SLUGS:
            return True
        return upper.startswith(("GOOGLEDOCS_", "GOOGLEDRIVE_")) and any(
            kw in upper
            for kw in ("ADD", "APPEND", "INSERT", "UPDATE", "BATCH", "CONTENT", "WRITE", "MARKDOWN", "TEXT")
        )
    if upper in NOTION_CONTENT_WRITE_SLUGS and upper not in NOTION_CREATE_PAGE_SLUGS:
        return True
    return upper.startswith("NOTION_") and any(
        kw in upper for kw in ("ADD", "APPEND", "BLOCK", "CONTENT")
    )


def _parse_tool_message(
    msg: ToolMessage, secondary_tool: str
) -> tuple[list[str], int, bool, bool, bool, bool, list[str]]:
    """
    Parse a ToolMessage into (step_lines, error_count, playlist_create_failed,
    playlist_add_failed, doc_create_succeeded, doc_content_write_failed, reasons).
    Ensures error_count always matches the number of Failed (...) lines emitted to Tool Steps.
    """
    raw_text = _extract_text(msg.content).strip()
    create_page_slugs = (
        DRIVE_CREATE_PAGE_SLUGS if secondary_tool == "Drive" else NOTION_CREATE_PAGE_SLUGS
    )

    if msg.name == "COMPOSIO_MULTI_EXECUTE_TOOL" and raw_text:
        try:
            payload = json.loads(raw_text)
        except (ValueError, TypeError):
            payload = None

        if isinstance(payload, dict):
            data = payload.get("data")
            results = data.get("results") if isinstance(data, dict) else None

            if isinstance(results, list) and results:
                lines: list[str] = []
                error_count = 0
                playlist_create_failed = False
                playlist_add_failed = False
                doc_create_succeeded = False
                doc_content_write_failed = False
                reasons: list[str] = []

                for item in results:
                    if not isinstance(item, dict):
                        continue
                    slug = item.get("tool_slug") or "UNKNOWN_TOOL"
                    response = item.get("response") if isinstance(item.get("response"), dict) else {}
                    resp_data = response.get("data") if isinstance(response.get("data"), dict) else {}
                    succeeded = bool(response.get("successful"))

                    if succeeded:
                        lines.append(f"{slug}: Success")
                        if slug in create_page_slugs:
                            doc_create_succeeded = True
                    else:
                        status_code = resp_data.get("status_code")
                        err_msg = str(
                            response.get("error")
                            or item.get("error")
                            or resp_data.get("message")
                            or ""
                        )
                        reason = _sanitize_reason(err_msg, status_code)
                        lines.append(f"{slug}: Failed ({reason})")
                        error_count += 1
                        if reason not in reasons:
                            reasons.append(reason)
                        if slug == "YOUTUBE_CREATE_PLAYLIST":
                            playlist_create_failed = True
                        if slug == "YOUTUBE_ADD_VIDEO_TO_PLAYLIST":
                            playlist_add_failed = True
                        if _is_content_write_slug(slug, secondary_tool):
                            doc_content_write_failed = True

                if lines:
                    return (
                        lines,
                        error_count,
                        playlist_create_failed,
                        playlist_add_failed,
                        doc_create_succeeded,
                        doc_content_write_failed,
                        reasons,
                    )

            if payload.get("successful") is False:
                err_msg = str(payload.get("error") or "")
                reason = _sanitize_reason(err_msg)
                return [f"{msg.name}: Failed ({reason})"], 1, False, False, False, False, [reason]

    if _is_tool_error(msg):
        reason = _sanitize_reason(raw_text)
        return [f"Result from {msg.name}: Failed ({reason})"], 1, False, False, False, False, [reason]

    return [f"Result from {msg.name}"], 0, False, False, False, False, []


def _format_failure_summary(reasons: list[str], has_doc: bool, has_playlist: bool) -> str:
    """Build a short sanitized failure reason string."""
    if not reasons:
        if not has_doc and not has_playlist:
            return "No links generated"
        if not has_playlist:
            return "Playlist link missing"
        if not has_doc:
            return "Document link missing"
        return ""

    mapped = []
    for r in reasons:
        if r == "quotaExceeded":
            label = "YouTube quota exceeded"
        elif r == "tool reported an error":
            label = "tool reported an error"
        elif r == "403":
            label = "Permission error (403)"
        elif r == "401":
            label = "Auth error (401)"
        elif r == "timeout":
            label = "Request timeout"
        else:
            label = f"Tool error ({r})"
        if label not in mapped:
            mapped.append(label)
    return "; ".join(mapped)


def _extract_links(final_text: str, secondary_tool: str) -> tuple[str | None, str | None, list[str]]:
    """Extract document URL, playlist URL, and deduplicated watch URLs from text."""
    text = final_text or ""
    doc_pattern = DRIVE_URL_PATTERN if secondary_tool == "Drive" else NOTION_URL_PATTERN
    doc_match = doc_pattern.search(text)
    playlist_match = PLAYLIST_URL_PATTERN.search(text)
    doc_url = doc_match.group(0).rstrip(".,;:") if doc_match else None
    playlist_url = playlist_match.group(0).rstrip(".,;:") if playlist_match else None

    watch_urls: list[str] = []
    for match in WATCH_URL_PATTERN.findall(text):
        cleaned = match.rstrip(".,;:")
        if cleaned not in watch_urls:
            watch_urls.append(cleaned)

    return doc_url, playlist_url, watch_urls


def _render_link_button(label: str, url: str) -> None:
    """Render a link button, falling back to a markdown link if unavailable."""
    if hasattr(st, "link_button"):
        st.link_button(label, url, width="stretch")
    else:
        st.markdown(f"[{label}]({url})")


def _set_example_topic(example_topic: str) -> None:
    """Populate the topic text area when an example chip is clicked."""
    st.session_state["topic_input"] = example_topic


def _clear_topic() -> None:
    """Clear the topic text area."""
    st.session_state["topic_input"] = ""


def _toast_plan_download() -> None:
    st.toast("Downloaded learning_path.md")


def _toast_csv_download() -> None:
    st.toast("Downloaded run_history.csv")


def _load_selected_run() -> None:
    """Reload the chosen run snapshot from History into the Output card."""
    idx = st.session_state.get("history_select")
    snapshots = st.session_state.get("run_snapshots", [])
    if idx is not None and 0 <= idx < len(snapshots):
        st.session_state["last_run"] = snapshots[idx]
        st.toast("Loaded run into Output card")


def _history_to_csv(rows: list[dict]) -> str:
    """Serialize run history rows to CSV without exposing keys, MCP URLs, or raw errors."""
    if not rows:
        return ""
    output = io.StringIO()
    fieldnames = list(rows[0].keys())
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def _missing_config_vars(
    gemini_key: str,
    youtube_url: str,
    drive_url: str,
    notion_url: str,
    secondary_tool: str,
) -> list[str]:
    """Return missing .env variable names (never values)."""
    missing = []
    if not gemini_key:
        missing.append("GEMINI_API_KEY")
    if not youtube_url:
        missing.append("YOUTUBE_MCP_URL")
    is_composio_yt = "connect.composio.dev" in (youtube_url or "")
    if secondary_tool == "Drive" and not (drive_url or is_composio_yt):
        missing.append("DRIVE_MCP_URL")
    if secondary_tool == "Notion" and not (notion_url or is_composio_yt):
        missing.append("NOTION_MCP_URL")
    return missing


def render_run_summary(
    status: str,
    failure_reason: str,
    has_doc: bool,
    doc_content_written: bool,
    has_playlist: bool,
    playlist_create_failed: bool,
    playlist_add_failed: bool,
    watch_urls: list[str],
    elapsed: float,
    tool_calls: int,
    tool_errors: int,
) -> None:
    """Show run status, metrics, and automatic checks on the final output."""
    st.subheader("Run Summary")
    st.write(f"**Status:** {status}")
    if failure_reason:
        st.write(f"**Failure reason:** {failure_reason}")

    c1, c2, c3 = st.columns(3)
    c1.metric("Time taken", f"{elapsed:.0f}s")
    c2.metric("Tool calls", tool_calls)
    c3.metric("Tool errors", tool_errors)

    st.write("✅ Document link found" if has_doc else "❌ Document link missing")
    st.write(
        "✅ Document content written"
        if doc_content_written
        else "⚠️ Document created but content may be missing"
    )

    if has_playlist and playlist_create_failed:
        st.write("⚠️ Playlist link present but playlist creation failed; the link may be invalid")
    elif has_playlist and playlist_add_failed:
        st.write("⚠️ Playlist created but videos could not be added (may be empty)")
        if watch_urls:
            st.caption("Individual video links:")
            for url in watch_urls:
                st.markdown(f"- [{url}]({url})")
    elif has_playlist:
        st.write("✅ Playlist link found")
    else:
        st.write("❌ Playlist link missing")

    if status != "Success":
        st.warning(
            "The output has a missing, incomplete, or failed step. "
            "Open the 'Tool Steps' tab to see what happened."
        )


# Load configuration strictly from .env (never display values)
env_gemini_key = os.getenv("GEMINI_API_KEY", "")
env_composio_key = os.getenv("COMPOSIO_API_KEY", "")
env_youtube_url = os.getenv("YOUTUBE_MCP_URL", "")
env_drive_url = os.getenv("DRIVE_MCP_URL", "")
env_notion_url = os.getenv("NOTION_MCP_URL", "")

st.title("Learning Path Builder")
st.caption("Build a day-wise study plan in Notion or Google Drive with YouTube videos.")

# Missing required .env variable error card (only variable names, never values)
base_missing = [
    name
    for name, val in [("GEMINI_API_KEY", env_gemini_key), ("YOUTUBE_MCP_URL", env_youtube_url)]
    if not val
]
if base_missing:
    with st.container(border=True):
        st.error(f"Missing configuration: {', '.join(base_missing)}")

left_col, right_col = st.columns([1, 1.35], gap="large")

with left_col:
    with st.container(border=True):
        st.subheader("Input")
        st.caption("Quick examples:")
        example_topics = ["Python basics", "SQL fundamentals", "ROS 2 robotics"]
        chip_cols = st.columns(len(example_topics))
        for idx, ex_topic in enumerate(example_topics):
            with chip_cols[idx]:
                st.button(
                    ex_topic,
                    key=f"example_chip_{idx}",
                    on_click=_set_example_topic,
                    args=(ex_topic,),
                    width="stretch",
                )

        with st.form(key="learning_goal_form", clear_on_submit=False, border=False):
            topic_raw = st.text_area(
                "Your topic",
                key="topic_input",
                height=110,
                placeholder="Enter a topic you want to learn",
                help="Press Ctrl+Enter to submit (5 to 200 characters).",
            )
            current_len = len(st.session_state.topic_input.strip())
            st.caption(
                f"{current_len} / {MAX_TOPIC_LENGTH} characters (updates on submit or chip click)"
            )

            days = st.slider("Days", min_value=1, max_value=14, value=3, key="days_slider")
            level = st.selectbox(
                "Level", ["Beginner", "Intermediate", "Advanced"], key="level_select"
            )
            secondary_tool = st.radio(
                "Secondary tool", ["Notion", "Drive"], horizontal=True, key="secondary_tool_radio"
            )

            btn_col1, btn_col2 = st.columns([2, 1])
            with btn_col1:
                generate_clicked = st.form_submit_button(
                    "Generate Learning Path",
                    type="primary",
                    disabled=st.session_state.is_generating,
                    width="stretch",
                )
            with btn_col2:
                clear_clicked = st.form_submit_button(
                    "Clear",
                    on_click=_clear_topic,
                    width="stretch",
                )

with right_col:
    with st.container(border=True):
        st.subheader("Output")
        status_placeholder = st.empty()
        output_placeholder = st.container()

if generate_clicked and not clear_clicked:
    topic_clean = topic_raw.strip()
    missing_vars = _missing_config_vars(
        env_gemini_key, env_youtube_url, env_drive_url, env_notion_url, secondary_tool
    )

    if missing_vars:
        with right_col:
            st.error(f"Missing configuration: {', '.join(missing_vars)}")
        st.toast(f"Missing configuration: {', '.join(missing_vars)}", icon="❌")
    elif not topic_clean:
        with right_col:
            st.warning("Please enter your learning topic.")
        st.toast("Please enter your learning topic.", icon="⚠️")
    elif len(topic_clean) < MIN_TOPIC_LENGTH:
        msg = f"Please enter a clearer topic (at least {MIN_TOPIC_LENGTH} characters)."
        with right_col:
            st.warning(msg)
        st.toast(msg, icon="⚠️")
    elif len(topic_clean) > MAX_TOPIC_LENGTH:
        msg = f"Your topic is too long. Please keep it under {MAX_TOPIC_LENGTH} characters."
        with right_col:
            st.warning(msg)
        st.toast(msg, icon="⚠️")
    else:
        st.session_state.is_generating = True
        drive_mcp_url = (env_drive_url or env_youtube_url) if secondary_tool == "Drive" else None
        notion_mcp_url = (env_notion_url or env_youtube_url) if secondary_tool == "Notion" else None

        user_goal = f"I want to learn {topic_clean} in {days} days at {level} level"
        run_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        start_time = time.time()

        with status_placeholder.status("Generating learning path...", expanded=True) as status_box:
            def update_progress(message: str) -> None:
                status_box.write(message)

            try:
                result = run_agent_sync(
                    google_api_key=env_gemini_key,
                    youtube_pipedream_url=env_youtube_url,
                    drive_pipedream_url=drive_mcp_url,
                    notion_pipedream_url=notion_mcp_url,
                    composio_api_key=env_composio_key,
                    user_goal=user_goal,
                    progress_callback=update_progress,
                )
                elapsed = time.time() - start_time

                messages = result.get("messages", []) if result else []
                tool_steps: list[str] = []
                ai_outputs: list[str] = []
                failure_reasons: list[str] = []
                tool_call_count = 0
                tool_error_count = 0
                playlist_create_failed = False
                playlist_add_failed = False
                doc_create_succeeded = False
                doc_content_write_failed = False

                for msg in messages:
                    if isinstance(msg, AIMessage):
                        if getattr(msg, "tool_calls", None):
                            for tc in msg.tool_calls:
                                tool_steps.append(tc.get("name", "tool_call"))
                                tool_call_count += 1
                        text = _extract_text(msg.content)
                        if text:
                            ai_outputs.append(text)
                    elif isinstance(msg, ToolMessage):
                        (
                            lines,
                            errs,
                            create_failed,
                            add_failed,
                            create_ok,
                            write_failed,
                            reasons,
                        ) = _parse_tool_message(msg, secondary_tool)
                        tool_steps.extend(lines)
                        tool_error_count += errs
                        if create_failed:
                            playlist_create_failed = True
                        if add_failed:
                            playlist_add_failed = True
                        if create_ok:
                            doc_create_succeeded = True
                        if write_failed:
                            doc_content_write_failed = True
                        for r in reasons:
                            if r not in failure_reasons:
                                failure_reasons.append(r)

                doc_content_written = doc_create_succeeded and not doc_content_write_failed

                final_text = ai_outputs[-1] if ai_outputs else ""
                doc_url, playlist_url, watch_urls = _extract_links(final_text, secondary_tool)
                has_doc = bool(doc_url)
                has_playlist = bool(playlist_url)

                if not messages or not final_text or (not has_doc and not has_playlist):
                    status = "Failed"
                elif (
                    has_doc
                    and has_playlist
                    and not playlist_create_failed
                    and not playlist_add_failed
                    and tool_error_count == 0
                ):
                    status = "Success"
                else:
                    status = "Partial"

                failure_reason = (
                    ""
                    if status == "Success"
                    else _format_failure_summary(failure_reasons, has_doc, has_playlist)
                )

                snapshot = {
                    "final_text": final_text,
                    "tool_steps": tool_steps,
                    "elapsed": elapsed,
                    "tool_calls": tool_call_count,
                    "tool_errors": tool_error_count,
                    "doc_url": doc_url,
                    "playlist_url": playlist_url,
                    "watch_urls": watch_urls,
                    "has_doc": has_doc,
                    "doc_content_written": doc_content_written,
                    "has_playlist": has_playlist,
                    "playlist_create_failed": playlist_create_failed,
                    "playlist_add_failed": playlist_add_failed,
                    "status": status,
                    "failure_reason": failure_reason,
                }
                st.session_state.last_run = snapshot
                st.session_state.run_snapshots.append(snapshot)
                st.session_state.run_history.append(
                    {
                        "time": run_timestamp,
                        "topic": topic_clean,
                        "days": days,
                        "level": level,
                        "tool": secondary_tool,
                        "duration": f"{elapsed:.0f}s",
                        "tool calls": tool_call_count,
                        "tool errors": tool_error_count,
                        "document link found": has_doc,
                        "playlist link found": (
                            has_playlist
                            and not playlist_create_failed
                            and not playlist_add_failed
                        ),
                        "status": status,
                        "failure reason": failure_reason,
                    }
                )

                if status == "Success":
                    status_box.update(label="Learning path complete!", state="complete", expanded=False)
                    st.toast("Learning path generated!", icon="✅")
                elif status == "Partial":
                    status_box.update(label="Completed with partial output", state="complete", expanded=False)
                    st.toast("Generated with partial results.", icon="⚠️")
                else:
                    status_box.update(label="Generation failed", state="error", expanded=False)
                    st.toast("Failed to generate learning path.", icon="❌")
            except Exception as e:
                elapsed = time.time() - start_time
                traceback.print_exc()  # full details go to the terminal only
                err_name = type(e).__name__
                if "GoogleInvalidRequestError" in err_name:
                    sanitized_exc = "Invalid Google API request"
                elif "ExceptionGroup" in err_name:
                    sanitized_exc = "MCP connection error"
                else:
                    sanitized_exc = err_name

                snapshot = {
                    "final_text": "",
                    "tool_steps": [],
                    "elapsed": elapsed,
                    "tool_calls": 0,
                    "tool_errors": 0,
                    "doc_url": None,
                    "playlist_url": None,
                    "watch_urls": [],
                    "has_doc": False,
                    "doc_content_written": False,
                    "has_playlist": False,
                    "playlist_create_failed": False,
                    "playlist_add_failed": False,
                    "status": "Failed",
                    "failure_reason": sanitized_exc,
                    "error_type": err_name,
                }
                st.session_state.last_run = snapshot
                st.session_state.run_snapshots.append(snapshot)
                st.session_state.run_history.append(
                    {
                        "time": run_timestamp,
                        "topic": topic_clean,
                        "days": days,
                        "level": level,
                        "tool": secondary_tool,
                        "duration": f"{elapsed:.0f}s",
                        "tool calls": 0,
                        "tool errors": 0,
                        "document link found": False,
                        "playlist link found": False,
                        "status": "Failed",
                        "failure reason": sanitized_exc,
                    }
                )
                status_box.update(label="Generation failed", state="error", expanded=False)
                st.toast("Something went wrong while generating.", icon="❌")
            finally:
                st.session_state.is_generating = False

# Render persisted results inside the Output card outside the button block
with output_placeholder:
    last_run = st.session_state.last_run
    if not last_run:
        st.markdown(
            '<div class="neutral-note">Enter your topic on the left and click <strong>Generate Learning Path</strong> (or press <strong>Ctrl+Enter</strong>).</div>',
            unsafe_allow_html=True,
        )
    else:
        if last_run.get("error_type"):
            st.error(
                "Something went wrong while generating the learning path. "
                "Please check your keys and MCP connections, then try again."
            )
            st.caption(f"Error type: {last_run['error_type']}")

        tab_plan, tab_summary, tab_steps = st.tabs(["Plan", "Run Summary", "Tool Steps"])

        with tab_plan:
            link_col1, link_col2 = st.columns(2)
            with link_col1:
                if last_run["doc_url"]:
                    _render_link_button("Open Document", last_run["doc_url"])
                else:
                    st.warning("Document link is missing from the generated output.")
            with link_col2:
                if last_run["playlist_url"] and last_run.get("playlist_create_failed"):
                    _render_link_button("Open Playlist (unverified)", last_run["playlist_url"])
                elif last_run["playlist_url"] and last_run["playlist_add_failed"]:
                    _render_link_button("Open Playlist (may be empty)", last_run["playlist_url"])
                elif last_run["playlist_url"]:
                    _render_link_button("Open Playlist", last_run["playlist_url"])
                else:
                    st.warning("Playlist link is missing from the generated output.")

            if last_run["final_text"]:
                st.markdown(last_run["final_text"])
                st.download_button(
                    "Download Plan (learning_path.md)",
                    data=last_run["final_text"],
                    file_name="learning_path.md",
                    mime="text/markdown",
                    key="download_plan_btn",
                    on_click=_toast_plan_download,
                )
                st.caption("Copy-friendly plan (Markdown):")
                st.code(last_run["final_text"], language="markdown")
            else:
                st.warning("No plan text was generated for this run.")

        with tab_summary:
            render_run_summary(
                status=last_run["status"],
                failure_reason=last_run["failure_reason"],
                has_doc=last_run["has_doc"],
                doc_content_written=last_run["doc_content_written"],
                has_playlist=last_run["has_playlist"],
                playlist_create_failed=last_run.get("playlist_create_failed", False),
                playlist_add_failed=last_run["playlist_add_failed"],
                watch_urls=last_run["watch_urls"],
                elapsed=last_run["elapsed"],
                tool_calls=last_run["tool_calls"],
                tool_errors=last_run["tool_errors"],
            )

        with tab_steps:
            if last_run["tool_steps"]:
                for step in last_run["tool_steps"]:
                    st.write(f"• {step}")
            else:
                st.markdown(
                    '<div class="neutral-note">No MCP tool steps were recorded for this run.</div>',
                    unsafe_allow_html=True,
                )

# Collapsed History expander below the two cards
with st.expander("History", expanded=False):
    if not st.session_state.run_history:
        st.caption("No runs yet in this session.")
    else:
        st.dataframe(st.session_state.run_history, width="stretch", key="run_history_table")

        history_indices = list(range(len(st.session_state.run_history)))
        sel_col, btn_col = st.columns([3, 1])
        with sel_col:
            st.selectbox(
                "Select a run to reload into Output",
                options=history_indices,
                format_func=lambda i: (
                    f"#{i + 1} | {st.session_state.run_history[i]['time']} | "
                    f"{st.session_state.run_history[i]['topic']} "
                    f"({st.session_state.run_history[i]['status']})"
                ),
                key="history_select",
            )
        with btn_col:
            st.write("")
            st.button(
                "Load Run",
                key="load_history_btn",
                on_click=_load_selected_run,
                width="stretch",
            )

        csv_data = _history_to_csv(st.session_state.run_history)
        st.download_button(
            "Download Run History (CSV)",
            data=csv_data,
            file_name="run_history.csv",
            mime="text/csv",
            key="download_history_csv_btn",
            on_click=_toast_csv_download,
        )
