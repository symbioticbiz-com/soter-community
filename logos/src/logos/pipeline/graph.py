import networkx as nx
from typing import Dict, List
from logos.config import _
from logos.exceptions import SemanticError
from .context import PipelineContext

class LogosGraphBuilder:
    def __init__(self, context: PipelineContext, logger):
        self.context = context
        self.logger = logger

    def build_graphs(self):

        # 1. Resolver for names and aliases
        resolver = {}
        for ident, data in self.context.symbol_table.items():
            resolver[ident] = ident
            biz_name = data["attrs"].get("name")
            if biz_name:
                resolver[biz_name] = ident

        for alias_name, target_ident in self.context.aliases.items():
            actual_id = resolver.get(target_ident, target_ident)
            resolver[alias_name] = actual_id

        # 2. Build G (Semantic Graph)
        self.context.G = nx.DiGraph()
        for name, data in self.context.symbol_table.items():
            self.context.G.add_node(name, **data)

        for rel in self.context.relationships:
            src = resolver.get(rel["u"], rel["u"])
            dest = resolver.get(rel["v"], rel["v"])
            if src not in self.context.symbol_table:
                raise SemanticError(_("rel_src_missing", name=rel["u"]))
            if dest not in self.context.symbol_table:
                raise SemanticError(_("rel_dest_missing", name=rel["v"]))
            edge_attrs = rel["attrs"].copy()
            el_type = edge_attrs.pop("type", None)
            if el_type:
                edge_attrs["element_type"] = el_type
            self.context.G.add_edge(src, dest, type=rel["type"], **edge_attrs)

        for name, data in self.context.symbol_table.items():
            attrs = data.get("attrs", {})
            semantic_class = str(attrs.get("class") or attrs.get("type", "")).lower()
            if semantic_class in ["action", "activity"]:
                for attr_key in ["in", "from"]:
                    val = attrs.get(attr_key)
                    if val:
                        # Handle both single string and list of strings
                        vals = val if isinstance(val, list) else [val]
                        for v in vals:
                            if str(v).lower() not in ["none", "brak", "[]"]:
                                self._add_semantic_edge(G=self.context.G, resolver=resolver,
                                                        source_name=v, target_name=name, attr_key=attr_key)

                for attr_key in ["out", "to"]:
                    val = attrs.get(attr_key)
                    if val:
                        vals = val if isinstance(val, list) else [val]
                        for v in vals:
                            if str(v).lower() not in ["none", "brak", "[]"]:
                                self._add_semantic_edge(G=self.context.G, resolver=resolver,
                                                        source_name=name, target_name=v, attr_key=attr_key)

        # 3. Build H (Hierarchy Graph)
        self.context.H = nx.DiGraph()
        for name, data in self.context.symbol_table.items():
            parent_raw = data["attrs"].get("parent") or data.get("parent_id")
            if parent_raw:
                parent = resolver.get(parent_raw, parent_raw)
                if parent in self.context.symbol_table:
                    self.context.H.add_edge(parent, name)

        try:
            nx.find_cycle(self.context.H, orientation="original")
            raise SemanticError(_("cycle_detected", cycle="found"))
        except nx.NetworkXNoCycle:
            pass

        self._prune_unreachable_nodes(resolver)

    def _prune_unreachable_nodes(self, resolver):
        """
        Pruning: odcinanie wiszących/niezwiązanych modeli.
        Zaczynamy od węzłów zdefiniowanych w entry_file i przemierzamy graf.
        Węzły, do których nie można dotrzeć powiązaniami z głównego pliku, są usuwane.
        """
        import os

        # Węzły z pliku wejściowego oraz wszystkie elementy z plików dołączonych jako korzenie
        roots = set()
        for name, src_path in self.context.element_sources.items():
            # Traktujemy wszystkie załadowane elementy jako potencjalne korzenie dla analizy reachability,
            # aby uniknąć usuwania modeli dołączonych przez include/source.
            if name in self.context.symbol_table:
                roots.add(name)

        # Zbuduj graf nieskierowany do analizy osiągalności ze wszystkich krawędzi G, H i relacji
        reach_graph = nx.Graph()
        reach_graph.add_nodes_from(self.context.symbol_table.keys())

        # Krawędzie z H (hierarchia)
        reach_graph.add_edges_from(self.context.H.edges())
        # Krawędzie z G (semantyka, w tym wejścia/wyjścia)
        reach_graph.add_edges_from(self.context.G.edges())

        # Pre-calculate absolute path mapping to avoid O(N^2) comparison in the loop below
        path_to_nodes: Dict[str, List[str]] = {}
        for name, src_path in self.context.element_sources.items():
            if name in self.context.symbol_table:
                abs_src = os.path.abspath(src_path)
                if abs_src not in path_to_nodes:
                    path_to_nodes[abs_src] = []
                path_to_nodes[abs_src].append(name)

        # Inne twarde referencje (np. origin, focus, source)
        for name, data in self.context.symbol_table.items():
            for ref_key in ["origin", "focus", "trigger", "actor", "source", "parent"]:
                ref_val = data["attrs"].get(ref_key)
                if ref_val:
                    vals = ref_val if isinstance(ref_val, list) else [ref_val]
                    for v in vals:
                        # source: może być ścieżką do pliku – pomijamy
                        if str(v).endswith(".model") or str(v).endswith(".view"):
                            # Zamiast tego: wszystkie elementy z tego pliku łączymy z węzłem name
                            inc_file = str(v).strip()
                            src_node_path = self.context.element_sources.get(name)
                            if src_node_path:
                                base_dir = os.path.dirname(src_node_path)
                                resolved_file = os.path.abspath(
                                    os.path.join(base_dir, inc_file)
                                )
                                # Optimization: Use pre-calculated map
                                for other_name in path_to_nodes.get(resolved_file, []):
                                    reach_graph.add_edge(name, other_name)
                            continue
                        pure_v = str(v).split('[')[0].strip()
                        resolved_v = resolver.get(pure_v, pure_v)
                        if resolved_v in self.context.symbol_table:
                            reach_graph.add_edge(name, resolved_v)

        # Przeszukiwanie grafu: co jest dostępne z Roots?
        reachable_nodes = set()
        for r in roots:
            if r in reach_graph:
                reachable_nodes.update(nx.node_connected_component(reach_graph, r))

        # Odśmiecanie - Pruning nieużywanych węzłów
        to_remove = set(self.context.symbol_table.keys()) - reachable_nodes

        if to_remove:
            self.logger.debug(f"{self.logger.OKCYAN}Pruning: usunięto {len(to_remove)} niepowiązanych/wiszących elementów.{self.logger.ENDC}")
            for node in to_remove:
                del self.context.symbol_table[node]
                if node in self.context.G:
                    self.context.G.remove_node(node)
                if node in self.context.H:
                    self.context.H.remove_node(node)

            # Update symbol table references
            self.context.views = [v for v in self.context.views if v not in to_remove]
            self.context.relationships = [r for r in self.context.relationships if r.get("id") not in to_remove]

    def _add_semantic_edge(self, G, resolver, source_name, target_name, attr_key):
        pure_val = str(source_name).split('[')[0].strip()
        resolved_v = resolver.get(pure_val)
        if resolved_v and resolved_v in self.context.symbol_table:
             G.add_edge(resolved_v, target_name, type=attr_key, label=source_name)

        # Also resolve target if it was passed as name (though in our code we pass 'name' which is the identifier)
        # But for 'out' and 'to', source_name is 'name' (identifier) and target_name is 'v' (possibly label/name/id)
        if attr_key in ["out", "to"]:
             pure_target = str(target_name).split('[')[0].strip()
             resolved_target = resolver.get(pure_target)
             if resolved_target and resolved_target in self.context.symbol_table:
                  G.add_edge(source_name, resolved_target, type=attr_key, label=target_name)
