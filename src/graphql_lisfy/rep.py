import more_itertools

from . import reader, types


def read(x: str) -> types.Type_:
    stream = more_itertools.peekable(x)
    return reader.read(stream)


def eval(x: types.Value | None) -> types.Value | None:
    return x


def print(x: types.Value | None) -> str | None:
    if x is None:
        return None

    return x.lisfy()


def rep(x: str) -> str | None:
    return print(eval(read(x)))
