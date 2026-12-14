import asyncio
import os
from typing import Any, Callable, Dict, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

from prompt import user_goal_prompt

cfg = RunnableConfig(recursion_limit=100)

COMPOSIO_SYSTEM_GUIDANCE = """
You are connected via Composio MCP meta-tools.
To interact with YouTube, Notion, or Google Drive:
1. Call `COMPOSIO_SEARCH_TOOLS` to discover the exact tool slugs and input schemas you need.
2. Call `COMPOSIO_MULTI_EXECUTE_TOOL` to execute those tool slugs (for example searching YouTube videos, creating a YouTube playlist, adding videos to it, and creating/populating a Notion page or Google Drive document).
3. Your YouTube, Notion, and Google Drive accounts are already connected as active defaults—do NOT initiate new OAuth connections unless a tool explicitly reports an inactive connection.
4. For Notion, first search for an accessible parent page using `NOTION_SEARCH_NOTION_PAGE` (or `NOTION_FETCH_DATA`) before calling `NOTION_CREATE_NOTION_PAGE`.
5. Use `YOUTUBE_SEARCH_YOU_TUBE` to find real `videoId` values and build real `https://www.youtube.com/watch?v=<videoId>` links for the Notion/Drive document and your response. Try `YOUTUBE_CREATE_PLAYLIST` and `YOUTUBE_ADD_VIDEO_TO_PLAYLIST`; if the YouTube API returns a quota error, report the verified real `watch?v=...` video links cleanly without inventing a playlist or search URL.
6. Only use the secondary tool specified by the user (Notion or Google Drive).
""".strip()


def initialize_model(google_api_key: str) -> ChatGoogleGenerativeAI:
    """Initialize the Gemini chat model using the provided API key."""
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=google_api_key,
    )


def _build_mcp_config(
    youtube_mcp_url: str,
    drive_mcp_url: Optional[str] = None,
    notion_mcp_url: Optional[str] = None,
    composio_api_key: Optional[str] = None,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> tuple[Dict[str, Dict[str, Any]], bool]:
    """Build MultiServerMCPClient configuration for Composio or standalone MCP URLs."""
    is_composio = "connect.composio.dev" in (youtube_mcp_url or "") or bool(composio_api_key and "composio" in (youtube_mcp_url or ""))

    if is_composio:
        headers = {"x-consumer-api-key": composio_api_key} if composio_api_key else {}
        config: Dict[str, Dict[str, Any]] = {
            "composio": {
                "url": youtube_mcp_url or "https://connect.composio.dev/mcp",
                "transport": "streamable_http",
                "headers": headers,
            }
        }
        if drive_mcp_url and progress_callback:
            progress_callback("Added Google Drive integration... ✅")
        if notion_mcp_url and progress_callback:
            progress_callback("Added Notion integration... ✅")
        return config, True

    config = {
        "youtube": {
            "url": youtube_mcp_url,
            "transport": "streamable_http",
        }
    }
    if drive_mcp_url:
        config["drive"] = {"url": drive_mcp_url, "transport": "streamable_http"}
        if progress_callback:
            progress_callback("Added Google Drive integration... ✅")
    if notion_mcp_url:
        config["notion"] = {"url": notion_mcp_url, "transport": "streamable_http"}
        if progress_callback:
            progress_callback("Added Notion integration... ✅")

    return config, False


async def setup_agent_with_tools(
    google_api_key: str,
    youtube_mcp_url: str,
    drive_pipedream_url: Optional[str] = None,
    notion_pipedream_url: Optional[str] = None,
    composio_api_key: Optional[str] = None,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> tuple[Any, bool]:
    """Set up the LangGraph ReAct agent with YouTube and Drive/Notion MCP tools."""
    if progress_callback:
        progress_callback("Setting up agent with tools... ✅")

    tools_config, is_composio = _build_mcp_config(
        youtube_mcp_url=youtube_mcp_url,
        drive_mcp_url=drive_pipedream_url,
        notion_mcp_url=notion_pipedream_url,
        composio_api_key=composio_api_key,
        progress_callback=progress_callback,
    )

    if progress_callback:
        progress_callback("Initializing MCP client... ✅")
    mcp_client = MultiServerMCPClient(tools_config)

    if progress_callback:
        progress_callback("Getting available tools... ✅")
    tools = await mcp_client.get_tools()

    if progress_callback:
        progress_callback("Creating AI agent... ✅")
    mcp_orch_model = initialize_model(google_api_key)
    agent = create_react_agent(mcp_orch_model, tools)

    if progress_callback:
        progress_callback("Setup complete! Starting to generate learning path... ✅")

    return agent, is_composio


def run_agent_sync(
    google_api_key: str,
    youtube_pipedream_url: str,
    drive_pipedream_url: Optional[str] = None,
    notion_pipedream_url: Optional[str] = None,
    composio_api_key: Optional[str] = None,
    user_goal: str = "",
    progress_callback: Optional[Callable[[str], None]] = None,
) -> dict:
    """Synchronous wrapper for running the Learning Path agent."""

    async def _run():
        agent, is_composio = await setup_agent_with_tools(
            google_api_key=google_api_key,
            youtube_mcp_url=youtube_pipedream_url,
            drive_pipedream_url=drive_pipedream_url,
            notion_pipedream_url=notion_pipedream_url,
            composio_api_key=composio_api_key,
            progress_callback=progress_callback,
        )

        target_tool = "Notion" if notion_pipedream_url else "Google Drive"
        learning_path_prompt = (
            f"User Goal: {user_goal}\n"
            f"Preferred Document Tool: {target_tool}\n"
            f"{user_goal_prompt}"
        )

        messages = []
        if is_composio:
            messages.append(SystemMessage(content=COMPOSIO_SYSTEM_GUIDANCE))
        messages.append(HumanMessage(content=learning_path_prompt))

        if progress_callback:
            progress_callback("Generating your learning path...")

        result = await agent.ainvoke({"messages": messages}, config=cfg)

        if progress_callback:
            progress_callback("Learning path generation complete!")

        return result

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()
