import os
import csv
from pathlib import Path
import networkx as nx
from typing import List, Tuple, Any

from app.core import config
from services.scoring.graph_interface import IGraphProvider


class NetworkXProvider(IGraphProvider):
    """Singleton wrapper around a NetworkX DiGraph that holds the ESCO KG.
    Loads the ESCO v1.2.1 CSV files on first instantiation.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(NetworkXProvider, cls).__new__(cls)
            cls._instance._init_graph()
        return cls._instance

    def _init_graph(self) -> None:
        self.graph: nx.DiGraph = nx.DiGraph()
        dataset_path = getattr(config.settings, "esco_dataset_path", None)
        if not dataset_path:
            raise RuntimeError("ESCO dataset path not configured in settings.yaml")
        loader = ESCOCSVLoader(Path(dataset_path))
        loader.load_into_graph(self.graph)
        # Build a fast name → node_id lookup for skill matching
        self.skill_name_to_id: dict[str, str] = {}
        for node_id, data in self.graph.nodes(data=True):
            if data.get("type") == "skill":
                name = data.get("name", "")
                if name:
                    self.skill_name_to_id[name.lower()] = node_id
                # Also index alt labels
                for alt in data.get("alt_labels", []):
                    if alt:
                        self.skill_name_to_id[alt.lower()] = node_id

    # ---- IGraphProvider methods ----
    def add_node(self, node_id: str, **attrs: Any) -> None:
        self.graph.add_node(node_id, **attrs)

    def add_edge(self, src: str, dst: str, weight: float = 1.0, **attrs: Any) -> None:
        self.graph.add_edge(src, dst, weight=weight, **attrs)

    def shortest_path_length(self, src: str, dst: str) -> float:
        try:
            return nx.dijkstra_path_length(self.graph, src, dst, weight="weight")
        except nx.NetworkXNoPath:
            raise

    def weighted_path(self, src: str, dst: str) -> List[Tuple[str, float]]:
        try:
            path = nx.dijkstra_path(self.graph, src, dst, weight="weight")
            cum_weight = 0.0
            result: List[Tuple[str, float]] = []
            for i, node in enumerate(path):
                if i > 0:
                    edge_data = self.graph.get_edge_data(path[i - 1], node)
                    cum_weight += edge_data.get("weight", 1.0)
                result.append((node, cum_weight))
            return result
        except nx.NetworkXNoPath:
            raise

    def node_exists(self, node_id: str) -> bool:
        return self.graph.has_node(node_id)

    def get_node_attrs(self, node_id: str) -> dict:
        return self.graph.nodes[node_id] if self.graph.has_node(node_id) else {}


class ESCOCSVLoader:
    """Loads the four ESCO v1.2.1 CSV files into a NetworkX DiGraph.

    Actual column names (from v1.2.1):
      skills_en.csv:                    conceptUri, preferredLabel, altLabels, description, skillType
      skillGroups_en.csv:               conceptUri, preferredLabel, altLabels, description, code
      broaderRelationsSkillPillar_en.csv: conceptUri, broaderUri (child→parent hierarchy)
      skillSkillRelations_en.csv:       originalSkillUri, relationType, relatedSkillUri
    """

    def __init__(self, base_path: Path):
        self.base_path = base_path

    def _read_csv(self, filename: str) -> List[dict[str, str]]:
        path = self.base_path / filename
        if not path.is_file():
            raise FileNotFoundError(f"ESCO CSV not found: {path}")
        rows: List[dict[str, str]] = []
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
        return rows

    def load_into_graph(self, graph: nx.DiGraph) -> None:
        # ── Skills ────────────────────────────────────────────────────────────
        skills = self._read_csv("skills_en.csv")
        for row in skills:
            node_id = row.get("conceptUri", "").strip()
            if not node_id:
                continue
            name = row.get("preferredLabel", "").strip()
            alt_raw = row.get("altLabels", "")
            alt_labels = [a.strip() for a in alt_raw.split("\n") if a.strip()]
            graph.add_node(
                node_id,
                type="skill",
                name=name,
                alt_labels=alt_labels,
                description=row.get("description", "").strip(),
                skill_type=row.get("skillType", "").strip(),
            )

        # ── Skill Groups ──────────────────────────────────────────────────────
        groups = self._read_csv("skillGroups_en.csv")
        for row in groups:
            node_id = row.get("conceptUri", "").strip()
            if not node_id:
                continue
            graph.add_node(
                node_id,
                type="group",
                name=row.get("preferredLabel", "").strip(),
                description=row.get("description", "").strip(),
                code=row.get("code", "").strip(),
            )

        # ── Broader Relations (hierarchy: child → parent) ─────────────────────
        broader = self._read_csv("broaderRelationsSkillPillar_en.csv")
        for row in broader:
            child_id  = row.get("conceptUri", "").strip()
            parent_id = row.get("broaderUri", "").strip()
            if child_id and parent_id:
                graph.add_edge(child_id, parent_id, weight=1.0, relation="broader")

        # ── Skill–Skill Relations ─────────────────────────────────────────────
        relations = self._read_csv("skillSkillRelations_en.csv")
        for row in relations:
            src = row.get("originalSkillUri", "").strip()
            dst = row.get("relatedSkillUri", "").strip()
            rel = row.get("relationType", "related").strip()
            if src and dst:
                graph.add_edge(src, dst, weight=1.5, relation=rel)
