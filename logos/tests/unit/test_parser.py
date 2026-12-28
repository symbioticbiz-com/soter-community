import pytest
from lark import Lark
from logos.parser import grammar, LogosIndenter

@pytest.fixture
def parser():
    return Lark(grammar, parser='lalr', postlex=LogosIndenter())

def test_parse_basic_header(parser):
    content = "soter v1\n"
    tree = parser.parse(content)
    assert tree.data == 'start'
    assert tree.children[0].data == 'header'

def test_parse_element(parser):
    content = """soter v1
element User:
    type: person
    name: Roman
"""
    tree = parser.parse(content)
    # Check if element_def is present
    element_defs = [c for c in tree.find_data('element_def')]
    assert len(element_defs) == 1

def test_parse_uuid(parser):
    content = """soter v1
element 550e8400-e29b-41d4-a716-446655440000:
    label: Test
"""
    tree = parser.parse(content)
    uuids = [c for c in tree.find_data('element_id')]
    assert len(uuids) == 1

def test_invalid_header(parser):
    content = "invalid v1\n"
    with pytest.raises(Exception):
        parser.parse(content)

def test_parse_bare_parentheses_element(parser):
    content = """soter v1
element ()
    type: Object
"""
    tree = parser.parse(content)
    element_defs = [c for c in tree.find_data('element_def')]
    assert len(element_defs) == 1
