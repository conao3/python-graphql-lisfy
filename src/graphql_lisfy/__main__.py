import sys

from . import ReaderError, parse_type


def main() -> None:
    while True:
        try:
            text = input('graphql-lisfy> ')
        except (EOFError, KeyboardInterrupt):
            break

        if not text.strip() or text.lstrip().startswith('#'):
            continue
        try:
            print(parse_type(text).lisfy())
        except ReaderError as exc:
            print(f'Error: {exc}', file=sys.stderr)
        except RecursionError:
            print('Error: Type is nested too deeply to display', file=sys.stderr)


if __name__ == '__main__':
    main()
