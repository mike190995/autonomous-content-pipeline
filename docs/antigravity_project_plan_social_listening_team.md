# Antigravity Project Plan: Social Listening Agent Team

## 1. Project Overview
This workspace is dedicated to building, testing, and orchestrating a multi-agent social listening team. The architecture relies on the **Agent Skills (MCP)** paradigm. Instead of monolithic scrapers, we are building modular, deterministic tools that agents can invoke on-demand. All outputs, metrics, and insights will be natively routed to the Google Workspace ecosystem (Google Sheets, Google Docs, and BigQuery) to avoid third-party SaaS bloat.

## 2. Agent Roster & Roles
Antigravity Manager: Initialize the following agents in parallel. Each agent is responsible for a specific domain in the research pipeline.

### Agent A: The Ingestion Specialist (The "Eyes")
*   **Role:** Handles all API interactions, scraping, and raw data extraction. Navigates rate limits and authenticates with external platforms.
*   **Primary Skills (Tools):** 
    *   `Fetch_Platform_Metrics`: Pulls raw engagement payloads (views, likes, comments).
    *   `Extract_Video_Transcript`: Pulls closed captions via YouTube API or `yt-dlp`.
    *   `Scrape_Comment_Thread`: Extracts top 500 comments, filtering out spam.
*   **Allowed Access:** Terminal, Built-in Browser, External API endpoints.

### Agent B: The Quant Analyst (The "Calculator")
*   **Role:** Executes deterministic math, calculates engagement ratios, and flags statistical anomalies. (LLMs should not do raw math; this agent runs Python scripts to do it).
*   **Primary Skills (Tools):**
    *   `Calculate_Outlier_Score`: Formula: $Outlier Score = \frac{V_{video}}{V_{avg\_last\_10\_videos}}$
    *   `Compute_Engagement_Ratios`: Calculates Like-to-View and Comment-to-View metrics.
    *   `Identify_Velocity_Spikes`: Tracks search query acceleration over 7 days.
*   **Allowed Access:** Editor (Python math logic), Google BigQuery API.

### Agent C: The Qualitative Strategist (The "Brain")
*   **Role:** Parses unstructured text to extract semantic meaning, analyze visual/verbal hooks, and gauge audience sentiment.
*   **Primary Skills (Tools):**
    *   `Deconstruct_Hook_Framework`: Categorizes the first 5 seconds of a transcript (e.g., Curiosity Gap, Negative Framing).
    *   `Extract_Audience_Pain_Points`: Synthesizes recurring frustrations from comment threads.
    *   `Detect_Content_Gaps`: Cross-references audience questions against existing content.
*   **Allowed Access:** Editor, LLM Inference endpoints.

## 3. Data Flow & Google Workspace Integration
All data extracted and analyzed by the agents must be routed to Google-native destinations:
*   **Google Sheets (The Database):** Agent B will append all outlier scores, video URLs, and velocity metrics to a designated "Content Tracker" Sheet using the Google Sheets API.
*   **Google Docs (The Content Briefs):** Agent C will generate formatted Markdown artifacts (audience pain points, hook deconstructions, script templates) and export them directly to a shared Google Drive folder as Google Docs.
*   **BigQuery & Looker Studio (Future Scale):** As data scales beyond 10,000 rows, Agent A will dump raw JSON payloads into BigQuery, allowing Looker Studio to visualize sentiment drift and trending hooks.

## 4. Initial Antigravity Task Queue
Upon workspace initialization, agents should execute the following steps asynchronously:

*   **Task 1 [Agent A]:** Scaffold the Python project directory structure for the MCP server (`/src/ingestion`, `/src/analytics`, `/src/strategy`).
*   **Task 2 [Agent A]:** Write a Python script to authenticate with the YouTube Data API v3 and build the `Fetch_Platform_Metrics` function.
*   **Task 3 [Agent B]:** Write the deterministic Python logic for the `Calculate_Outlier_Score` tool, ensuring it accepts JSON payloads of view histories and outputs a float multiplier.
*   **Task 4 [Agent C]:** Draft the system prompt configuration for the `Deconstruct_Hook_Framework` skill, optimizing it for the active LLM.
*   **Task 5 [All Agents]:** Write integration tests for writing mock data to a Google Sheet and a Google Doc to verify workspace connectivity.