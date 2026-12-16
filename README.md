<p align="center"><img src="docs/assets/banner.png" alt="graphql-lisfy: Parse GraphQL into Lisp-style S-expressions for easy analysis in Python" width="880"></p>

<p align="center"><strong>Parse GraphQL into Lisp-style S-expressions for easy analysis in Python</strong></p>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/github/license/conao3/python-graphql-lisfy" alt="License"></a> <a href="https://github.com/conao3/python-graphql-lisfy/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-graphql-lisfy?style=flat" alt="GitHub stars"></a></p>

<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#features">Features</a> | <a href="#license">License</a></p>

<h1>graphql-lisfy</h1>

A Python reader for GraphQL type references, values, and operation documents.
It exposes structured Pydantic models for programmatic analysis. The legacy
`lisfy()` method and type REPL display model text, not a standalone Lisp serializer.

## Installation

```bash
pip install graphql-lisfy
```

Or add the dependency with `poetry add graphql-lisfy`.

## Usage

### Interactive type REPL

Run `graphql-lisfy` (or `python -m graphql_lisfy`) and enter one type reference
per line. A malformed type prints an error without ending the session.

```text
graphql-lisfy> String!
type_='String' is_list=False is_non_null=True
```

### Library

```python
from graphql_lisfy import parse_document, parse_type, parse_value

reference = parse_type("[[ID!]!]!")
assert reference.of_type.of_type.is_non_null

value = parse_value('{label: "Featured", flags: [true, false]}')
assert value.value["label"].value == "Featured"

document = parse_document("""
    query Books($limit: Int = 10) {
      recent: books(limit: $limit) { title }
    }
""")
operation = document.value[0]
assert operation.name == "Books"
assert operation.selection_set[0].alias == "recent"
assert operation.selection_set[0].selection_set[0].name == "title"
```

These functions consume the whole input and raise `graphql_lisfy.ReaderError`
for malformed or unsupported syntax. Use `model_dump()` to inspect the data
without discarding nested nodes. Existing callers of `rep.read()` and
`rep.rep()` can keep using them to read a type prefix with the legacy format.

## Features

- Named types and list/non-null modifiers, including nested lists. A named
  type or simple list such as `[ID]!` keeps the original `Type_` model shape.
  When a list's element type has its own modifiers, `ListType.of_type` exposes
  that element's type.
- Constant numbers, quoted strings (including four-digit Unicode escapes),
  block strings, booleans, null, enums, lists, and objects.
- Query, mutation, and subscription documents with aliases, nested fields,
  arguments, variables, default values, and directives. Multiple operations
  and shorthand queries are supported. Fragment syntax and schema definitions
  are not supported, and parsing does not perform schema validation.

## Development

Requires Python 3.11 or later, Pydantic, and more-itertools. After installing
the dependencies, run the tests without a network connection:

```bash
poetry run python -m unittest discover -s tests -v
```

## License

Apache-2.0
