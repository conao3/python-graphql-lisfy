from __future__ import annotations

import enum

import pydantic

## Exceptions

class LisfyError(Exception):
    pass


class ReaderError(LisfyError):
    pass


## Enums

class OperationTypeEnum(enum.Enum):
    QUERY = enum.auto()
    MUTATION = enum.auto()
    SUBSCRIPTION = enum.auto()


## Values

class Value(pydantic.BaseModel):
    def lisfy(self, minify: bool = False) -> str:
        return str(self)


class Atom(Value):
    pass


class Int(Atom):
    value: int


class Float(Atom):
    value: float


class String(Atom):
    value: str


class Boolean(Atom):
    value: bool


class Null(Atom):
    pass


class Enum(Atom):
    value: str


class List(Atom):
    value: list[pydantic.SerializeAsAny[Atom]]


class Object(Atom):
    value: dict[str, pydantic.SerializeAsAny[Atom]]


class VariableReference(Atom):
    name: str


class Type_(Value):
    type_: str
    is_list: bool = False
    is_non_null: bool = False


class ListType(Type_):
    """A list type whose element type cannot be represented by a plain name."""

    is_list: bool = True
    of_type: pydantic.SerializeAsAny[Type_]


ArgumentValue = pydantic.SerializeAsAny[Atom] | str


class Directive(Value):
    name: str | None = None
    arguments: dict[str, ArgumentValue] | None = None


class VariableDefinition(Value):
    name: str
    type_: pydantic.SerializeAsAny[Type_]
    default: pydantic.SerializeAsAny[Value] | None = None
    directives: list[Directive] = pydantic.Field(default_factory=list)


class VariableType(Value):
    type_: str
    is_list: bool = False
    is_non_null: bool = False


class Selection(Value):
    pass


class Field(Selection):
    alias: str | None
    name: str
    arguments: dict[str, ArgumentValue] | None
    directives: list[Directive] | None
    selection_set: list[pydantic.SerializeAsAny[Selection]] = pydantic.Field(default_factory=list)


class Definition(Value):
    pass


class ExecutableDefinition(Definition):
    pass


class OperationDefinition(ExecutableDefinition):
    type_: OperationTypeEnum
    name: str | None = None
    variable_definitions: list[VariableDefinition] = pydantic.Field(default_factory=list)
    directives: list[Directive] = pydantic.Field(default_factory=list)
    selection_set: list[pydantic.SerializeAsAny[Selection]]


class Document(Value):
    value: list[pydantic.SerializeAsAny[Definition]]
