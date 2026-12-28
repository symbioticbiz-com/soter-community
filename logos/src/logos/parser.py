from typing import List
from lark import indenter

grammar: str = r"""
    start: [header] statement*
    statement: alias_def | element_def | include_def | _NL
    header: KW_SOTER KW_V1 _NL

    alias_def: (NAME | IDENTIFIER | UUID_STRING | QUOTED_STRING) KW_AS IDENTIFIER _NL
    include_def: KW_INCLUDE QUOTED_STRING _NL
    element_def: KW_ELEMENT [element_head] [_COLON] (block | _NL)

    element_head: element_id [LPAR RPAR] | LPAR RPAR
    element_id: IDENTIFIER | UUID_STRING | LIBERAL_ID

    block: _NL _INDENT (indent_item)* _DEDENT
    indent_item: attr_def | element_def | list_item | alias_def | include_def | _NL

    attr_def: (NAME | ATTR_NAME | INFORM_NAME) _COLON [VALUE] _NL [list_block]
    list_block: _INDENT list_item+ _DEDENT
    list_item: DASH [VALUE] _NL

    KW_SOTER.2: /soter(?![a-zA-Z0-9_])/
    KW_V1.2: /v1(?![a-zA-Z0-9_])/
    KW_ELEMENT.2: /element(?![a-zA-Z0-9_])/
    KW_INCLUDE.2: /include(?![a-zA-Z0-9_])/
    KW_ALIAS.2: /alias(?![a-zA-Z0-9_])/
    KW_AS.2: /as(?![a-zA-Z0-9_])/

    IDENTIFIER.2: /[A-Z][a-zA-Z0-9]*/
    UUID_STRING.3: /(u-)?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/
    LIBERAL_ID.1: /[a-zA-Z0-9.\-_]+/
    _COLON: ":"
    DASH: "-"
    NAME.1: /[a-z][a-zA-Z0-9_]*/
    ATTR_NAME.2: /[a-z][a-zA-Z0-9]*@[a-z]{2,3}/
    INFORM_NAME.2: /inform\s*\([a-z][a-zA-Z0-9]*\)/
    VALUE: /"([^"]|\\")*"|'([^']|\\')*'|[^#\n\r]+/
    LPAR: "("
    RPAR: ")"

    MULTI_COMMENT: /'''[\s\S]*?'''/
    COMMENT: /#[^\n]*/
    QUOTED_STRING: /"[^"]*"|'[^']*'/
    %ignore MULTI_COMMENT
    %ignore COMMENT
    %import common.WS_INLINE
    %declare _INDENT _DEDENT
    _NL: /(\r?\n[\t ]*)+/
    %ignore WS_INLINE
"""

class LogosIndenter(indenter.Indenter):
    NL_type: str = '_NL'
    OPEN_PAREN_types: List[str] = []
    CLOSE_PAREN_types: List[str] = []
    INDENT_type: str = '_INDENT'
    DEDENT_type: str = '_DEDENT'
    tab_len: int = 4
