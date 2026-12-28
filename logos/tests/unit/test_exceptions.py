import pytest
from logos.exceptions import LogosError, SyntacticError, SemanticError

def test_logos_error_inheritance():
    assert issubclass(SyntacticError, LogosError)
    assert issubclass(SemanticError, LogosError)
    assert issubclass(LogosError, Exception)

def test_raise_syntactic_error():
    with pytest.raises(SyntacticError):
        raise SyntacticError("test")

def test_raise_semantic_error():
    with pytest.raises(SemanticError):
        raise SemanticError("test")
