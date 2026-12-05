from typing import Annotated, List, TypedDict
from langchain_core.messages import BaseMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages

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
    
    # Deterministic planner parsing the prompt to build a structured task list
    if "log" in user_prompt.lower():
        plan = [
            "Identify the target log file path from the prompt.",
            "Call analyze_local_logs to search for the specified keyword."
        ]
    else:
        plan = ["Answer the general query directly using local reasoning."]
        
    return {"plan": plan, "current_step": 0}

# 3. Worker Node: Executes the current active step and manages progression
def worker_node(state: AgentState):
    plan = state["plan"]
    current_step = state["current_step"]
    
    if current_step >= len(plan):
        return {"final_output": "All plan steps completed successfully."}
    
    active_task = plan[current_step]
    
    # Simulate worker execution / tool dispatch via MCP client adapter
    simulated_result = f"Completed execution of task: '{active_task}'"
    
    next_step = current_step + 1
    final_output = state.get("final_output", "")
    
    # If this is the final step, populate the completion summary
    if next_step >= len(plan):
        final_output = f"Successfully executed all {len(plan)} steps in plan."

    return {
        "messages": [AIMessage(content=simulated_result)],
        "current_step": next_step,
        "final_output": final_output
    }

# 4. Conditional Router: Determines if the workflow continues or concludes
def should_continue(state: AgentState):
    if state["current_step"] >= len(state["plan"]):
        return "end"
    return "continue"

# 5. Compile Multi-Agent Graph (Planner-Worker Architecture)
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
        "end": END
    }
)

multi_agent_graph = workflow.compile()

# 6. Execution Entrypoint for Local Testing / Demonstration
if __name__ == "__main__":
    test_state = {
        "messages": [("user", "Can you check the logs for errors?")],
        "plan": [],
        "current_step": 0,
        "final_output": ""
    }
    
    print("--- Running Multi-Agent Orchestrator ---")
    result = multi_agent_graph.invoke(test_state)
    
    print("\n[Generated Plan]:")
    for idx, step in enumerate(result.get("plan", []), 1):
        print(f"  {idx}. {step}")
        
    print(f"\n[Final Output]: {result.get('final_output')}")
    print("----------------------------------------")