"""
Multilayer weighted graph builder for CRATOR-TG.

Node types: channel, url, onion, wallet, forward_ref
Edge types: mention, forward, shares_url, posts_onion, shares_wallet
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional


class GraphBuilder:
    def __init__(self):
        self.nodes: Dict[str, dict] = {}
        self.edges: Dict[tuple, dict] = {}  # (src, dst, etype) -> edge attrs
        self._index = 0

    def _now(self) -> int:
        return int(time.time())

    def add_node(
        self,
        node_id: str,
        node_type: str,
        depth: int = 0,
        is_seed: bool = False,
        **attrs: Any,
    ) -> str:
        if node_id in self.nodes:
            node = self.nodes[node_id]
            node["last_seen"] = self._now()
            node["depth"] = min(node.get("depth", depth), depth)
            for k, v in attrs.items():
                if v is not None:
                    node[k] = v
            return node_id

        self.nodes[node_id] = {
            "id": node_id,
            "index": self._index,
            "type": node_type,
            "depth": depth,
            "is_seed": is_seed,
            "first_seen": self._now(),
            "last_seen": self._now(),
            **{k: v for k, v in attrs.items() if v is not None},
        }
        self._index += 1
        return node_id

    def add_edge(
        self,
        src: str,
        dst: str,
        edge_type: str,
        timestamp: Optional[int] = None,
        **attrs: Any,
    ) -> None:
        if src not in self.nodes or dst not in self.nodes:
            return
        ts = timestamp or self._now()
        key = (src, dst, edge_type)
        if key in self.edges:
            edge = self.edges[key]
            edge["weight"] = int(edge.get("weight", 1)) + 1
            edge["last_seen"] = ts
        else:
            self.edges[key] = {
                "source": src,
                "target": dst,
                "type": edge_type,
                "weight": 1,
                "first_seen": ts,
                "last_seen": ts,
                **attrs,
            }

    def add_channel_node(
        self,
        username: str,
        depth: int = 0,
        is_seed: bool = False,
        info: Optional[dict] = None,
    ) -> str:
        info = info or {}
        uname = username if username.startswith("@") else f"@{username}"
        node_id = uname.lower()
        self.add_node(
            node_id,
            "channel",
            depth=depth,
            is_seed=is_seed,
            username=uname.lstrip("@"),
            channel_id=info.get("channel_id"),
            title=info.get("title"),
            description=info.get("description"),
            subscribers=info.get("subscribers"),
            is_broadcast=info.get("is_broadcast"),
            is_megagroup=info.get("is_megagroup"),
            is_public=info.get("is_public", True),
        )
        return node_id

    def stats(self) -> dict:
        by_type: Dict[str, int] = {}
        for n in self.nodes.values():
            by_type[n["type"]] = by_type.get(n["type"], 0) + 1
        edge_by_type: Dict[str, int] = {}
        for e in self.edges.values():
            edge_by_type[e["type"]] = edge_by_type.get(e["type"], 0) + 1
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "nodes_by_type": by_type,
            "edges_by_type": edge_by_type,
        }
