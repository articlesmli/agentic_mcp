# Local Agentic MCP (Model Context Protocol) with LangGraph and Ollama

A production-grade, privacy-first local AI agent framework that runs **100% on the local machine** using Docker, Ollama, LangGraph, and the Model Context Protocol (MCP). 

This project demonstrates how to decouple an AI agent's "brain" (LLM reasoning) from its "hands" (tools) using standardized MCP communication over Server-Sent Events (SSE). It incorporates enterprise-tier features including deterministic guardrails, multi-model routing, self-healing reflection loops, asynchronous event streaming, and persistent memory checkpointing.

---


## Core Architecture Overview

The system architecture is structured around a decoupled microservice pattern that separates tool execution from graph orchestration:

* **`mcp-tool-server`**: Built with FastAPI and FastMCP, this service exposes local capabilities (such as log analysis and system inspection) via the open standard Model Context Protocol.
* **`mcp-agent-loop` (Enterprise Orchestrator)**: Written in Python using **LangGraph** and **LangChain**, this engine manages state transitions, parses user intent, and enforces security guardrails.
* **Ollama Gateway**: Runs locally on the host machine, serving tool-capable models (`llama3.1`) across dynamic speed/reasoning tiers.

---

## Key Enterprise Features

* **Deterministic Guardrails (`guardrails` node):** Intercepts incoming prompts for malicious patterns and prompt injection signatures (`ignore previous instructions`, `system override`, `rm -rf`) before any LLM reasoning takes place.
* **Multi-Model Routing & Tiering:** Dynamically evaluates prompt complexity to route simple tasks to a lightning-fast model tier (`temperature=0.1`) and complex planning tasks to a deep reasoning model tier (`temperature=0.7`).
* **Self-Correction & Reflection Loop:** If a worker tool execution fails or times out, the error state is caught and fed back to the planner, which dynamically rewrites remaining steps instead of crashing the graph.
* **Asynchronous Event Streaming (`astream`):** Leverages LangGraph's asynchronous streaming primitives to emit real-time node state transitions and execution telemetry.
* **Persistent Memory Checkpointing (`MemorySaver`):** Maintains execution history across multi-turn sessions using thread-scoped checkpointing.

---

## System Topology & Data Flow

```text
+-------------------------------------------------------------------------+
|                              Host Machine                               |
|                                                                         |
|   +--------------------+               +-----------------------------+  |
|   |       Ollama       |<--------------| Docker Bridge (172.20.0.1)  |  |
|   | (llama3.1 Fast/Res)|               +--------------+--------------+  |
|   +--------------------+                              |                 |
+-------------------------------------------------------|-----------------+
                                                        |
+-------------------------------------------------------|-----------------+
|                        Docker Network                 v                 |
|                                            +---------------------+      |
|   +-----------------------+     SSE        |  mcp-tool-server    |      |
|   | mcp-agent-orchestrator|--------------->|  (FastMCP / Tools)  |      |
|   | (Guardrails -> Planner|                +---------------------+      |
|   |  -> Worker -> Stream) |                                             |
|   +-----------------------+                                             |
+-------------------------------------------------------------------------+

```

---

## Prerequisites

Ensure your host environment satisfies the following requirements:

* [Docker and Docker Compose](https://docs.docker.com/get-docker/)
* [Ollama](https://ollama.com/) running locally with a tool-compatible model pulled:
```bash
ollama pull llama3.1

```


* Python 3.10+ installed locally for virtual environment execution.

---

## Installation & Setup

### 1. Clone the Repository

```bash
git clone [https://github.com/articlesmli/agentic_mcp.git](https://github.com/articlesmli/agentic_mcp.git)
cd agentic_mcp

```

### 2. Set Up Virtual Environment & Dependencies

```bash
python -m venv venv_e_ml_s
source venv_e_ml_s/bin/activate
pip install --upgrade pip
pip install -r requirements.txt # (or poetry install / pip install poetry.toml dependencies)

```

### 3. Configure Docker Network Gateway (Linux Setup)

On Linux environments, custom Docker bridge networks require an explicit gateway IP to route traffic to host services like Ollama. Inspect your bridge gateway:

```bash
docker network inspect agentic-mcp_default --format='{{range .IPAM.Config}}{{.Gateway}}{{end}}'

```

*(Ensure `src/agent_orchestrator.py` references `http://172.20.0.1:11434` or your host gateway).*

### 4. Build and Run the Stack via Docker Compose

```bash
docker compose up --build -d

```

To monitor live container logs:

```bash
docker compose logs -f agent-orchestrator

```

---

## Project Structure & Code Layout

```text
agentic_mcp/
├── .github/
│   └── workflows/
│       ├── cd.yml                  # Secure enterprise container registry promotion
│       └── ci.yml                  # Linting & async pytest test pipelines
├── src/
│   ├── agent_orchestrator.py       # Enterprise LangGraph engine (Guardrails, Routing, Streaming)
│   └── server_tools.py             # FastMCP protocol microservice server
├── tests/
│   ├── evals/                      # Autonomous agent evaluation framework
│   │   ├── dataset.json            # Benchmark prompts & assertion target criteria
│   │   └── test_agent_eval.py      # Pytest runner for execution trajectories & metrics
│   ├── integration_mcp/
│   │   └── test_protocol.py        # Asynchronous MCP protocol contract tests
│   └── unit/
│       └── test_tools.py           # Deterministic unit tests for tool functions
├── docker-compose.yml              # Multi-container orchestration setup
├── Dockerfile                      # Multi-stage security-hardened container configuration
├── pyproject.toml                  # Python package configuration and metadata
└── LICENSE                         # MIT License

```

---

## Running the Enterprise Orchestrator

Execute the main orchestrator script within your active virtual environment:

```bash
python src/agent_orchestrator.py

```

### Expected Output Trace

```text
Initialized Local LLM gateway pointing to [http://172.20.0.1:11434](http://172.20.0.1:11434)
Connecting to MCP tool server at http://mcp-server:8000/sse...
Note: Running offline/simulation mode (MCP server not reachable: unhandled errors in a TaskGroup)

Executing Enterprise Graph with Async Streaming & Memory Checkpointing...
[GUARDRAILS EVENT] State updated: ['security_flag']
[Model Router] Selected model tier: 'reasoning' for prompt complexity.
[PLANNER EVENT] State updated: ['plan', 'current_step', 'retry_count', 'last_error', 'model_tier']
[WORKER EVENT] State updated: ['messages', 'current_step', 'final_output', 'last_error']
[WORKER EVENT] State updated: ['messages', 'current_step', 'final_output', 'last_error']

--- Enterprise Execution Summary ---
[Model Tier Used]: reasoning
[Final Output]    : Successfully completed all 2 plan steps.

```

---

## Fault Simulation & Self-Healing Tests

To test the self-healing planner-worker reflection loop under simulated runtime exceptions (such as tool timeouts or restricted paths), activate the error injection flag:

```bash
FORCE_ERROR_TEST=1 python src/agent_orchestrator.py

```

---

## Testing & Autonomous Evaluation Framework

Run the complete test suite (unit tests, MCP protocol contract checks, and agent evaluation benchmarks) using `pytest`:

```bash
pytest -v

```

### Agent Evaluation Metrics (`tests/evals/`)

* **Trajectory & Step Limits:** Asserts that multi-agent loops complete within strict `max_steps` bounds to prevent infinite loops.
* **Tool Routing Precision:** Measures accuracy in mapping user natural language prompts to correct MCP tool definitions.
* **Semantic Verification:** Validates response quality against expected keyword payloads (`must_contain`).
* **Telemetry Tracking:** Aggregates wall-clock latency and token consumption metrics per execution thread.

---

## CI/CD Workflows

* **CI Pipeline (`ci.yml`):** Automatically triggers on pushes and pull requests to `main`/`dev`, running Flake8 linting, core unit tests, and asynchronous MCP protocol integration suites.
* **CD Pipeline (`cd.yml`):** Triggers on semantic version tags (`v*.*.*`), building and promoting multi-stage secure container images to your enterprise registry.

---

## License

Distributed under the **MIT License**. See `LICENSE` for more information.

