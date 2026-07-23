from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from agents.fact_checker import fact_checker_node
from agents.multimodal_constraints import MultimodalConstraints, parse_multimodal_constraints
from agents.retrieval import retrieval_node
from agents.router import router_node
from agents.state import AgentState
from rag.query_rewrite import rewrite_for_retrieval


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("router", router_node)
    graph.add_node("retrieval", retrieval_node)
    graph.add_node("fact_checker", fact_checker_node)
    graph.add_edge(START, "router")
    graph.add_edge("router", "retrieval")
    graph.add_edge("retrieval", "fact_checker")
    graph.add_edge("fact_checker", END)
    return graph.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run_agent_pipeline(
    user_query: str,
    chat_history: list[dict] | None = None,
    multimodal_constraints: MultimodalConstraints | None = None,
    *,
    skip_query_rewrite: bool | None = None,
    use_graph: bool = True,
) -> AgentState:
    history = chat_history or []
    if multimodal_constraints is None:
        constraints = parse_multimodal_constraints(user_query, history)
    else:
        constraints = multimodal_constraints
    if skip_query_rewrite is None:
        skip_query_rewrite = not history
    retrieval_query = (
        user_query
        if skip_query_rewrite
        else rewrite_for_retrieval(user_query, history, constraints=constraints)
    )
    initial: AgentState = {
        "user_query": user_query,
        "retrieval_query": retrieval_query,
        "chat_history": history,
        "multimodal_constraints": constraints.to_dict(),
        "use_graph": use_graph,
        "trajectory": [],
        "retrieval_results": [],
        "graph_paths": [],
        "cross_validation_notes": [],
        "citations": [],
        "confidence_levels": [],
        "hits": [],
        "sub_tasks": [],
    }
    return get_graph().invoke(initial)
