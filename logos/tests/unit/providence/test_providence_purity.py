"""Domain purity test suite for Providence bounded context.

Executes via clean Python subprocess to verify that importing logos.providence
brings ZERO Django, ORM, FastAPI, httpx, or requests web framework modules.
"""

import subprocess
import sys


def test_providence_domain_and_application_import_purity():
    """Verify Providence domain/application imports contain zero framework dependencies."""
    code = """
import sys
import logos.providence as providence

prohibited = ["django", "fastapi", "httpx", "requests"]
loaded = list(sys.modules.keys())

found = [p for p in prohibited if any(m == p or m.startswith(p + ".") for m in loaded)]
if found:
    print(f"PROHIBITED_IMPORTS_FOUND: {found}")
    sys.exit(1)

print("PURITY_OK")
"""
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=str(__file__).rsplit("/tests/", 1)[0],
    )
    assert res.returncode == 0, f"Providence purity test failed: {res.stderr or res.stdout}"
    assert "PURITY_OK" in res.stdout
