from typing import Protocol, List, Tuple, Any
import networkx as nx

class IGraphProvider(Protocol):
    """Abstract graph backend used by ingestion and scoring modules."""

    def add_node(self, node_id: str, **attrs: Any) -> None:
        """Add a node with optional attributes."""

    def add_edge(self, src: str, dst: str, weight: float = 1.0, **attrs: Any) -> None:
        """Add a directed edge with a weight (default 1)."""

    def shortest_path_length(self, src: str, dst: str) -> float:
        """Return the weighted shortest‑path distance from src to dst.
        Raises ``nx.NetworkXNoPath`` if none exists.
        """

    def weighted_path(self, src: str, dst: str) -> List[Tuple[str, float]]:
        """Return the sequence of (node_id, cumulative_weight) along the shortest path.
        Useful for explanation generation.
        """

    def node_exists(self, node_id: str) -> bool:
        """Check if a node is present in the graph."""

    def get_node_attrs(self, node_id: str) -> dict:
        """Return the attribute dictionary for a node (empty if missing)."""
