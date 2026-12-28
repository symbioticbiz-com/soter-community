"""Canonicalization of Logos fact content (emitter-side).

Logos canonicalization requires the Logos grammar, which is SOTER domain
knowledge. It therefore runs in the emitter before content is submitted to a
fact ledger, allowing the ledger to hash payload bytes exactly as received
while remaining domain-agnostic.

A ledger whose manifest declares "ledger v0.2" stores canonicalized Logos
payloads, so cosmetic edits (whitespace, comments, attribute order, quoting)
do not change fact hashes.
"""
import re
from typing import Optional, Any
from lark import Lark, Tree

from logos.parser import grammar, LogosIndenter
from logos.pipeline.utils import node_to_str

_PARSER_CACHE = None

_FACT_HEAD_RE = re.compile(r"^(\s*)fact(\s+)", flags=re.MULTILINE)


def canonicalize_fact(filepath: Optional[str] = None, text: Optional[str] = None) -> bytes:
    """
    Parses Logos content (from file or string), normalizes its AST (removes
    formatting/comments), sorts attributes alphabetically, and returns a
    deterministic UTF-8 byte string. This guarantees that cosmetic changes to
    a file don't change its hash.

    Raises ValueError when the content is not parseable Logos; the caller
    decides whether to fall back to raw bytes (save-first: testimony is never
    rejected, it just is not canonical).
    """
    global _PARSER_CACHE
    if _PARSER_CACHE is None:
        _PARSER_CACHE = Lark(grammar, parser='lalr', postlex=LogosIndenter(), start='start', propagate_positions=False)

    if text is None:
        if filepath is None:
            raise ValueError("Either filepath or text must be provided to canonicalize_fact")
        with open(filepath, 'r', encoding='utf-8') as f:
            text = f.read()

    if not text.endswith('\n'):
        text += '\n'

    # Fact files may use the `fact <id>` head; the grammar defines `element`.
    # Both heads are semantically equivalent (see parse_fact_content); the
    # canonical form always uses `element`.
    text = _FACT_HEAD_RE.sub(r"\1element\2", text)

    try:
        tree = _PARSER_CACHE.parse(text)
    except Exception as e:
        source = filepath if filepath else "provided text"
        raise ValueError(f"Failed to parse Logos content from {source}: {e}")

    elements = []

    def process_element(node: Any) -> None:
        element_id = ""
        attrs = {}

        id_node = None
        for child in node.children:
            if hasattr(child, 'data') and child.data == 'element_head':
                for grandchild in child.children:
                    if hasattr(grandchild, 'data') and grandchild.data == 'element_id':
                        id_node = grandchild
                        break
                break

        if id_node:
            element_id = (node_to_str(id_node) or "").strip()

        block_node = None
        for child in node.children:
            if hasattr(child, 'data') and child.data == 'block':
                block_node = child
                break

        if block_node:
            for item in block_node.children:
                if not hasattr(item, 'data') or item.data != 'indent_item' or not item.children:
                    continue

                child_item = item.children[0]
                if not hasattr(child_item, 'data') or child_item.data != 'attr_def':
                    continue

                attr = child_item
                key = str(attr.children[0]).strip().lower()
                val_raw = ""

                for c in attr.children:
                    if hasattr(c, 'type') and c.type == 'VALUE':
                        val_raw = str(c).strip()
                        break

                # Strip comments if present
                if '#' in val_raw:
                    if not ((val_raw.startswith('"') and val_raw.endswith('"')) or
                            (val_raw.startswith("'") and val_raw.endswith("'"))):
                        val_raw = val_raw.split('#')[0].strip()

                # Strip quotes for canonicalization
                if (val_raw.startswith('"') and val_raw.endswith('"')) or (val_raw.startswith("'") and val_raw.endswith("'")):
                    val_raw = val_raw[1:-1]

                attrs[key] = val_raw

        elements.append((element_id, attrs))

    for stmt in tree.children:
        if isinstance(stmt, Tree) and stmt.data == 'statement' and stmt.children:
            node = stmt.children[0]
            if isinstance(node, Tree) and node.data == 'element_def':
                process_element(node)

    if not elements:
        raise ValueError(f"No valid SOTER element found in {filepath or 'provided text'}")

    # Sort elements by ID just in case there are multiple (though normally there's 1)
    elements.sort(key=lambda x: x[0])

    canonical_parts = ["soter v1"]
    for eid, attrs in elements:
        canonical_parts.append(f"element {eid}")

        sorted_keys = sorted(attrs.keys())
        for k in sorted_keys:
            if k == 'hash':
                continue
            canonical_parts.append(f"  {k}:{attrs[k]}")

    canonical_string = "\n".join(canonical_parts) + "\n"
    return canonical_string.encode('utf-8')


def canonicalize_or_raw(content: str) -> str:
    """Emitter helper: canonical Logos form when parseable, raw otherwise.

    Save-first: unparseable testimony is still recorded, just not canonical.
    """
    try:
        return canonicalize_fact(text=content).decode('utf-8')
    except ValueError:
        return content
