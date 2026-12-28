import os
import subprocess
from typing import Any, Optional, Union, List, Dict

def node_to_str(node: Any) -> Optional[str]:
    if node is None:
        return None
    if hasattr(node, 'children') and node.children:
        return node_to_str(node.children[0])
    return str(node)

def parse_logos_value(val_str: str) -> Union[str, List[str], Dict[str, Union[str, bool]]]:
    val_str = val_str.strip()
    if val_str.startswith('[') and val_str.endswith(']'):
        content = val_str[1:-1].strip()
        if not content:
            return []
        parts = [p.strip() for p in content.split(',')]
        if any('=' in p for p in parts):
            d: Dict[str, Union[str, bool]] = {}
            for p in parts:
                if '=' in p:
                    k, v = p.split('=', 1)
                    d[k.strip()] = v.strip()
                else:
                    d[p] = True
            return d
        return parts
    return val_str

def get_git_commit_hash(cwd: Optional[str] = None) -> Optional[str]:
    try:
        res = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'],
                             capture_output=True, text=True, check=True, cwd=cwd)
        return res.stdout.strip()
    except Exception:
        try:
            compiler_dir = os.path.dirname(__file__)
            res = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'],
                                 capture_output=True, text=True, check=True, cwd=compiler_dir)
            return res.stdout.strip()
        except Exception:
            return None
