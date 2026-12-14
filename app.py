import os
from dotenv import load_dotenv
import streamlit as st
from langchain_core.messages import AIMessage, ToolMessage
from utils import run_agent_sync

load_dotenv()

st.set_page_config(page_title="MCP POC", page_icon="🤖", layout="wide")
st.title("Model Context Protocol(MCP) - Learning Path Generator")

# Initialize session state
for key, default in {
    "current_step": "",
    "progress": 0.0,
    "last_section": "",
    "is_generating": False,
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


# Load defaults securely from .env (never displayed in plaintext)
env_gemini_key = os.getenv("GEMINI_API_KEY", "")
env_composio_key = os.getenv("COMPOSIO_API_KEY", "")
env_youtube_url = os.getenv("YOUTUBE_MCP_URL", "")
env_drive_url = os.getenv("DRIVE_MCP_URL", "")
env_notion_url = os.getenv("NOTION_MCP_URL", "")

# Sidebar for configuration
st.sidebar.header("Configuration")

if env_gemini_key:
    st.sidebar.success("Google API Key loaded from .env")
    google_api_key_input = st.sidebar.text_input(
        "Override Google API Key (optional)", type="password"
    )
    google_api_key = google_api_key_input or env_gemini_key
else:
    google_api_key = st.sidebar.text_input("Google API Key", type="password")

if env_composio_key:
    st.sidebar.success("Composio Key loaded from .env")
    composio_key_input = st.sidebar.text_input(
        "Override Composio Key (optional)", type="password"
    )
    composio_api_key = composio_key_input or env_composio_key
else:
    composio_api_key = st.sidebar.text_input("Composio Consumer Key (optional)", type="password")

st.sidebar.subheader("MCP Integrations")
if env_youtube_url:
    st.sidebar.caption("YouTube MCP URL loaded from .env")
youtube_mcp_input = st.sidebar.text_input(
    "YouTube MCP URL (optional override)" if env_youtube_url else "YouTube URL (Required)",
    placeholder="Leave blank to use .env" if env_youtube_url else "Enter your MCP YouTube URL",
)
youtube_mcp_url = youtube_mcp_input or env_youtube_url

secondary_tool = st.sidebar.radio("Select Secondary Tool:", ["Notion", "Drive"])

if secondary_tool == "Drive":
    if env_drive_url:
        st.sidebar.caption("Drive MCP URL loaded from .env")
    drive_input = st.sidebar.text_input(
        "Drive MCP URL (optional override)" if env_drive_url else "Drive URL",
        placeholder="Leave blank to use .env" if env_drive_url else "Enter your MCP Drive URL",
    )
    drive_mcp_url = drive_input or env_drive_url or youtube_mcp_url
    notion_mcp_url = None
else:
    if env_notion_url:
        st.sidebar.caption("Notion MCP URL loaded from .env")
    notion_input = st.sidebar.text_input(
        "Notion MCP URL (optional override)" if env_notion_url else "Notion URL",
        placeholder="Leave blank to use .env" if env_notion_url else "Enter your MCP Notion URL",
    )
    notion_mcp_url = notion_input or env_notion_url or youtube_mcp_url
    drive_mcp_url = None

# Quick guide
st.info("""
**Quick Guide:**
1. Credentials and MCP endpoints are loaded securely from `.env` (or can be overridden in the sidebar).
2. Select your secondary tool (**Notion** or **Drive**).
3. Enter a clear learning goal, for example:
    - "I want to learn python basics in 3 days"
    - "I want to learn ROS 2 robotics basics in 3 days"
""")

st.header("Enter Your Goal")
user_goal = st.text_input(
    "Enter your learning goal:",
    help="Describe what you want to learn, and we'll generate a structured path using YouTube content and your selected tool.",
)

progress_container = st.container()
progress_bar = st.empty()


def update_progress(message: str):
    """Update progress in the Streamlit UI."""
    prev_section = st.session_state.last_section
    st.session_state.current_step = message

    if "Setting up agent with tools" in message:
        section = "Setup"
        st.session_state.progress = 0.1
    elif "Added Google Drive integration" in message or "Added Notion integration" in message:
        section = "Integration"
        st.session_state.progress = 0.2
    elif "Creating AI agent" in message:
        section = "Setup"
        st.session_state.progress = 0.3
    elif "Generating your learning path" in message:
        section = "Generation"
        st.session_state.progress = 0.5
    elif "Learning path generation complete" in message:
        section = "Complete"
        st.session_state.progress = 1.0
    else:
        section = prev_section or "Progress"

    st.session_state.last_section = section
    progress_bar.progress(st.session_state.progress)

    with progress_container:
        if section != prev_section and section != "Complete":
            st.write(f"**{section}**")
        if message == "Learning path generation complete!":
            st.success("All steps completed! 🎉")
        else:
            prefix = "✓" if st.session_state.progress >= 0.5 else "→"
            st.write(f"{prefix} {message}")


if st.button("Generate Learning Path", type="primary", disabled=st.session_state.is_generating):
    if not google_api_key:
        st.error("Please configure GEMINI_API_KEY in .env or enter it in the sidebar.")
    elif not youtube_mcp_url:
        st.error("Please configure YOUTUBE_MCP_URL in .env or enter it in the sidebar.")
    elif secondary_tool == "Drive" and not drive_mcp_url:
        st.error("Please configure DRIVE_MCP_URL in .env or enter it in the sidebar.")
    elif secondary_tool == "Notion" and not notion_mcp_url:
        st.error("Please configure NOTION_MCP_URL in .env or enter it in the sidebar.")
    elif not user_goal:
        st.warning("Please enter your learning goal.")
    else:
        st.session_state.is_generating = True
        st.session_state.current_step = ""
        st.session_state.progress = 0.0
        st.session_state.last_section = ""

        try:
            result = run_agent_sync(
                google_api_key=google_api_key,
                youtube_pipedream_url=youtube_mcp_url,
                drive_pipedream_url=drive_mcp_url,
                notion_pipedream_url=notion_mcp_url,
                composio_api_key=composio_api_key,
                user_goal=user_goal,
                progress_callback=update_progress,
            )

            st.header("Your Learning Path")
            messages = result.get("messages", []) if result else []
            if messages:
                tool_steps = []
                ai_outputs = []
                for msg in messages:
                    if isinstance(msg, AIMessage):
                        if getattr(msg, "tool_calls", None):
                            for tc in msg.tool_calls:
                                tool_steps.append(tc.get("name", "tool_call"))
                        text = _extract_text(msg.content)
                        if text:
                            ai_outputs.append(text)
                    elif isinstance(msg, ToolMessage):
                        tool_steps.append(f"Result from {msg.name}")

                if tool_steps:
                    with st.expander(f"MCP Tool Execution Steps ({len(tool_steps)})", expanded=False):
                        for step in tool_steps:
                            st.write(f"• {step}")

                if ai_outputs:
                    st.markdown(f"📚 {ai_outputs[-1]}")
                else:
                    st.warning("Agent finished without text output.")
            else:
                st.error("No results were generated. Please try again.")
        except Exception as e:
            st.error(f"An error occurred: {str(e)}")
            st.error("Please check your API keys and MCP configuration, and try again.")
        finally:
            st.session_state.is_generating = False
