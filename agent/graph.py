from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from agent.nodes import TriageNodes
from agent.state import TriageState
from knowledge.ontology import PREFIXES, load_ontology, service_aliases


def default_severities(graph):
    query = PREFIXES + "SELECT ?name ?sev WHERE { ?s rdfs:label ?name ; ex:defaultSeverity ?v . ?v rdfs:label ?sev }"
    return {str(r.name): str(r.sev) for r in graph.query(query)}


def build_graph(tools, llm, checkpointer=None):
    onto = load_ontology()
    nodes = TriageNodes(tools, llm, service_aliases(onto), default_severities(onto))

    g = StateGraph(TriageState)
    g.add_node("classify", nodes.classify)
    g.add_node("ask_for_details", nodes.ask_for_details)
    g.add_node("retrieve_context", nodes.retrieve_context)
    g.add_node("plan", nodes.plan)
    g.add_node("human_approval", nodes.human_approval)
    g.add_node("execute", nodes.execute)
    g.add_node("summarize", nodes.summarize)

    g.add_edge(START, "classify")
    g.add_conditional_edges("classify", nodes.after_classify,
                            {"retrieve_context": "retrieve_context", "ask_for_details": "ask_for_details"})
    g.add_edge("ask_for_details", END)
    g.add_conditional_edges("retrieve_context", nodes.after_retrieve,
                            {"retrieve_context": "retrieve_context", "plan": "plan"})
    g.add_edge("plan", "human_approval")
    g.add_conditional_edges("human_approval", nodes.after_approval,
                            {"execute": "execute", "summarize": "summarize"})
    g.add_edge("execute", "summarize")
    g.add_edge("summarize", END)

    return g.compile(checkpointer=checkpointer or MemorySaver())
