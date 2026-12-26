# Stage 2 independent review

Reviewed commit 9da0bf6eee2924b7bf4457c1b12416b43f16ae34.

Reviewed all six Stage 1 files, nine source modules, README, packaging, workflow, action lock and all 20 tests. Verified on CPython 3.14.10 with locked runtime dependencies. All tests passed. Package __all__ lists four names. Direct module imports and signatures in the API snapshot remain protected. External usage is unknown.

No sleeps or cancellation victims found. Both 10-second REPL subprocess limits guard distinct error paths (trailing input and deep model display). Preserve both.

## Audit findings

One survived, one was disproved and six were vetoed for compatibility. Only F1 warrants a parser fix.

### F1 (survived) - Invalid source characters

reader.py:104-127 and subr/reader.py:59-62

GraphQL SourceCharacter requires Unicode scalar values (September 2025 spec, section 2.1). Substituting either U+D800 or U+DFFF for X, parse_value('"X"') raised ReaderError but parse_value('"""X"""') stored X and parse_value('ID#X') returned an enum. parse_type('#X\rID'), parse_document('{a#X\nb}') and a block string in a field argument also succeeded. _read_block_string appends unchecked characters and peek_char skips unchecked comments. The quoted escape test misses both paths. Reject raw surrogates as ReaderError when consumed. Preserve valid supplementary characters, paired quoted escapes, literal backslash-u text in blocks and unconsumed stream suffixes.

### F2 (vetoed) - Keep reader.read

reader.py:295-297

rep.read calls this documented prefix reader. Reading ID extra left extra in the stream. parse_type rejects that suffix. The legacy REP test depends on prefix parsing. An alias loses the separate name, docstring and dynamic lookup of read_type.

### F3 (disproved) - Keep the evaluation step

rep.py:11-12,22-23

The legacy test directly calls rep.eval(None). With unittest.mock.patch.object(rep, "eval", return_value=None), rep.rep("ID") returned None. Bypassing the call changes this behavior. Default identity behavior establishes neither a defect nor a measured gain.

### F4 (vetoed) - Keep recursive_p

subr/reader.py:17-19,37

ensure_char forwards the flag to peek_char. Both are accessible through subr.reader. Verified True positionally (fourth and fifth arguments respectively) and by keyword while skipping a comment before a closing bracket. Removing or renaming an ignored option breaks accepted calls.

### F5 (vetoed) - Keep Value.lisfy(minify=False)

types.py:28-29

rep.print and the CLI call lisfy(). On a parsed ID, lisfy(True) and lisfy(minify=True) both returned str(model). README lines 11-13 describe model text. Removing the inherited option breaks callers. No alternate format is promised.

### F6 (vetoed) - Preserve VariableType identity

types.py:72-75,100-103

VariableDefinition uses Type_ and document tests exercise nested types. For ID, VariableType and Type_ produced identical dumps but unequal instances. The former has schema title VariableType and fails isinstance(instance, Type_). Aliasing or changing inheritance alters observable behavior.

### F7 (vetoed) - Keep reader.PUNCTUATOR

reader.py:12

Parser branches use literals and no test references this constant. Direct module access returned the punctuation string. The API snapshot includes it. Deletion breaks explicit imports without a demonstrated gain.

### F8 (vetoed) - Keep subr.subr.trap

subr/subr.py:5-9

subr/__init__.py explicitly exposes the subr module. No local callers were found. Imported trap returned (1, None) on success and (None, ZeroDivisionError instance) for division by zero. Deletion removes this callable contract.

## Separate performance leads

One survived and one was vetoed. These are outside the eight audit findings. Raw pairs are in disproof.json.

### ci-wins.md (survived) - Use the project interpreter for the test step

In a fresh archive with POETRY_VIRTUALENVS_IN_PROJECT=true and Poetry 2.5.3 installing locked dependencies, poetry run python and .venv/bin/python resolved to the same executable. Timed -m unittest discover -s tests -v with captured output after one warmup per arm, alternating order. All 20 tests passed every run. Median paired ratio 1.732x, median saving 253.26 ms. One pair fell below 1.5x. This measures local invocation only. Keep locked installation and all timeouts. No action reference needs changing.

### 10wh.md (vetoed) - Reject the proposed prefix regex

Replayed the 256 x 2048 comment workload in alternating order and checked model equality. Median paired ratio 31.56x, minimum 17.41x. BOM, commas, CR, inline comments and quoted hashes matched. But for 524800 spaces followed by {a}, tracemalloc started after input creation measured 78316632 peak bytes versus 4000 for the original parse. The regex also consumed a leading comment containing U+D800 before the parser could validate it. The narrow speedup is real. Do not ship this implementation.
