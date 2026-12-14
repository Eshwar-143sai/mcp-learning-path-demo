# Learning Path Generator (MCP + Gemini + Streamlit)

A Streamlit web application that uses **Model Context Protocol (MCP)** with **Google Gemini (`gemini-2.5-flash`)**, **LangGraph**, **YouTube**, and **Notion / Google Drive** (via Composio Connect MCP) to generate a structured day-wise learning path document and curated video resources from a user's learning goal.

## Features

- Generates a day-wise learning plan tailored to a user's goal and timeframe
- Discovers real YouTube learning videos via MCP tools
- Creates and populates a structured Notion page (or Google Drive document) with clickable video links
- Loads API keys and MCP endpoints securely from `.env` (never committed to Git)

## Project Structure

- `app.py` — Streamlit UI, `.env` loading, progress tracking, and output formatting
- `utils.py` — LangGraph ReAct agent and `MultiServerMCPClient` integration
- `prompt.py` — Structured prompt instructions for planning and publishing the learning path
- `requirements.txt` — Python dependencies
- `.env.example` — Environment variable template
- `TESTING.md` — QA test plan, functional/integration/security test cases, and execution report

## Prerequisites

- **Python 3.10+** (verified on Python 3.11)
- Google AI Studio API Key (`GEMINI_API_KEY`)
- Composio or MCP endpoint URLs for YouTube and Notion / Google Drive

## How to Run

1. **Clone the repository and open the folder:**
   ```bash
   git clone https://github.com/Eshwar-143sai/mcp-learning-path-demo.git
   cd mcp-learning-path-demo
   ```

2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` (`.env` is excluded by `.gitignore`) and fill in your credentials:
   ```bat
   copy .env.example .env
   ```
   *(On macOS/Linux: `cp .env.example .env`)*

   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   COMPOSIO_API_KEY=your_composio_api_key_here
   YOUTUBE_MCP_URL=https://connect.composio.dev/mcp
   NOTION_MCP_URL=https://connect.composio.dev/mcp
   DRIVE_MCP_URL=
   ```

5. **Run the Streamlit app:**
   ```bash
   streamlit run app.py
   ```
   Open `http://localhost:8501` in your browser.

## QA & Testing

See **[TESTING.md](./TESTING.md)** for the full QA test report, integration checks, edge-case coverage, and observed defects/mitigations.
