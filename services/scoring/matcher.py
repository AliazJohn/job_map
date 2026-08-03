from typing import List, Dict
import math
import networkx as nx
from services.scoring.graph_interface import IGraphProvider
from services.scoring.networkx_provider import NetworkXProvider
from services.ingestion import store as ingestion_store


class ScoringEngine:
    """Compute candidate scores for a given Job ID using a composite metric:

    score = w_overlap * skill_overlap_score + w_distance * path_score

    - skill_overlap_score: Jaccard-style ratio of shared ESCO skills (0–1)
    - path_score:          exp(-0.5 * avg_shortest_path) across shared skills (0–1)

    This means candidates sharing MORE skills with the job rank higher, and
    among equal skill counts, the one closer in the graph ranks higher.
    """

    WEIGHT_OVERLAP  = 0.65   # How much shared skill count matters
    WEIGHT_DISTANCE = 0.35   # How much graph proximity matters

    def __init__(self, graph: IGraphProvider = None):
        self.graph = graph or NetworkXProvider()

    # ── Internal helpers ──────────────────────────────────────────

    def _job_skill_ids(self, job_id: str) -> set[str]:
        """Return the set of ESCO skill node IDs directly connected to this job."""
        return {
            nbr for nbr in self.graph.graph.successors(job_id)
            if self.graph.graph.nodes[nbr].get("type") == "skill"
        }

    def _resume_skill_ids(self, resume_id: str) -> set[str]:
        """Return the set of ESCO skill node IDs directly connected to this resume."""
        return {
            nbr for nbr in self.graph.graph.successors(resume_id)
            if self.graph.graph.nodes[nbr].get("type") == "skill"
        }

    def _candidate_name(self, resume_id: str) -> str:
        """Best human-readable name for a resume node."""
        # 1. Graph node attribute set during ingestion
        attrs = self.graph.get_node_attrs(resume_id)
        name = attrs.get("candidate_name", "")
        if name:
            return name
        # 2. Fall back to the ingestion store (filename)
        status = ingestion_store.get_resume_status(resume_id)
        if status and status.get("mappings"):
            return ""   # not stored there, handled below
        return resume_id[:12] + "…"

    # ── Public API ────────────────────────────────────────────────

    def score_job(self, job_id: str) -> List[Dict]:
        if not self.graph.node_exists(job_id):
            raise ValueError(f"Job node {job_id} not found in graph")

        job_skills = self._job_skill_ids(job_id)
        ug = self.graph.graph.to_undirected()   # used for path queries

        resume_nodes = [
            (n, data) for n, data in self.graph.graph.nodes(data=True)
            if data.get("type") == "resume"
        ]

        results: List[Dict] = []
        for resume_id, resume_attrs in resume_nodes:
            resume_skills = self._resume_skill_ids(resume_id)

            # ── Shared skill overlap ──────────────────────────────
            shared = job_skills & resume_skills
            union  = job_skills | resume_skills
            overlap_score = len(shared) / max(len(union), 1)

            # ── Graph proximity via shared skills ─────────────────
            distances = []
            for skill_id in shared:
                try:
                    d = nx.shortest_path_length(ug, source=job_id, target=skill_id, weight="weight")
                    distances.append(d)
                except nx.NetworkXNoPath:
                    pass
            if distances:
                avg_dist = sum(distances) / len(distances)
                path_score = math.exp(-0.5 * avg_dist)
                min_dist = min(distances)
            else:
                # No shared skills — try any connection
                try:
                    min_dist = nx.shortest_path_length(ug, source=job_id, target=resume_id, weight="weight")
                    path_score = math.exp(-0.5 * min_dist) * 0.3   # heavy penalty
                    avg_dist = min_dist
                except nx.NetworkXNoPath:
                    min_dist = None
                    avg_dist = None
                    path_score = 0.0

            # ── Composite score ───────────────────────────────────
            composite = (
                self.WEIGHT_OVERLAP  * overlap_score +
                self.WEIGHT_DISTANCE * path_score
            )

            # ── Candidate display name ────────────────────────────
            candidate_name = resume_attrs.get("candidate_name", "") or resume_id[:12] + "…"

            results.append({
                "resume_id":       resume_id,
                "candidate_name":  candidate_name,
                "similarity":      round(composite, 4),
                "shared_skills":   len(shared),
                "job_skills":      len(job_skills),
                "resume_skills":   len(resume_skills),
                "overlap_score":   round(overlap_score, 4),
                "path_score":      round(path_score, 4),
                "distance":        round(avg_dist, 2) if avg_dist is not None else None,
                "shared_skill_names": [
                    self.graph.get_node_attrs(s).get("name", s) for s in sorted(shared)[:10]
                ],
            })

        # Sort by composite score descending
        results.sort(key=lambda x: x["similarity"], reverse=True)
        for idx, r in enumerate(results, start=1):
            r["rank"] = idx
        return results

    def explain_match(self, job_id: str, resume_id: str) -> dict:
        """Return a structured, human-readable explanation of the match."""
        if not (self.graph.node_exists(job_id) and self.graph.node_exists(resume_id)):
            return {"error": "Job or resume node not found."}

        job_skills    = self._job_skill_ids(job_id)
        resume_skills = self._resume_skill_ids(resume_id)
        shared        = job_skills & resume_skills

        shared_details = []
        for sid in sorted(shared):
            attrs = self.graph.get_node_attrs(sid)
            shared_details.append({
                "esco_id":   sid,
                "skill_name": attrs.get("name", sid),
                "skill_type": attrs.get("skill_type", ""),
            })

        job_only    = [self.graph.get_node_attrs(s).get("name", s) for s in job_skills - resume_skills]
        resume_only = [self.graph.get_node_attrs(s).get("name", s) for s in resume_skills - job_skills]

        ug = self.graph.graph.to_undirected()
        path_text = ""
        try:
            path = nx.shortest_path(ug, source=job_id, target=resume_id, weight="weight")
            steps = []
            cumulative = 0.0
            for i in range(1, len(path)):
                src, dst = path[i - 1], path[i]
                edge = self.graph.graph.get_edge_data(src, dst) or self.graph.graph.get_edge_data(dst, src) or {}
                w = edge.get("weight", 1.0)
                cumulative += w
                node_attrs = self.graph.graph.nodes[dst]
                node_type  = node_attrs.get("type", "?")
                label      = node_attrs.get("name", dst)
                steps.append(f"→ [{node_type}] {label}  (edge +{w:.1f}, total {cumulative:.1f})")
            path_text = "  ".join(steps)
        except nx.NetworkXNoPath:
            path_text = "No direct graph path found."

        return {
            "job_id":            job_id,
            "resume_id":         resume_id,
            "candidate_name":    self.graph.get_node_attrs(resume_id).get("candidate_name", ""),
            "shared_skills":     shared_details,
            "skills_gap":        job_only[:15],        # job needs but resume lacks
            "resume_extras":     resume_only[:10],     # resume has but job doesn't require
            "graph_path":        path_text,
            "match_score":       round(
                self.WEIGHT_OVERLAP  * (len(shared) / max(len(job_skills | resume_skills), 1)) +
                self.WEIGHT_DISTANCE * (math.exp(-0.5 * 2.0) if shared else 0),
                4,
            ),
        }
