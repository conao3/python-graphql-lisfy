# Stage 1 audit

All 9 Python source files and tests/test_graphql_lisfy.py (20 tests). Source locations are relative to src/graphql_lisfy/. Findings require independent review before edits.

No unfailable tests, comments that merely restate code, or fixed sleeps found. Both subprocess timeouts bound real REPL checks. The two REPL tests cover different error paths.

## F1 - bug

`reader.py:104-127 and subr/reader.py:59-62`

An isolated surrogate is outside the GraphQL source character set. With Python string literals, parse_value('"""\ud800"""') returns a String containing the surrogate and parse_value('ID#\ud800') returns an Enum. The quoted form raises ReaderError at reader.py:148-151. Check all three paths for consistent rejection.

## F2 - wrapper

`reader.py:295-297`

read forwards unchanged to read_type. rep.read uses this prefix reader. Preserve prefix semantics and check external imports before considering an alias.

## F3 - wrapper

`rep.py:11-12,22-23`

eval returns its input unchanged inside rep. The public helper has an explicit None test at tests/test_graphql_lisfy.py:26. Only the internal call is redundant for ordinary use.

## F4 - unused option

`subr/reader.py:17-19,37`

ensure_char forwards recursive_p to peek_char, which never reads it. Check keyword and positional compatibility.

## F5 - unused option

`types.py:28-29`

Value.lisfy ignores minify and always returns str(self). The README documents model text. No distinct minification contract is established.

## F6 - duplicate model

`types.py:72-75,100-103`

VariableType repeats all Type_ fields and defaults. VariableDefinition uses Type_ at line 95. No internal VariableType consumers. Distinct class identity may matter externally.

## F7 - unused declaration

`reader.py:12`

PUNCTUATOR has no consumers in source or tests. Parser branches match literals directly.

## F8 - unused helper

`subr/subr.py:5-9`

trap has no callers in source or tests. The submodule is re-exported from subr/__init__.py, so external use remains possible.
