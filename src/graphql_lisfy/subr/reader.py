from __future__ import annotations

import typing
from typing import Literal

import more_itertools

from .. import types

_IGNORED = frozenset('\t\n\r ,\ufeff')


def ensure_char(
    ensure: str,
    input_stream: more_itertools.peekable[str],
    eof_error_p: bool = True,
    recursive_p: bool = False,
) -> None:
    peek = peek_char(True, input_stream, False, 'EOF', recursive_p=recursive_p)

    if peek == 'EOF':
        if eof_error_p:
            raise types.ReaderError('Unexpected EOF')
        return

    token = ''.join(more_itertools.take(len(ensure), input_stream))

    if token != ensure:
        raise types.ReaderError(f'Expected {ensure!r}, got {token!r}')


def peek_char(
    peek_type: None | Literal[True] | str,
    input_stream: more_itertools.peekable[str],
    eof_error_p: bool = True,
    eof_value: str | None = None,
    recursive_p: bool = False,
) -> str:
    """
    PEEK_TYPE:
        None: peek one char and return it
        True: skip GraphQL ignored characters and peek one char
        str: skip until PEEK_TYPE and peek one char and return it

    EOF_ERROR_P:
        True: raise an error when EOF is reached
        False: return EOF_VALUE when EOF is reached
               EOF_VALUE should be specified when EOF_ERROR_P is False
    """
    while True:
        peek = input_stream.peek(None)
        if peek is None:
            break

        if peek_type is None:
            break

        elif peek_type is True:
            if peek == '#':
                while input_stream.peek(None) not in (None, '\r', '\n'):
                    char = next(input_stream)
                    if '\ud800' <= char <= '\udfff':
                        raise types.ReaderError(f'Invalid source character: {char!r}')
                continue
            if peek not in _IGNORED:
                break

        elif isinstance(peek_type, str):  # pyright: ignore [reportUnnecessaryIsInstance]
            if peek == peek_type:
                break

        else:
            typing.assert_never(peek_type)

        next(input_stream)

    if peek is None:
        if eof_error_p:
            raise types.ReaderError('Unexpected EOF')

        if eof_value is None:
            raise ValueError('eof_value must be specified if eof_error_p is False')

        return eof_value

    return peek
