import subprocess
import sys
import unittest

import more_itertools

from graphql_lisfy import (
    ReaderError,
    parse_document,
    parse_type,
    parse_value,
    rep,
    types,
)
from graphql_lisfy.reader import read_definition, read_name


class TypeTests(unittest.TestCase):
    def test_legacy_rep_reads_types_and_keeps_output(self):
        self.assertEqual(rep.rep('String!'), "type_='String' is_list=False is_non_null=True")
        self.assertEqual(rep.rep('ID extra'), rep.rep('ID'))
        self.assertEqual(
            rep.read('[ID]!').model_dump(),
            {'type_': 'ID', 'is_list': True, 'is_non_null': True},
        )
        self.assertIsNone(rep.eval(None))
        self.assertIsNone(rep.print(None))

    def test_nested_lists_preserve_nullability_at_each_level(self):
        result = parse_type('[[ID!]!]!')
        self.assertIsInstance(result, types.ListType)
        self.assertTrue(result.is_non_null)
        self.assertTrue(result.of_type.is_non_null)
        self.assertEqual(
            result.of_type.of_type,
            types.Type_(type_='ID', is_non_null=True),
        )
        self.assertEqual(result.model_dump()['of_type']['of_type']['type_'], 'ID')
        self.assertEqual(
            parse_type('[[Name]]').of_type,
            types.Type_(type_='Name', is_list=True),
        )

    def test_ignored_characters(self):
        self.assertEqual(
            parse_type('\ufeff[ # comment\r\n ID, ] ! # another comment'),
            types.Type_(type_='ID', is_list=True, is_non_null=True),
        )

    def test_unicode_and_control_whitespace_is_not_ignored(self):
        for char in '\v\f\x1c\x85\xa0\u2003\u2028\u3000':
            for parse, source in (
                (parse_type, f'[ID{char}]'),
                (parse_value, f'[1{char}2]'),
                (parse_document, f'{{ first{char}second }}'),
            ):
                with self.subTest(source=source), self.assertRaises(ReaderError):
                    parse(source)

    def test_invalid_or_incomplete_types_fail(self):
        for source in ('', '[]', '[Int', 'String!!', 'ID other', '1Name', '[Int!'):
            with self.subTest(source=source), self.assertRaises(ReaderError):
                parse_type(source)

    def test_optional_stream_reader_accepts_eof(self):
        stream = more_itertools.peekable('# ignored')
        self.assertIsNone(read_name(stream, error_p=False))
        self.assertIsNone(read_definition(stream))


class ValueTests(unittest.TestCase):
    def test_keywords_only_match_full_names(self):
        for source in ('today', 'falseish', 'nothing', 'true_value', 'null2', 'TRUE'):
            with self.subTest(source=source):
                self.assertEqual(parse_value(source), types.Enum(value=source))
        self.assertEqual(parse_value('true'), types.Boolean(value=True))
        self.assertEqual(parse_value('false'), types.Boolean(value=False))
        self.assertEqual(parse_value('null'), types.Null())

    def test_numbers_use_graphql_token_boundaries(self):
        self.assertEqual(parse_value('0'), types.Int(value=0))
        self.assertEqual(parse_value('-42'), types.Int(value=-42))
        self.assertEqual(parse_value('-0.25e+2'), types.Float(value=-25.0))
        self.assertEqual(parse_value('1E-2'), types.Float(value=0.01))
        self.assertEqual(
            parse_value('[1-2, 3.5 # next value\n 4]'),
            types.List(value=[
                types.Int(value=1), types.Int(value=-2),
                types.Float(value=3.5), types.Int(value=4),
            ]),
        )
        for source in ('01', '+1', '1.', '1e+', '2name', '3.0.1', '1e9999'):
            with self.subTest(source=source), self.assertRaises(ReaderError):
                parse_value(source)

    def test_quoted_strings_follow_escape_rules(self):
        self.assertEqual(parse_value('""'), types.String(value=''))
        self.assertEqual(
            parse_value(r'"a#b,\"c\" \\ \n \uD83D\uDE00"'),
            types.String(value='a#b,"c" \\ \n 😀'),
        )
        for source in ('"unclosed', '"bad\nline"', r'"\q"', r'"\uD800"'):
            with self.subTest(source=source), self.assertRaises(ReaderError):
                parse_value(source)

    def test_quoted_strings_accept_raw_characters_except_line_terminators(self):
        for char in '\t\x07\f\x7f\xa0\u2028':
            with self.subTest(char=char):
                self.assertEqual(parse_value(f'"a{char}b"'), types.String(value=f'a{char}b'))
        for source in ('"a\nb"', '"a\rb"', '"a\\\tb"', '"a\\\nb"'):
            with self.subTest(source=source), self.assertRaises(ReaderError):
                parse_value(source)

    def test_block_strings_unindent_and_keep_escaped_delimiters(self):
        source = '"""\r\n    first\r\n      second \\"""\r\n    last\r\n\r\n"""'
        self.assertEqual(parse_value(source), types.String(value='first\n  second """\nlast'))
        self.assertEqual(parse_value('""" \n\t\n """'), types.String(value=''))
        self.assertEqual(parse_value('"""first\n  second"""'), types.String(value='first\nsecond'))
        with self.assertRaisesRegex(ReaderError, 'Unterminated block string'):
            parse_value('"""first')

    def test_raw_surrogates_are_rejected_in_block_strings_and_comments(self):
        for char in '\ud800\udbff\udc00\udfff':
            for parse, source in (
                (parse_value, f'"{char}"'),
                (parse_value, f'"""{char}"""'),
                (parse_value, f'ID#{char}'),
                (parse_type, f'#{char}\rID'),
                (parse_document, f'{{a#{char}\nb}}'),
                (parse_document, f'{{a(b: """{char}""")}}'),
            ):
                with self.subTest(source=source), self.assertRaises(ReaderError):
                    parse(source)

    def test_surrogate_check_keeps_valid_and_unconsumed_text(self):
        self.assertEqual(
            parse_value('"""\ud7ff\ue000\U0001f600 \\ud800""" # \ud7ff\ue000\U0001f600'),
            types.String(value='\ud7ff\ue000\U0001f600 \\ud800'),
        )
        stream = more_itertools.peekable('ID other #\ud800')
        self.assertEqual(read_name(stream), 'ID')
        self.assertEqual(''.join(stream), ' other #\ud800')

    def test_nested_values_keep_their_payloads_in_model_dump(self):
        result = parse_value('{outer: [# list\n {kind: notebook}, false, null], blank: []}')
        self.assertEqual(
            result.model_dump(),
            {'value': {
                'outer': {'value': [{'value': {'kind': {'value': 'notebook'}}}, {'value': False}, {}]},
                'blank': {'value': []},
            }},
        )
        self.assertEqual(parse_value('{}'), types.Object(value={}))

    def test_malformed_incomplete_or_trailing_values_fail(self):
        for source in ('', '[1', '{tag:}', '{tag: A, tag: B}', '$name', 'true false'):
            with self.subTest(source=source), self.assertRaises(ReaderError):
                parse_value(source)


class DocumentTests(unittest.TestCase):
    def test_multiple_operations_and_shorthand(self):
        document = parse_document('''
            # An example with all three explicit kinds
            query Read { book { title } }
            mutation Change { update }
            subscription Watch { changes }
        ''')
        self.assertEqual(
            [(node.type_, node.name) for node in document.value],
            [
                (types.OperationTypeEnum.QUERY, 'Read'),
                (types.OperationTypeEnum.MUTATION, 'Change'),
                (types.OperationTypeEnum.SUBSCRIPTION, 'Watch'),
            ],
        )
        self.assertEqual(document.value[0].selection_set[0].selection_set[0].name, 'title')
        shorthand = parse_document('{ book }').value[0]
        self.assertEqual(shorthand.type_, types.OperationTypeEnum.QUERY)
        self.assertIsNone(shorthand.name)
        self.assertIsNone(parse_document('query { book }').value[0].name)

    def test_variables_aliases_directives_and_nested_fields(self):
        doc = parse_document('''
            query Read($ids: [ID!]! = [1, 2] @tag(label: "demo"), $enabled: Boolean)
                @cache(enabled: $enabled) {
              first: book(ids: $ids, options: {flags: [$enabled, false]})
                  @include(if: $enabled) {
                title
              }
            }
        ''')
        operation = doc.value[0]
        ids, enabled = operation.variable_definitions
        self.assertEqual(ids.name, 'ids')
        self.assertTrue(ids.type_.of_type.is_non_null)
        self.assertEqual(ids.default.value, [types.Int(value=1), types.Int(value=2)])
        self.assertEqual(ids.directives[0].arguments['label'], types.String(value='demo'))
        self.assertIsNone(enabled.default)
        self.assertEqual(operation.directives[0].name, 'cache')
        field, = operation.selection_set
        self.assertEqual((field.alias, field.name), ('first', 'book'))
        self.assertEqual(field.arguments['ids'], types.VariableReference(name='ids'))
        self.assertEqual(field.arguments['options'].value['flags'].value[0].name, 'enabled')
        self.assertEqual(field.directives[0].arguments['if'], types.VariableReference(name='enabled'))
        self.assertEqual(field.selection_set[0].name, 'title')
        dumped = doc.model_dump(mode='json')['value'][0]
        self.assertEqual(dumped['variable_definitions'][0]['default']['value'], [{'value': 1}, {'value': 2}])
        self.assertEqual(dumped['selection_set'][0]['arguments']['ids'], {'name': 'ids'})
        self.assertEqual(dumped['selection_set'][0]['selection_set'][0]['name'], 'title')

    def test_omitted_default_is_distinct_from_explicit_null(self):
        node = parse_document('query($first: ID, $last: ID = null) { books }').value[0]
        self.assertIsNone(node.variable_definitions[0].default)
        self.assertIsInstance(node.variable_definitions[1].default, types.Null)

    def test_direct_field_construction_accepts_legacy_arguments(self):
        field = types.Field(alias=None, name='search', arguments={'term': 'example'}, directives=None)
        self.assertEqual(field.arguments, {'term': 'example'})
        self.assertEqual(field.selection_set, [])

    def test_incomplete_or_unsupported_documents_raise_reader_error(self):
        cases = (
            '', '# only a comment', '{}', 'query', 'querying { field }', '{ field',
            '{ field {} }', '{ field() }', '{ f(x: 1, x: 2) }',
            'query Q() { field }', 'query Q($x: ID { field }',
            'query Q($x: ID = $y) { field }', 'query Q($x: ID @tag(arg: [$y])) { field }',
            'query Q($x: ID = {outer: [$y]}) { field }',
            'fragment Name on Type { field }', '{ ...Name }',
            'type Book { title: String }', '{ field } garbage',
        )
        for source in cases:
            with self.subTest(source=source), self.assertRaises(ReaderError):
                parse_document(source)


class EntryPointTests(unittest.TestCase):
    def test_module_repl_keeps_running_after_invalid_input(self):
        result = subprocess.run(
            [sys.executable, '-m', 'graphql_lisfy'],
            input='\n# comment\nString!!\nString!\n',
            capture_output=True, text=True, check=True, timeout=10,
        )
        self.assertIn('graphql-lisfy> ', result.stdout)
        self.assertIn("type_='String' is_list=False is_non_null=True", result.stdout)
        self.assertIn('Error: Unexpected trailing character:', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_module_repl_keeps_running_after_deeply_nested_type(self):
        nested = '[' * 450 + 'ID' + ']' * 450
        self.assertEqual(parse_type(nested).type_, 'ID')
        result = subprocess.run(
            [sys.executable, '-m', 'graphql_lisfy'],
            input=f'{nested}\nString!\n',
            capture_output=True, text=True, check=False, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-200:])
        self.assertIn('Error: Type is nested too deeply to display', result.stderr)
        self.assertIn("type_='String' is_list=False is_non_null=True", result.stdout)


if __name__ == '__main__':
    unittest.main()
