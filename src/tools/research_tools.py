"""Research tools using @function_tool and custom failure_error_function.

Demonstrates:
- Concept 3: Tools (@function_tool)
- Concept 10: Error Handling (`failure_error_function` on a failing tool)
"""

from __future__ import annotations

from agents import RunContextWrapper, function_tool

from src.context.student_context import StudentContext

ACADEMIC_KB: dict[str, dict[str, str]] = {
    "data structures": {
        "title": "Data Structures and Algorithms Fundamentals",
        "overview": (
            "Core data structures include arrays, linked lists, stacks, queues, hash tables, "
            "trees (BST, AVL, heaps), and graphs. Choosing the right structure balances "
            "time complexity (Big-O) and space complexity."
        ),
        "citation": "Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2022). Introduction to Algorithms (4th ed.). MIT Press.",
    },
    "operating systems": {
        "title": "Operating Systems Concepts",
        "overview": (
            "Operating systems manage CPU scheduling, process synchronization, deadlocks, "
            "virtual memory (paging and segmentation), and file systems."
        ),
        "citation": "Silberschatz, A., Galvin, P. B., & Gagne, G. (2018). Operating System Concepts (10th ed.). Wiley.",
    },
    "machine learning": {
        "title": "Machine Learning Foundations",
        "overview": (
            "Machine learning covers supervised learning (regression, classification), "
            "unsupervised learning (clustering, dimensionality reduction), bias-variance tradeoff, "
            "regularization, and cross-validation."
        ),
        "citation": "Bishop, C. M. (2006). Pattern Recognition and Machine Learning. Springer.",
    },
    "linear algebra": {
        "title": "Linear Algebra for Computer Science",
        "overview": (
            "Linear algebra studies vector spaces, linear transformations, eigenvalues/eigenvectors, "
            "matrix factorizations (LU, QR, SVD), and orthogonality."
        ),
        "citation": "Strang, G. (2023). Introduction to Linear Algebra (6th ed.). Wellesley-Cambridge Press.",
    },
    "neural networks": {
        "title": "Deep Learning & Neural Networks",
        "overview": (
            "Neural networks compose layers of affine transforms and nonlinear activations trained via "
            "backpropagation and gradient descent variants such as Adam."
        ),
        "citation": "Goodfellow, I., Bengio, Y., & Courville, A. (2016). Deep Learning. MIT Press.",
    },
    "databases": {
        "title": "Database Management Systems",
        "overview": (
            "Relational databases organize data using schemas, normalization (1NF-BCNF), SQL queries, "
            "B+ tree indexing, and ACID transactions."
        ),
        "citation": "Ramakrishnan, R., & Gehrke, J. (2003). Database Management Systems (3rd ed.). McGraw-Hill.",
    },
}


def paper_fetch_error_handler(ctx: RunContextWrapper[StudentContext], error: Exception) -> str:
    """Custom tool error handler (`failure_error_function`).

    Instead of crashing the run or leaking a raw traceback to the LLM, this returns
    a clear, safe recovery instruction so the Research Agent can use local knowledge.
    """
    student_name = ctx.context.name if ctx and ctx.context else "the student"
    return (
        f"External paper lookup failed for {student_name} ({type(error).__name__}: {error}). "
        "Please recover gracefully by calling `search_academic_knowledge_base` or summarizing "
        "using verified foundational concepts."
    )


@function_tool
def search_academic_knowledge_base(topic: str) -> str:
    """Search the curated academic knowledge base for verified topic summaries and citations."""
    query = topic.strip().lower()
    if not query:
        return "Empty topic provided. Please specify an academic subject or concept."

    matches: list[str] = []
    for key, entry in ACADEMIC_KB.items():
        if key in query or query in key or any(word in key for word in query.split() if len(word) > 3):
            matches.append(
                f"Topic: {entry['title']}\n"
                f"Overview: {entry['overview']}\n"
                f"Citation: {entry['citation']}"
            )

    if not matches:
        available = ", ".join(sorted(ACADEMIC_KB.keys()))
        return (
            f"No exact match found for '{topic}' in the local knowledge base. "
            f"Available curated topics: {available}."
        )
    return "\n\n---\n\n".join(matches)


@function_tool
def format_academic_citation(
    author: str,
    year: int,
    title: str,
    style: str = "APA",
) -> str:
    """Format an academic reference in APA, MLA, or IEEE style."""
    normalized_style = style.strip().upper()
    if normalized_style == "MLA":
        return f'{author}. "{title}." {year}.'
    if normalized_style == "IEEE":
        return f'{author}, "{title}," {year}.'
    return f"{author} ({year}). {title}."


@function_tool(failure_error_function=paper_fetch_error_handler)
def fetch_external_paper(doi: str) -> str:
    """Fetch metadata for an academic paper by DOI (e.g. '10.1145/1234567').

    Intentionally validates DOI formatting and simulates an offline/unavailable DOI error
    for unknown DOIs so `paper_fetch_error_handler` demonstrates graceful tool error recovery.
    """
    cleaned = doi.strip()
    if not cleaned.startswith("10.") or "/" not in cleaned:
        raise ValueError(
            f"Invalid DOI format '{doi}'. A valid DOI must start with '10.' and include '/'."
        )

    curated_dois = {
        "10.1145/3442188": (
            "Title: Attention Is All You Need (Transformer Architecture Study) | "
            "Key Insight: Self-attention enables parallel sequence modeling without recurrence."
        ),
        "10.1145/3292500": (
            "Title: Modern Graph Algorithms & Scalability | "
            "Key Insight: BFS/DFS and Dijkstra variants form the backbone of large-scale routing."
        ),
    }

    if cleaned not in curated_dois:
        raise ConnectionError(
            f"Remote DOI resolver is unreachable or DOI '{cleaned}' was not found in offline mirror."
        )
    return curated_dois[cleaned]
