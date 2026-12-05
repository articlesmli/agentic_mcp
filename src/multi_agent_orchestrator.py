import os
import asyncio
from typing import Annotated, List, TypedDict
from langchain_ollama import ChatOllama
from langchain_core.messages import BaseMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from mcp import ClientSession
from mcp.client.sse import sse_client
from langchain_mcp_adapters.tools import load_mcp_tools

# Initialize local Ollama model
ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://172.20.0.1:11434")
print(f"Initialized Local LLM client pointing to {ollama_base_url}")
model = ChatOllama(model="llama3.1", base_url=ollama_base_url)

# 1. Expanded Agent State including error tracking & retry counts
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    plan: List[str]
    current_step: int
    retry_count: int
    last_error: str
    final_output: str

# 2. Planner Node: Generates or dynamically updates the execution plan
def planner_node(state: AgentState):
    messages = state["messages"]
    user_prompt = messages[0].content
    last_error = state.get("last_error", "")
    
    # If we hit an error, the planner reflects and adjusts the plan
    if last_error:
        print(f"[Planner Reflection] Caught error from previous step: '{last_error}'. Adjusting plan...")
        plan = [
            f"Alternative approach: Fallback parsing for query due to error.",
            "Execute tool call with corrected fallback parameters."
        ]
        return {"plan": plan, "current_step": 0, "last_error": ""}
    
    # Standard initial plan generation
    if "log" in user_prompt.lower():
        plan = [
            "Identify the target log file path from the prompt.",
            "Call analyze_local_logs to search for the specified keyword."
        ]
    else:
        plan = ["Answer the general query directly using local reasoning."]
        
    return {"plan": plan, "current_step": 0, "retry_count": 0, "last_error": ""}

# 3. Worker Node: Executes current plan step with error simulation/catch
def worker_node(state: AgentState):
    plan = state["plan"]
    current_step = state["current_step"]
    retry_count = state["retry_count"]
    
    if current_step >= len(plan):
        return {"final_output": "All plan steps completed successfully via self-correction loop."}
    
    active_task = plan[current_step]
    
    # Simulate a conditional execution check (e.g., forcing a self-correction test on step 1 if retries are low)
    try:
        if "analyze_local_logs" in active_task and retry_count == 0 and os.getenv("FORCE_ERROR_TEST") == "1":
            raise ValueError("Tool execution timeout / log path not found.")
            
        simulated_result = f"Successfully executed task: '{active_task}'"
        next_step = current_step + 1
        final_output = state.get("final_output", "")
        
        if next_step >= len(plan):
            final_output = f"Successfully executed all {len(plan)} steps in plan."

        return {
            "messages": [AIMessage(content=simulated_result)],
            "current_step": next_step,
            "final_output": final_output,
            "last_error": ""
        }
        
    except Exception as e:
        print(f"[Worker Error] Failed on step '{active_task}': {e}")
        return {
            "retry_count": retry_count + 1,
            "last_error": str(e)
        }

# 4. Conditional Router: Routes to planner if error occurred, otherwise continues or ends
def should_continue(state: AgentState):
    if state["last_error"]:
        # If there is an active error, route back to planner for reflection/replanning
        if state["retry_count"] > 2:
            return "end" # Guardrail against infinite loops
        return "replan"
    
    if state["current_step"] >= len(state["plan"]):
        return "end"
        
    return "continue"

# 5. Compile Self-Correcting Multi-Agent Graph
workflow = StateGraph(AgentState)

workflow.add_node("planner", planner_node)
workflow.add_node("worker", worker_node)

workflow.set_entry_point("planner")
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

multi_agent_graph = workflow.compile()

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

    initial_state = {
        "messages": [("user", "Can you check the logs for errors?")],
        "plan": [],
        "current_step": 0,
        "retry_count": 0,
        "last_error": "",
        "final_output": ""
    }
    
    print("Executing self-correcting multi-agent workflow...")
    result = multi_agent_graph.invoke(initial_state)
    
    print("\n--- Self-Correction Execution Summary ---")
    print(f"[Generated Plan] : {result.get('plan')}")
    print(f"[Final Output]   : {result.get('final_output')}")

if __name__ == "__main__":
    asyncio.run(run_agent())