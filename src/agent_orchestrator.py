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

# 1. Define Shared State Schema for Multi-Agent Collaboration
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    plan: List[str]
    current_step: int
    final_output: str

# 2. Planner Node: Analyzes input and generates an execution plan
def planner_node(state: AgentState):
    messages = state["messages"]
    user_prompt = messages[0].content
    
    if "log" in user_prompt.lower():
        plan = [
            "Identify the target log file path from the prompt.",
            "Call analyze_local_logs to search for the specified keyword."
        ]
    else:
        plan = ["Answer the general query directly using local reasoning."]
        
    return {"plan": plan, "current_step": 0}

# 3. Worker Node: Executes current plan step
def worker_node(state: AgentState):
    plan = state["plan"]
    current_step = state["current_step"]
    
    if current_step >= len(plan):
        return {"final_output": "All plan steps completed successfully."}
    
    active_task = plan[current_step]
    simulated_result = f"Completed execution of task: '{active_task}'"
    
    next_step = current_step + 1
    final_output = state.get("final_output", "")
    
    if next_step >= len(plan):
        final_output = f"Successfully executed all {len(plan)} steps in plan."

    return {
        "messages": [AIMessage(content=simulated_result)],
        "current_step": next_step,
        "final_output": final_output
    }

def should_continue(state: AgentState):
    if state["current_step"] >= len(state["plan"]):
        return "end"
    return "continue"

# Compile Multi-Agent Graph
workflow = StateGraph(AgentState)
workflow.add_node("planner", planner_node)
workflow.add_node("worker", worker_node)
workflow.set_entry_point("planner")
workflow.add_edge("planner", "worker")
workflow.add_conditional_edges("worker", should_continue, {"continue": "worker", "end": END})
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

    # Execute the multi-agent workflow
    initial_state = {
        "messages": [("user", "Can you check the logs for errors?")],
        "plan": [],
        "current_step": 0,
        "final_output": ""
    }
    
    print("Executing multi-agent workflow...")
    result = multi_agent_graph.invoke(initial_state)
    
    print("\n--- Agent Response ---")
    print(f"[Generated Plan]: {result.get('plan')}")
    print(f"[Final Output]  : {result.get('final_output')}")

if __name__ == "__main__":
    asyncio.run(run_agent())