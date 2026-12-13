"""Synthetic CLI/import/output guards; no game files or runtime are used."""
import ast
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent

def module():
    spec=importlib.util.spec_from_file_location('selected_adapter',HERE/'extract.py')
    value=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value

class AdapterGuards(unittest.TestCase):
    def test_import_never_opens_resource(self):
        with patch('builtins.open', side_effect=AssertionError('unexpected resource access')), patch('pathlib.Path.open', side_effect=AssertionError('unexpected Path access')):
            value=module()
        self.assertTrue(callable(value.public_main))

    def test_existing_output_and_source_unchanged(self):
        with tempfile.TemporaryDirectory(prefix='pretrans-adapter-') as temp:
            base=Path(temp); source=base/'input.bin'; output=base/'existing.txt'
            source.write_bytes(b'synthetic source');output.write_bytes(b'KEEP')
            argv=['extract.py','--source',str(source),'--output',str(output)]
            tree=ast.parse((HERE/'extract.py').read_text(encoding='utf-8'))
            for flag in ('--table','--family','--given'):
                if any(isinstance(n,ast.Constant) and n.value==flag for n in ast.walk(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='public_main'))):
                    argv += [flag,str(source) if flag=='--table' else 'NAME']
            with patch('sys.argv',argv):
                with self.assertRaises(SystemExit) as failure: module().public_main()
            self.assertNotEqual(failure.exception.code,0)
            self.assertEqual(source.read_bytes(),b'synthetic source')
            self.assertEqual(output.read_bytes(),b'KEEP')

    def test_output_cannot_be_inside_source_directory(self):
        with tempfile.TemporaryDirectory(prefix='pretrans-adapter-') as temp:
            base=Path(temp);source=base/'source';source.mkdir(); output=source/'out.txt'
            table=base/'table.bin';table.write_bytes(b'synthetic')
            argv=['extract.py','--source',str(source),'--output',str(output)]
            tree=ast.parse((HERE/'extract.py').read_text(encoding='utf-8'))
            for flag in ('--table','--family','--given'):
                if any(isinstance(n,ast.Constant) and n.value==flag for n in ast.walk(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='public_main'))):
                    argv += [flag,str(table) if flag=='--table' else 'NAME']
            with patch('sys.argv',argv):
                with self.assertRaises(SystemExit) as failure: module().public_main()
            self.assertNotEqual(failure.exception.code,0)
            self.assertFalse(output.exists())

class SyntheticKag(unittest.TestCase):
    def test_message_option_and_name_macro(self):
        text=';[message]开发注释[/message]\n[message]「[PRINT value="FIRSTNAME"]、[br]你好。」[/message]\n[select word="选择一"]'
        # Source encoding is CP932; use representable Japanese, not Chinese fixture text.
        text=text.replace('开发注释','コメント').replace('你好','こんにちは').replace('选择一','はい')
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'sample.ks';source.write_bytes(text.encode('cp932'))
            self.assertEqual(module().extract_file(source),['「翼、こんにちは。」','はい'])

class SyntheticCli(unittest.TestCase):
    def test_extract_new_reading_file_preserves_source(self):
        import contextlib, io
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);source=base/'scenario';source.mkdir();output=base/'reading.txt'
            raw='[message]「テスト、[br]続き。」[/message]\n[select word="はい"]'.encode('cp932')
            script=source/'sample.ks';script.write_bytes(raw)
            with patch('sys.argv',['extract.py','--source',str(source),'--output',str(output)]),contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(module().public_main(),0)
            self.assertEqual(script.read_bytes(),raw)
            self.assertEqual(output.read_text(encoding='utf-8-sig').splitlines(),['「テスト、続き。」','はい'])


if __name__ == "__main__":
    unittest.main()
