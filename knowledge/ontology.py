import re
from pathlib import Path

from rdflib import Graph, Literal

ONTOLOGY_FILE = Path(__file__).resolve().parent.parent / "data" / "ontology.ttl"

PREFIXES = """
PREFIX ex: <http://example.org/triage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""


def load_ontology(path=ONTOLOGY_FILE):
    graph = Graph()
    graph.parse(str(path), format="turtle")
    return graph


def service_aliases(graph):
    """Return {alias: service_name}. The service name itself counts as an alias."""
    query = PREFIXES + """
        SELECT ?label ?alias WHERE {
            ?s a ex:Service ; rdfs:label ?label .
            OPTIONAL { ?s ex:alias ?alias }
        }"""
    aliases = {}
    for row in graph.query(query):
        label = str(row.label)
        aliases[label] = label
        if row.alias:
            aliases[str(row.alias).lower()] = label
    return aliases


def match_service(text, aliases):
    """Return the service mentioned first in the text, or None."""
    text = text.lower()
    best = None
    for alias, label in aliases.items():
        found = re.search(r"\b" + re.escape(alias) + r"\b", text)
        if found and (best is None or found.start() < best[0]):
            best = (found.start(), label)
    return best[1] if best else None


def service_info(graph, name):
    query = PREFIXES + """
        SELECT ?team ?severity ?escalation WHERE {
            ?s rdfs:label ?name ; ex:ownedBy ?t ; ex:defaultSeverity ?sv .
            ?t rdfs:label ?team .
            ?sv rdfs:label ?severity ; ex:escalation ?escalation .
        }"""
    rows = list(graph.query(query, initBindings={"name": Literal(name)}))
    if not rows:
        return None

    depends_on = """
        SELECT ?other WHERE { ?s rdfs:label ?name ; ex:dependsOn ?d . ?d rdfs:label ?other }"""
    dependents = """
        SELECT ?other WHERE { ?d rdfs:label ?name . ?s ex:dependsOn ?d ; rdfs:label ?other }"""
    binding = {"name": Literal(name)}
    row = rows[0]
    return {
        "service": name,
        "team": str(row.team),
        "default_severity": str(row.severity),
        "escalation": str(row.escalation),
        "depends_on": sorted(str(r.other) for r in graph.query(PREFIXES + depends_on, initBindings=binding)),
        "dependents": sorted(str(r.other) for r in graph.query(PREFIXES + dependents, initBindings=binding)),
    }
