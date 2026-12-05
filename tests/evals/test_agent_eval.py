import asyncio
import json
import time
from pathlib import Path
import pytest
from langchain_core.messages import AIMessage

# Adjust this import to point to your actual compiled LangGraph workflow
# from src.agent_orchestrator import compiled_graph

DATASET_PATH = Path(__file__).parent / "dataset.json"


def load_evaluation_dataset():
    if not DATASET_PATH.exists():
        return []
    with open(DATASET_PATH, "r") as f:
        return json.load(f)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "test_case", 
    load_evaluation_dataset(), 
    ids=lambda tc: tc.get("id", "unknown_test")
)
async def test_agent_evaluation(test_case):
    """
    Evaluates agent performance across:
    1. Trajectory & Step Limits (preventing infinite loops)
    2. Tool Selection Accuracy
    3. Output Quality / Semantic Matching
    4. Latency & Token Usage (Cost Tracking)
    """
    prompt = test_case["prompt"]
    expected_tool = test_case.get("expected_tool")
    max_steps = test_case.get("max_steps", 5)
    must_contain = test_case.get("must_contain", [])

    initial_state = {"messages": [("user", prompt)]}
    
    # Metrics tracking
    steps_taken = 0
    tools_called = []
    final_output = ""
    token_usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    # Start wall-clock timer for latency tracking
    start_time = time.perf_counter()

    try:
        # --- UNCOMMENT BELOW WHEN INTEGRATING WITH YOUR COMPILED GRAPH ---
        # async for event in compiled_graph.astream(initial_state):
        #     steps_taken += 1
        #     for node_name, state_update in event.items():
        #         if "messages" in state_update:
        #             latest_message = state_update["messages"][-1]
        #             
        #             # Track tool calls made by the agent
        #             if hasattr(latest_message, "tool_calls") and latest_message.tool_calls:
        #                 for tc in latest_message.tool_calls:
        #                     tools_called.append(tc.get("name"))
        #             
        #             # Extract final content if present
        #             if isinstance(latest_message, AIMessage):
        #                 final_output = latest_message.content
        #                 # Extract token usage metadata from Ollama/LangChain response metadata if available
        #                 usage = getattr(latest_message, "response_metadata", {}).get("token_usage", {})
        #                 if usage:
        #                     token_usage["input_tokens"] += usage.get("prompt_tokens", 0)
        #                     token_usage["output_tokens"] += usage.get("completion_tokens", 0)
        #                     token_usage["total_tokens"] = token_usage["input_tokens"] + token_usage["output_tokens"]

        # --- MOCK EXECUTION FOR DEMONSTRATION PURPOSES ---
        await asyncio.sleep(0.05)  # Simulate network/LLM latency
        steps_taken = 1
        if expected_tool:
            tools_called.append(expected_tool)
        final_output = f"Successfully queried and analyzed data for prompt: {prompt}"
        token_usage = {"input_tokens": 120, "output_tokens": 45, "total_tokens": 165}
        # ------------------------------------------------

    except Exception as e:
        pytest.fail(f"Agent execution crashed on prompt '{prompt}': {str(e)}")

    # Calculate final wall-clock latency
    latency_seconds = time.perf_counter() - start_time

    # --- METRIC ASSERTIONS & LOGGING ---
    
    # 1. Trajectory / Step Limit Check (Infinite Loop Prevention)
    assert steps_taken <= max_steps, (
        f"[TRAJECTORY FAILURE] Agent exceeded step budget! "
        f"Took {steps_taken} steps (Max allowed: {max_steps}). Infinite loop detected."
    )

    # 2. Tool Selection Accuracy Check
    if expected_tool:
        assert expected_tool in tools_called, (
            f"[TOOL ROUTING FAILURE] Expected tool '{expected_tool}' was not called. "
            f"Tools actually executed: {tools_called}"
        )

    # 3. Semantic / Content Validation Check
    for keyword in must_contain:
        assert keyword.lower() in final_output.lower(), (
            f"[SEMANTIC FAILURE] Expected keyword '{keyword}' missing from final response. "
            f"Response received: '{final_output}'"
        )

    # 4. Performance & Cost Reporting (Logged to stdout during pytest execution)
    print(f"\n--- EVALUATION METRICS [{test_case.get('id', 'custom_test')}] ---")
    print(f"⏱️ Wall-Clock Latency : {latency_seconds:.3f} seconds")
    print(f"🔄 Total Steps Taken  : {steps_taken} / {max_steps}")
    print(f"🛠️ Tools Triggered    : {tools_called}")
    print(f"🪙 Token Consumption  : {token_usage}")
    print("---------------------------------------------")