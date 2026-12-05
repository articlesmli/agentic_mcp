# Local Agentic MCP (Model Context Protocol) with LangGraph and Ollama

A modular, privacy-first local AI agent framework that runs **100% on the local machine** using Docker, Ollama, LangGraph, and the Model Context Protocol (MCP).

This project demonstrates how to decouple an AI agent's "brain" (LLM reasoning) from its "hands" (tools) using standardised MCP communication over Server-Sent Events (SSE).

---

## Architecture Overview

The system is split into two independent Docker containers communicating over a custom bridge network:

1. **`mcp-tool-server`**: A lightweight microservice that securely exposes custom local capabilities (e.g., reading and searching local logs via `analyze_local_logs`) using the Model Context Protocol and FastMCP.
2. **`mcp-agent-loop` (Orchestrator)**: A Python script utilising **LangChain**, **LangGraph**, and **LangChain MCP Adapters** to dynamically discover tools, process user requests, and orchestrate local LLM calls.
3. **Ollama**: Runs locally on the host machine providing tool-capable intelligence (via `llama3.1`).

```text
+-------------------------------------------------------+
|                       Host Machine                    |
|                                                       |
|   +----------------+           +-------------------+  |
|   |     Ollama     |<----------|   Docker Bridge   |  |
|   |  (llama3.1)    |           |    (172.20.0.1)   |  |
|   +----------------+           +---------+---------+  |
|                                          |            |
+------------------------------------------|------------+
                                           |
+------------------------------------------|------------+
|                  Docker Network          |            |
|                                          v            |
|   +-----------------------+     SSE     +----------+  |
|   | mcp-agent-orchestrator|------------>|mcp-server|  |
|   |  (LangGraph / Agent)  |             +----------+  |
|   +-----------------------+                           |
+-------------------------------------------------------+

```

---

## Prerequisites

Before getting started, ensure you have the following installed on the host machine:

* [Docker and Docker Compose](https://docs.docker.com/get-docker/)
* [Ollama](https://ollama.com/) running locally

---

## Installation and Setup

### 1. Clone the Repository

```bash
git clone [https://github.com/articlesmli/agentic_mcp.git](https://github.com/articlesmli/agentic_mcp.git)
cd agentic_mcp

```

### 2. Set Up Virtual Environment

Create and activate the local virtual environment (`venv_e_ml_s`):

```bash
python -m venv venv_e_ml_s
source venv_e_ml_s/bin/activate

```

### 3. Pull a Tool-Compatible Local LLM

Because the agent uses native function/tool calling, ensure you have a tool-capable model pulled in Ollama:

```bash
ollama pull llama3.1

```

### 4. Configure Docker Network Gateway (Linux Setup)

On Linux, custom Docker bridge networks require an explicit gateway IP to talk to host services like Ollama. Find the Docker gateway IP:

```bash
docker network inspect agentic-mcp_default --format='{{range .IPAM.Config}}{{.Gateway}}{{end}}'

```

*(If it returns `172.20.0.1`, ensure `src/agent_orchestrator.py` or environment variable points to `http://172.20.0.1:11434`).*

### 5. Build and Run the Containers

Spin up the stack using Docker Compose:

```bash
docker compose up --build -d

```

To view the live agent execution logs and test query results:

```bash
docker compose logs -f agent-orchestrator

```

---

## Project Structure

```text
agentic_mcp/
├── .github/
│   └── workflows/
│       ├── cd.yml                  # Secure enterprise registry image promotion
│       └── ci.yml                  # Linting & async pytest pipelines
├── src/
│   ├── agent_orchestrator.py       # LangGraph React Agent loop & MCP client
│   └── server_tools.py             # FastMCP tool server
├── tests/
│   ├── evals/                      # Autonomous agent evaluation framework
│   │   ├── dataset.json            # Benchmark prompts & target criteria
│   │   └── test_agent_eval.py      # Pytest runner for trajectory & metrics
│   ├── integration_mcp/
│   │   └── test_protocol.py        # Asynchronous MCP protocol contract tests
│   └── unit/
│       └── test_tools.py           # Deterministic unit tests
├── docker-compose.yml              # Multi-container orchestration setup
├── Dockerfile                      # Multi-stage security-hardened container config
├── pyproject.toml                  # Python package configuration
├── LICENSE                         # MIT License
└── venv_e_ml_s/                    # Local Python virtual environment

```

---

## Testing & Agent Evaluation

### Local Test Execution

Run the complete test suite (unit tests, protocol contracts, and agent evaluations) using `pytest` inside your active virtual environment:

```bash
pytest -v

```

### Agent Evaluation Framework (`tests/evals/`)

Unlike traditional unit tests that verify discrete functions, this project includes a dedicated agent evaluation suite that measures autonomous behavior against a benchmark dataset:

* **Trajectory & Step Limits:** Monitors loop execution to prevent infinite tool-calling loops (`max_steps` assertions).
* **Tool Routing Precision:** Validates that the agent correctly maps user intent to the appropriate MCP tools.
* **Semantic Content Verification:** Checks output quality against expected keywords (`must_contain`).
* **Cost & Telemetry Tracking:** Aggregates wall-clock latency and token consumption metrics per run.

### CI/CD Workflows

* **CI (`ci.yml`):** Automatically triggers on pushes and pull requests to `main` or `dev`, running Flake8 linting, core unit tests, and asynchronous MCP protocol integration tests.
* **CD (`cd.yml`):** Automatically triggers on semantic version tag pushes (`v*.*.*`), building and pushing secure multi-stage Docker images to your enterprise container registry.

---

## How It Works

1. **Initialization:** The orchestrator boots up, connects to Ollama on the host machine, and opens an SSE connection to the MCP tool server (`http://mcp-server:8000/sse`).
2. **Tool Discovery:** The orchestrator runs an initialization handshake and automatically maps available MCP tools into LangChain-compatible schemas using `load_mcp_tools`.
3. **Execution:** When given a prompt (e.g., *"Can you check the logs at /app/src/server_tools.py for the keyword 'def'?"*), the LangGraph React agent evaluates available tools, executes the request via the tool server, and formulates a final intelligent response.

---

## License

Distributed under the **MIT License**. See the repository for more details.