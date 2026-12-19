from knowledge.chunking import fixed_chunks, recursive_chunks, semantic_chunks
from knowledge.ontology import load_ontology, match_service, service_aliases, service_info
from knowledge.store import RunbookStore

TEXT = "# Title\n\n## Steps\n1. Check the logs.\n2. Restart the pod.\n\n## Escalation\nCall the owner. " * 6


def test_fixed_chunks_respect_size():
    chunks = fixed_chunks(TEXT, size=100, overlap=20)
    assert all(len(c) <= 100 for c in chunks)
    assert len(chunks) > 3


def test_recursive_chunks_respect_size_and_keep_text():
    chunks = recursive_chunks(TEXT, size=150)
    assert all(len(c) <= 150 for c in chunks)
    assert "Restart the pod." in " ".join(chunks)


def test_semantic_chunks_not_empty():
    chunks = semantic_chunks(TEXT)
    assert chunks and all(c.strip() for c in chunks)


def test_ontology_dependencies():
    info = service_info(load_ontology(), "checkout-web")
    assert info["team"] == "commerce-team"
    assert "payment-api" in info["depends_on"]


def test_ontology_dependents():
    info = service_info(load_ontology(), "auth-service")
    assert "payment-api" in info["dependents"]


def test_unknown_service():
    assert service_info(load_ontology(), "nope") is None


def test_alias_matching_picks_first_mention():
    aliases = service_aliases(load_ontology())
    assert match_service("payments are slow because inventory is down", aliases) == "payment-api"
    assert match_service("nothing to see here", aliases) is None


def test_runbook_search_finds_build_runbook():
    results = RunbookStore().search("the build failed with a compile error", top_k=3)
    assert results[0]["source"] == "build-failures.md"
    assert results[0]["steps"]
