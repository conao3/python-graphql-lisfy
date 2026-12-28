<p align="center"><img src="docs/assets/banner.png" alt="graphql-lisfy: Parse GraphQL into Lisp-style S-expressions for easy analysis in Python" width="880"></p>
<p align="center"><strong>Parse GraphQL into Lisp-style S-expressions for easy analysis in Python</strong></p>
<p align="center"><a href="LICENSE"><img src="https://img.shields.io/github/license/conao3/python-graphql-lisfy" alt="License"></a> <a href="https://github.com/conao3/python-graphql-lisfy/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-graphql-lisfy?style=flat" alt="GitHub stars"></a></p>
<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#features">Features</a> | <a href="#license">License</a></p>

Inspecting GraphQL types, values, and operation documents in Python often requires pulling in a full execution engine. `graphql-lisfy` provides a focused GraphQL reader that parses expressions into structured Pydantic models and includes an interactive type REPL.

## Installation

Clone the repository and install dependencies with Poetry:

```bash
git clone https://github.com/conao3/python-graphql-lisfy.git
cd python-graphql-lisfy
poetry install
```

## Usage

### Python API

Parse GraphQL types, values, or operation documents directly into Pydantic models:

```python
from graphql_lisfy import (
    ReaderError,
    parse_document,
    parse_type,
    parse_value,
)

t = parse_type("[String!]!")
v = parse_value('{name: "alice", scores: [1, 2, 3]}')
doc = parse_document("query GetUser($id: ID!) { user(id: $id) { name } }")

print(t)
print(v)
print(doc)
```

Invalid syntax raises `ReaderError`:

```python
try:
    parse_type("[String!")
except ReaderError as err:
    print(f"Parse failed: {err}")
```

### Type REPL

Launch the interactive type parser REPL with Poetry:

```bash
poetry run graphql-lisfy
```

## Features

- `parse_type`: parses named types, list types, and non-null modifiers into Pydantic models.
- `parse_value`: parses GraphQL literals including integers, floats, strings, booleans, nulls, enums, lists, and input objects.
- `parse_document`: parses GraphQL operation documents (queries, mutations, subscriptions) and selection sets.
- `ReaderError`: structured exception for syntax errors during reading.
- Current scope covers types, values, and operation documents; fragments and SDL schema definitions are unsupported.

## License

Licensed under the [Apache-2.0 License](LICENSE). Copyright (c) conao3.
