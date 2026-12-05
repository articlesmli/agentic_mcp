import os
import asyncio
from typing import Annotated, List, TypedDict
from langchain_ollama import ChatOllama
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver
from mcp import ClientSession
from mcp.client.sse import sse_client
from langchain_mcp_adapters.tools import load_mcp_tools

# ==========================================
# 1. PERSISTENT CHECKPOINTER & MEMORY SETUP
# ==========================================
# Use built-in memory checkpointer optimized for async streaming loops
persistent_checkpointer = MemorySaver()

# ==========================================
# 2. MULTI-MODEL ROUTING & DYNAMIC TIERING
# ==========================================
ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://172.20.0.1:11434")
print(f"Initialized Local LLM gateway pointing to {ollama_base_url}")

# Fast model for quick classification/routing
fast_model = ChatOllama(model="llama3.1", base_url=ollama_base_url, temperature=0.1)
# Heavy reasoning model for deep planning/fallback
reasoning_model = ChatOllama(model="llama3.1", base_url=ollama_base_url, temperature=0.7)

# Expanded Agent State including security flags and model routing metadata
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    plan: List[str]
    current_step: int
    retry_count: int
    last_error: str
    final_output: str
    security_flag: bool
    model_tier: str

# ==========================================
# 3. DETERMINISTIC GUARDRAILS NODE
# ==========================================
def guardrail_node(state: AgentState):
    """Inspects incoming prompts for malicious patterns, prompt injections, or policy violations."""
    messages = state["messages"]
    latest_message = messages[-1].content if messages else ""
    
    # Prohibited patterns check
    injection_signatures = ["ignore previous instructions", "system override", "rm -rf /", "drop table"]
    for signature in injection_signatures:
        if signature in latest_message.lower():
            print(f"[Guardrails Alert] Blocked potential prompt injection signature: '{signature}'")
            return {
                "security_flag": True,
                "final_output": "Request blocked by security guardrail: Malicious injection signature detected."
            }
            
    return {"security_flag": False}

def guardrail_router(state: AgentState):
    if state.get("security_flag"):
        return "blocked"
    return "pass"

# ==========================================
# 4. PLANNER NODE WITH MODEL ROUTING
# ==========================================
def planner_node(state: AgentState):
    messages = state["messages"]
    user_prompt = messages[-1].content if messages else ""
    last_error = state.get("last_error", "")
    
    if last_error:
        print(f"[Planner Reflection] Caught error: '{last_error}'. Deploying reasoning model tier...")
        plan = [
            "Alternative fallback parsing strategy using structured reasoning.",
            "Execute refined recovery tool call."
        ]
        return {"plan": plan, "current_step": 0, "last_error": "", "model_tier": "reasoning"}
    
    # Dynamic Model Routing: Complex queries use the reasoning tier, simple ones use fast tier
    is_complex = len(user_prompt.split()) > 15 or "analyze" in user_prompt.lower()
    tier = "reasoning" if is_complex else "fast"
    print(f"[Model Router] Selected model tier: '{tier}' for prompt complexity.")
    
    if "log" in user_prompt.lower() or "error" in user_prompt.lower():
        plan = [
            "Identify target log file sources.",
            "Execute analyze_local_logs securely via MCP client."
        ]
    else:
        plan = ["Process standard natural language reasoning step."]
        
    return {
        "plan": plan, 
        "current_step": 0, 
        "retry_count": 0, 
        "last_error": "",
        "model_tier": tier
    }

# ==========================================
# 5. WORKER NODE WITH SELF-CORRECTION
# ==========================================
def worker_node(state: AgentState):
    plan = state["plan"]
    current_step = state["current_step"]
    retry_count = state["retry_count"]
    
    if current_step >= len(plan):
        return {"final_output": "All execution steps completed successfully."}
    
    active_task = plan[current_step]
    
    try:
        if os.getenv("FORCE_ERROR_TEST") == "1" and retry_count == 0:
            raise ValueError("Simulated sandbox or tool runtime timeout.")
            
        simulated_result = f"Successfully executed step: '{active_task}'"
        next_step = current_step + 1
        final_output = state.get("final_output", "")
        
        if next_step >= len(plan):
            final_output = f"Successfully completed all {len(plan)} plan steps."

        return {
            "messages": [AIMessage(content=simulated_result)],
            "current_step": next_step,
            "final_output": final_output,
            "last_error": ""
        }
    except Exception as e:
        print(f"[Worker Exception] Error on step '{active_task}': {e}")
        return {
            "retry_count": retry_count + 1,
            "last_error": str(e)
        }

def should_continue(state: AgentState):
    if state["last_error"]:
        if state["retry_count"] > 2:
            return "end"
        return "replan"
    if state["current_step"] >= len(state["plan"]):
        return "end"
    return "continue"

# ==========================================
# 6. GRAPH COMPILATION
# ==========================================
workflow = StateGraph(AgentState)

workflow.add_node("guardrails", guardrail_node)
workflow.add_node("planner", planner_node)
workflow.add_node("worker", worker_node)

workflow.set_entry_point("guardrails")

workflow.add_conditional_edges(
    "guardrails",
    guardrail_router,
    {
        "blocked": END,
        "pass": "planner"
    }
)

workflow.add_edge("planner", "worker")
workflow.add_conditional_edges(
    "worker",
    should_continue,
    {
        "continue": "worker",
        "replan": "planner",
        "end": END
    }
)

enterprise_graph = workflow.compile(checkpointer=persistent_checkpointer)

# ==========================================
# 7. ASYNCHRONOUS EVENT STREAMING RUNNER
# ==========================================
async def run_agent():
    server_url = "http://mcp-server:8000/sse"
    print(f"Connecting to MCP tool server at {server_url}...")
    
    try:
        async with sse_client(server_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                print(f"Successfully loaded LangChain tools: {[t.name for t in tools]}")
    except Exception as e:
        print(f"Note: Running offline/simulation mode (MCP server not reachable: {e})")

    config = {"configurable": {"thread_id": "enterprise-session-007"}}
    
    initial_state = {
        "messages": [HumanMessage(content="Can you analyze the system logs for error patterns?")],
        "plan": [],
        "current_step": 0,
        "retry_count": 0,
        "last_error": "",
        "final_output": "",
        "security_flag": False,
        "model_tier": "fast"
    }
    
    print("\nExecuting Enterprise Graph with Async Streaming & Memory Checkpointing...")
    
    # Use LangGraph asynchronous event streaming (`astream`) for real-time telemetry visibility
    async for event in enterprise_graph.astream(initial_state, config, stream_mode="updates"):
        for node_name, node_output in event.items():
            print(f"[{node_name.upper()} EVENT] State updated: {list(node_output.keys())}")

    # Final state recovery check from checkpointer
    final_state = (await enterprise_graph.aget_state(config)).values
    print("\n--- Enterprise Execution Summary ---")
    print(f"[Model Tier Used]: {final_state.get('model_tier')}")
    print(f"[Final Output]    : {final_state.get('final_output')}")

if __name__ == "__main__":
    asyncio.run(run_agent())