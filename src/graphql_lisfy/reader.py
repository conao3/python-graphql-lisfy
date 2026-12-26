from __future__ import annotations

import json
import math
from collections.abc import Callable
from typing import Literal, TypeVar, overload

import more_itertools

from . import subr, types

PUNCTUATOR = '!$&()...:=@[]{|}'
LETTER = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
DIGIT = '0123456789'
_NAME_START = LETTER + '_'
_NAME_CONTINUE = _NAME_START + DIGIT
_OPERATIONS = {
    'query': types.OperationTypeEnum.QUERY,
    'mutation': types.OperationTypeEnum.MUTATION,
    'subscription': types.OperationTypeEnum.SUBSCRIPTION,
}
_T = TypeVar('_T')


def _peek(stream: more_itertools.peekable[str]) -> str:
    return subr.reader.peek_char(True, stream, eof_error_p=False, eof_value='')


def _accept(stream: more_itertools.peekable[str], character: str) -> bool:
    if _peek(stream) != character:
        return False
    next(stream)
    return True


@overload
def read_name(input_stream: more_itertools.peekable[str], error_p: Literal[True] = True) -> str: ...


@overload
def read_name(input_stream: more_itertools.peekable[str], error_p: Literal[False]) -> str | None: ...


def read_name(input_stream: more_itertools.peekable[str], error_p: bool = True) -> str | None:
    peek = _peek(input_stream)
    if not peek or peek not in _NAME_START:
        if error_p:
            raise types.ReaderError(f'Expected a name, got {peek!r}' if peek else 'Unexpected EOF')
        return None

    return ''.join(subr.itertools.takewhile_inclusive(_NAME_CONTINUE.__contains__, input_stream))


def read_type(input_stream: more_itertools.peekable[str]) -> types.Type_:
    if _accept(input_stream, '['):
        inner = read_type(input_stream)
        subr.reader.ensure_char(']', input_stream)
        is_non_null = _accept(input_stream, '!')
        if inner.is_list or inner.is_non_null:
            return types.ListType(type_=inner.type_, is_non_null=is_non_null, of_type=inner)
        return types.Type_(type_=inner.type_, is_list=True, is_non_null=is_non_null)
    name = read_name(input_stream)
    return types.Type_(type_=name, is_non_null=_accept(input_stream, '!'))


def _read_number(stream: more_itertools.peekable[str]) -> types.Int | types.Float:
    def digits() -> str:
        value = ''.join(subr.itertools.takewhile_inclusive(DIGIT.__contains__, stream))
        if not value:
            raise types.ReaderError('Expected digits in number')
        return value

    sign = next(stream) if stream.peek(None) == '-' else ''
    whole = digits()
    if len(whole) > 1 and whole.startswith('0'):
        raise types.ReaderError('Leading zeros are not allowed in a number')
    text = sign + whole

    is_float = False
    if stream.peek(None) == '.':
        is_float = True
        text += next(stream) + digits()
    if stream.peek(None) in ('E', 'e'):
        is_float = True
        text += next(stream)
        if stream.peek(None) in ('+', '-'):
            text += next(stream)
        text += digits()

    following = stream.peek(None)
    if following is not None and following in _NAME_CONTINUE + '.':
        raise types.ReaderError(f'Unexpected character after number: {following!r}')
    if is_float:
        value = float(text)
        if not math.isfinite(value):
            raise types.ReaderError('Number is outside the supported floating-point range')
        return types.Float(value=value)
    try:
        return types.Int(value=int(text))
    except ValueError as exc:
        raise types.ReaderError('Integer is outside the supported range') from exc


def _read_block_string(stream: more_itertools.peekable[str]) -> types.String:
    quotes = ['"', '"', '"']
    chars: list[str] = []
    for char in stream:
        if char == '\\' and stream[:3] == quotes:
            chars.extend(more_itertools.take(3, stream))
        elif char == '"' and stream[:2] == quotes[:2]:
            more_itertools.take(2, stream)
            break
        else:
            chars.append(char)
    else:
        raise types.ReaderError('Unterminated block string')

    raw = ''.join(chars)
    try:
        raw.encode('utf-8')  # Reject surrogates, which are not source characters.
    except UnicodeEncodeError as exc:
        raise types.ReaderError(f'Invalid block string: {exc}') from exc

    lines = raw.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    nonblank = [i for i, line in enumerate(lines) if line.strip(' \t')]
    if not nonblank:
        return types.String(value='')
    indent = min(
        (len(lines[i]) - len(lines[i].lstrip(' \t')) for i in nonblank if i),
        default=0,
    )
    lines[1:] = [line[indent:] for line in lines[1:]]
    return types.String(value='\n'.join(lines[nonblank[0]:nonblank[-1] + 1]))


def _read_string(stream: more_itertools.peekable[str]) -> types.String:
    next(stream)
    if stream[:2] == ['"', '"']:
        more_itertools.take(2, stream)
        return _read_block_string(stream)

    chars = ['"']
    for char in stream:
        if char in '\r\n':
            raise types.ReaderError('Unterminated string literal')
        chars.append(char)
        if char == '\\':
            escaped = next(stream, None)
            if escaped is None:
                break
            chars.append(escaped)
        elif char == '"':
            try:
                value = json.loads(''.join(chars), strict=False)
                value.encode('utf-8')  # Reject unpaired surrogate escapes.
            except (json.JSONDecodeError, UnicodeEncodeError) as exc:
                raise types.ReaderError(f'Invalid string literal: {exc}') from exc
            return types.String(value=value)
    raise types.ReaderError('Unterminated string literal')


def _read_atom(stream: more_itertools.peekable[str], *, allow_variable: bool) -> types.Atom:
    peek = _peek(stream)

    if peek and peek in DIGIT + '-':
        return _read_number(stream)
    if peek == '"':
        return _read_string(stream)
    if _accept(stream, '$'):
        if not allow_variable:
            raise types.ReaderError('Variables are not allowed in constant values')
        return types.VariableReference(name=read_name(stream))
    if _accept(stream, '['):
        items: list[types.Atom] = []
        while not _accept(stream, ']'):
            items.append(_read_atom(stream, allow_variable=allow_variable))
        return types.List(value=items)
    if _accept(stream, '{'):
        fields: dict[str, types.Atom] = {}
        while not _accept(stream, '}'):
            key = read_name(stream)
            if key in fields:
                raise types.ReaderError(f'Duplicate object field: {key}')
            subr.reader.ensure_char(':', stream)
            fields[key] = _read_atom(stream, allow_variable=allow_variable)
        return types.Object(value=fields)

    name = read_name(stream)
    if name == 'true':
        return types.Boolean(value=True)
    if name == 'false':
        return types.Boolean(value=False)
    if name == 'null':
        return types.Null()
    return types.Enum(value=name)


def read_atom(input_stream: more_itertools.peekable[str]) -> types.Atom:
    return _read_atom(input_stream, allow_variable=False)


def _read_arguments(
    stream: more_itertools.peekable[str], *, allow_variable: bool
) -> dict[str, types.Atom | str] | None:
    if not _accept(stream, '('):
        return None
    arguments: dict[str, types.Atom | str] = {}
    while True:
        name = read_name(stream)
        if name in arguments:
            raise types.ReaderError(f'Duplicate argument: {name}')
        subr.reader.ensure_char(':', stream)
        arguments[name] = _read_atom(stream, allow_variable=allow_variable)
        if _accept(stream, ')'):
            return arguments


def _read_directives(
    stream: more_itertools.peekable[str], *, allow_variable: bool
) -> list[types.Directive]:
    directives: list[types.Directive] = []
    while _accept(stream, '@'):
        name = read_name(stream)
        arguments = _read_arguments(stream, allow_variable=allow_variable)
        directives.append(types.Directive(name=name, arguments=arguments))
    return directives


def _read_selection_set(stream: more_itertools.peekable[str]) -> list[types.Selection]:
    subr.reader.ensure_char('{', stream)
    selections: list[types.Selection] = []
    while True:
        if _peek(stream) == '.':
            raise types.ReaderError('Fragment selections are not supported')
        name = read_name(stream)
        alias = None
        if _accept(stream, ':'):
            alias, name = name, read_name(stream)
        arguments = _read_arguments(stream, allow_variable=True)
        directives = _read_directives(stream, allow_variable=True)
        children = _read_selection_set(stream) if _peek(stream) == '{' else []
        selections.append(types.Field(
            alias=alias, name=name, arguments=arguments, directives=directives,
            selection_set=children,
        ))
        if _accept(stream, '}'):
            return selections


def read_operation_definition(input_stream: more_itertools.peekable[str]) -> types.OperationDefinition:
    if _peek(input_stream) == '{':
        return types.OperationDefinition(
            type_=types.OperationTypeEnum.QUERY,
            selection_set=_read_selection_set(input_stream),
        )

    keyword = read_name(input_stream)
    if keyword not in _OPERATIONS:
        raise types.ReaderError(f'Expected query, mutation, or subscription, got {keyword!r}')

    name = read_name(input_stream, False)
    variables: list[types.VariableDefinition] = []
    if _accept(input_stream, '('):
        while True:
            subr.reader.ensure_char('$', input_stream)
            variable_name = read_name(input_stream)
            subr.reader.ensure_char(':', input_stream)
            type_ = read_type(input_stream)
            default = read_atom(input_stream) if _accept(input_stream, '=') else None
            directives = _read_directives(input_stream, allow_variable=False)
            variables.append(types.VariableDefinition(
                name=variable_name, type_=type_, default=default, directives=directives,
            ))
            if _accept(input_stream, ')'):
                break

    return types.OperationDefinition(
        type_=_OPERATIONS[keyword],
        name=name,
        variable_definitions=variables,
        directives=_read_directives(input_stream, allow_variable=True),
        selection_set=_read_selection_set(input_stream),
    )


def read_definition(input_stream: more_itertools.peekable[str]) -> types.Definition | None:
    if not _peek(input_stream):
        return None
    return read_operation_definition(input_stream)


def read_document(input_stream: more_itertools.peekable[str]) -> types.Document:
    definitions: list[types.Definition] = []
    while (definition := read_definition(input_stream)) is not None:
        definitions.append(definition)
    if not definitions:
        raise types.ReaderError('Expected an operation')
    return types.Document(value=definitions)


def read(input_stream: more_itertools.peekable[str]) -> types.Type_:
    """Read one type, leaving subsequent tokens in the stream."""
    return read_type(input_stream)


def _parse(text: str, read_one: Callable[[more_itertools.peekable[str]], _T]) -> _T:
    stream = more_itertools.peekable(text)
    try:
        value = read_one(stream)
    except RecursionError as exc:
        raise types.ReaderError('Input is nested too deeply') from exc
    if (trailing := _peek(stream)):
        raise types.ReaderError(f'Unexpected trailing character: {trailing!r}')
    return value


def parse_type(text: str) -> types.Type_:
    """Parse a complete GraphQL type reference."""
    return _parse(text, read_type)


def parse_value(text: str) -> types.Atom:
    """Parse a complete GraphQL constant value."""
    return _parse(text, read_atom)


def parse_document(text: str) -> types.Document:
    """Parse a document containing one or more GraphQL operations."""
    return _parse(text, read_document)
