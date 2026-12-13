"""Export graph to CSV / JSON / GEXF / GraphML."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Optional

from graph.graph_builder import GraphBuilder

logger = logging.getLogger("CRATOR-TG")


class GraphExporter:
    def __init__(self, builder: GraphBuilder, out_dir: str | Path, flags: Optional[dict] = None):
        self.builder = builder
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.flags = flags or {"csv": True, "json": True, "gexf": True, "graphml": True}

    def export_all(self) -> dict:
        paths = {}
        if self.flags.get("csv", True):
            paths["nodes_csv"] = str(self._export_csv_nodes())
            paths["edges_csv"] = str(self._export_csv_edges())
        if self.flags.get("json", True):
            paths["json"] = str(self._export_json())
        if self.flags.get("gexf", True) or self.flags.get("graphml", True):
            try:
                import networkx as nx  # noqa: F401
            except ImportError:
                logger.warning("networkx not installed — skip GEXF/GraphML")
                return paths
            g = self._to_networkx()
            if self.flags.get("gexf", True):
                paths["gexf"] = str(self._export_gexf(g))
            if self.flags.get("graphml", True):
                paths["graphml"] = str(self._export_graphml(g))
        return paths

    def _export_csv_nodes(self) -> Path:
        path = self.out_dir / "nodes.csv"
        rows = list(self.builder.nodes.values())
        fieldnames = [
            "id", "index", "type", "depth", "is_seed", "username", "channel_id",
            "title", "description", "subscribers", "first_seen", "last_seen",
        ]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        return path

    def _export_csv_edges(self) -> Path:
        path = self.out_dir / "edges.csv"
        fieldnames = ["source", "target", "type", "weight", "first_seen", "last_seen"]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for edge in self.builder.edges.values():
                writer.writerow(edge)
        return path

    def _export_json(self) -> Path:
        path = self.out_dir / "graph.json"
        payload = {
            "nodes": list(self.builder.nodes.values()),
            "edges": list(self.builder.edges.values()),
            "stats": self.builder.stats(),
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2, default=str)
        return path

    def _to_networkx(self):
        import networkx as nx

        g = nx.DiGraph()
        for nid, attrs in self.builder.nodes.items():
            clean = {k: ("" if v is None else v) for k, v in attrs.items()}
            g.add_node(nid, **clean)
        for edge in self.builder.edges.values():
            g.add_edge(
                edge["source"],
                edge["target"],
                type=edge.get("type", ""),
                weight=edge.get("weight", 1),
                first_seen=edge.get("first_seen", ""),
                last_seen=edge.get("last_seen", ""),
            )
        return g

    def _export_gexf(self, g) -> Path:
        import networkx as nx

        path = self.out_dir / "graph.gexf"
        nx.write_gexf(g, path)
        return path

    def _export_graphml(self, g) -> Path:
        import networkx as nx

        path = self.out_dir / "graph.graphml"
        nx.write_graphml(g, path)
        return path
