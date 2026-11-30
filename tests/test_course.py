import ast
import builtins
import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT
PROJECT = OUTPUT / 'mini_project'
sys.path.insert(0, str(PROJECT))
from vocabulary import Flashcard, Vocabulary
import main as application


def notebook(name):
    return json.loads((OUTPUT / 'modules' / name / (name + '.ipynb')).read_text())


def find_code(name, title):
    cells = notebook(name)['cells']
    return next(''.join(cell['source']) for cell in cells if cell['cell_type'] == 'code' and title in ''.join(cell['source']))


def definitions(name, title):
    tree = ast.parse(find_code(name, title))
    tree.body = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.FunctionDef))]
    namespace = {}
    exec(compile(tree, name, 'exec'), namespace)
    return namespace


class NotebookTests(unittest.TestCase):
    def test_all_notebooks_executed_and_well_formed(self):
        paths = list(OUTPUT.rglob('*.ipynb'))
        self.assertEqual(len(paths), 9)
        count = 0
        for path in paths:
            nb = json.loads(path.read_text())
            self.assertEqual(nb['nbformat'], 4)
            ids = [cell['id'] for cell in nb['cells']]
            self.assertEqual(len(ids), len(set(ids)))
            execution_count = 0
            for cell in nb['cells']:
                self.assertIn(cell['cell_type'], {'code', 'markdown', 'raw'})
                code = ''.join(cell['source'])
                self.assertFalse(any(ord(char) < 32 and char not in '\n\r\t' for char in code))
                if cell['cell_type'] != 'code':
                    continue
                execution_count += 1
                count += 1
                self.assertEqual(cell['execution_count'], execution_count)
                self.assertNotIn('YOUR CODE HERE', code)
                if code.startswith('%%writefile '):
                    code = code.split('\n', 1)[1]
                ast.parse(code)
                for output in cell['outputs']:
                    self.assertNotEqual(output['output_type'], 'error')
                    self.assertNotIn('❌', ''.join(output.get('text', [])))
        self.assertEqual(count, 260)

    def test_duplicate_modules_have_same_solutions(self):
        first = [c['source'] for c in notebook('Module_4')['cells'] if c['cell_type'] == 'code']
        second = [c['source'] for c in notebook('Module_05')['cells'] if c['cell_type'] == 'code']
        self.assertEqual(first, second)

    def test_dictionary_fallback_and_group_types(self):
        code = find_code('Module_05', '# Практика 1. Словарь переводов')
        assignments = [n for n in ast.parse(code).body if isinstance(n, ast.Assign)]
        namespace = {'en_ru': {'cat': 'кот'}, 'word': 'absent'}
        exec(compile(ast.Module(body=[assignments[-1]], type_ignores=[]), '<fallback>', 'exec'), namespace)
        self.assertEqual(namespace['translation'], '—')
        for title, variable in [('# Практика 12. defaultdict', 'groups'), ('# Задание *2. Группировка по длине', 'by_length')]:
            code = find_code('Module_05', title).split('# --- Автопроверка ---')[0]
            namespace = {}
            exec(code, namespace)
            self.assertIs(type(namespace[variable]), dict)

    def test_functions_preserve_both_palindrome_and_anagram(self):
        palindrome = definitions('Module_06', 'def is_palindrome(s):')['is_palindrome']
        anagram = definitions('Module_06', 'def is_anagramm')['is_anagramm']
        self.assertTrue(palindrome('А роза азор А'))
        self.assertFalse(palindrome('python'))
        self.assertTrue(anagram('Listen', 'Silent'))
        self.assertFalse(anagram('aa', 'ab'))
        average = definitions('Module_06', '# Задание 1. average')['average']
        self.assertEqual(average([]), 0)
        self.assertEqual(average([-2, 2]), 0)

    def test_file_functions_handle_missing_and_bad_data(self):
        load_json_safe = definitions('Module_07', 'def load_json_safe')['load_json_safe']
        check_score = definitions('Module_07', 'def check_score')['check_score']
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.json'
            self.assertIsNone(load_json_safe(path))
            path.write_text('{')
            self.assertIsNone(load_json_safe(path))
        for score in [-1, 101]:
            with self.assertRaisesRegex(ValueError, '^Некорректный балл$'):
                check_score(score)
        for score in [0, 100]:
            self.assertEqual(check_score(score), score)

    def test_oop_cases_beyond_given_examples(self):
        card_type = definitions('Module_09', '# Практика 4. Метод check')['Flashcard']
        self.assertTrue(card_type('cat', 'кот').check(' КОТ '))
        text_type = definitions('Module_09', '# Задание 3. Класс Text')['Text']
        text = text_type('Привет!!! Привет, мир?')
        self.assertEqual((text.word_count(), text.sentence_count(), text.unique_count()), (3, 2, 2))
        bank_type = definitions('Module_09', '# Задание 4. Класс BankAccount')['BankAccount']
        account = bank_type('Test', 10)
        account.deposit(-10)
        account.withdraw(-10)
        account.withdraw(11)
        self.assertEqual(account.get_balance(), 10)
        account.withdraw(10)
        self.assertEqual(account.get_balance(), 0)

    def test_guess_game_win_loss_and_invalid_input(self):
        game = find_code('Module_2_', 'secret = "python"')
        for answers, expected in [(['', 'pp', 'p', 'p', 'y', 't', 'h', 'o', 'n'], 'Вы угадали слово!'), (list('abcdef'), 'Попытки закончились.')]:
            output = io.StringIO()
            with patch.object(builtins, 'input', side_effect=answers), contextlib.redirect_stdout(output):
                exec(game, {})
            self.assertIn(expected, output.getvalue())

    def test_regex_edge_cases(self):
        is_date = definitions('Module_08', 'def is_date')['is_date']
        self.assertTrue(is_date('01-01-2026'))
        self.assertFalse(is_date('01-01-2026\n'))
        camel_to_snake = definitions('Module_08', 'def camel_to_snake')['camel_to_snake']
        self.assertEqual(camel_to_snake('HTTPResponseCode'), 'http_response_code')


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.path = self.directory / 'words.json'
        self.vocabulary = Vocabulary(self.path)
        self.vocabulary.load()

    def tearDown(self):
        self.temp.cleanup()

    def test_initial_dictionary_and_utf8_persistence(self):
        self.assertEqual(len(self.vocabulary.cards), 5)
        self.assertTrue(self.vocabulary.add(' Bird ', ' Птица '))
        self.assertFalse(self.vocabulary.add('BIRD', 'птица'))
        self.vocabulary.add_result(2, 3)
        self.vocabulary.save()
        loaded = Vocabulary(self.path)
        loaded.load()
        self.assertEqual(len(loaded.cards), 6)
        self.assertTrue(loaded.cards[-1].check(' ПТИЦА '))
        self.assertEqual(loaded.history[-1]['correct'], 2)
        self.assertTrue(loaded.remove(' BIRD '))
        self.assertFalse(loaded.remove('absent'))

    def test_blank_and_invalid_data_rejected(self):
        for word, translation in [('', 'кот'), ('cat', '  ')]:
            with self.assertRaises(ValueError):
                self.vocabulary.add(word, translation)
        for data in [[], {'words': 'wrong'}, {'words': [{'word': 'cat', 'translation': 5}]}, {'words': [], 'history': [{'date': 'x', 'correct': 5, 'total': 2}]}]:
            self.path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                self.vocabulary.load()

    def test_training_counts_right_and_wrong_answers(self):
        with patch('main.random.shuffle'), patch.object(builtins, 'input', side_effect=[' КОТ ', 'wrong', 'книга', 'яблоко', 'дом']), contextlib.redirect_stdout(io.StringIO()) as output:
            application.train(self.vocabulary)
        self.assertIn('Результат: 4 из 5 (80%)', output.getvalue())
        loaded = Vocabulary(self.path)
        loaded.load()
        self.assertEqual(loaded.history[-1]['correct'], 4)
        self.assertEqual(loaded.history[-1]['total'], 5)

    def test_cancelled_and_empty_training(self):
        with patch('main.random.shuffle'), patch.object(builtins, 'input', return_value='/выход'), contextlib.redirect_stdout(io.StringIO()):
            application.train(self.vocabulary)
        self.assertEqual(self.vocabulary.history, [])
        self.vocabulary.cards = []
        with patch.object(builtins, 'input') as input_mock, contextlib.redirect_stdout(io.StringIO()):
            application.train(self.vocabulary)
        input_mock.assert_not_called()

    def test_cli_saves_and_reopens_dictionary(self):
        for name in ['main.py', 'vocabulary.py']:
            shutil.copy2(PROJECT / name, self.directory / name)
        command = [sys.executable, str(self.directory / 'main.py')]
        first = subprocess.run(command, input='bad\n2\nbird\nптица\n1\n5\n0\n', text=True, capture_output=True, cwd=ROOT, timeout=10)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn('Слово добавлено.', first.stdout)
        second = subprocess.run(command, input='1\n0\n', text=True, capture_output=True, cwd=ROOT, timeout=10)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn('bird — птица', second.stdout)

    def test_bad_json_is_not_overwritten(self):
        self.path.write_text('{broken')
        with patch.object(application, 'DATA_FILE', self.path), contextlib.redirect_stdout(io.StringIO()) as output:
            application.main()
        self.assertIn('Не удалось открыть словарь', output.getvalue())
        self.assertEqual(self.path.read_text(), '{broken')

    def test_project_has_no_code_comments(self):
        for path in PROJECT.glob('*.py'):
            tokens = tokenize.generate_tokens(io.StringIO(path.read_text()).readline)
            self.assertFalse(any(token.type == tokenize.COMMENT for token in tokens))


if __name__ == "__main__":
    unittest.main(verbosity=2)
