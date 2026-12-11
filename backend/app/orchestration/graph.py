"""Compiled LangGraph StateGraph for PSYNERGY AI multi-agent orchestration."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.contracts.agent import AgentState
from app.orchestration.nodes import build_graph_nodes
from app.orchestration.registry import AgentRegistry
from app.orchestration.routing import evaluate_safety_route


def build_orchestration_graph(registry: AgentRegistry | None = None) -> Any:
    """Build and compile the central PSYNERGY AI LangGraph workflow."""
    active_registry = registry or AgentRegistry()
    nodes = build_graph_nodes(active_registry)

    workflow = StateGraph(AgentState)

    for node_name, node_fn in nodes.items():
        workflow.add_node(node_name, node_fn)

    workflow.add_edge(START, "validate_request")
    workflow.add_edge("validate_request", "load_context")
    workflow.add_edge("load_context", "risk_detection")

    workflow.add_conditional_edges(
        "risk_detection",
        evaluate_safety_route,
        {
            "safety_support": "safety_support_response",
            "supportive_clarification": "clarification_response",
            "standard": "intent_classification",
        },
    )

    workflow.add_edge("safety_support_response", "final_safety_validation")
    workflow.add_edge("clarification_response", "final_safety_validation")

    workflow.add_edge("intent_classification", "specialised_agents")
    workflow.add_edge("specialised_agents", "personalisation")
    workflow.add_edge("personalisation", "response_assembly")
    workflow.add_edge("response_assembly", "final_safety_validation")

    workflow.add_edge("final_safety_validation", END)

    return workflow.compile()
