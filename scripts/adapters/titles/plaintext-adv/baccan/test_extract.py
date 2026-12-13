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
            for flag in ('--table','--family','--given','--name'):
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
            for flag in ('--table','--family','--given','--name'):
                if any(isinstance(n,ast.Constant) and n.value==flag for n in ast.walk(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='public_main'))):
                    argv += [flag,str(table) if flag=='--table' else 'NAME']
            with patch('sys.argv',argv):
                with self.assertRaises(SystemExit) as failure: module().public_main()
            self.assertNotEqual(failure.exception.code,0)
            self.assertFalse(output.exists())

class SyntheticTables(unittest.TestCase):
    def test_read_tables_only_after_explicit_cli(self):
        import contextlib, io
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);source=base/'source';system=source/'system';system.mkdir(parents=True);scripts=source/'script';scripts.mkdir();output=base/'reading.txt'
            for name in ('image','bgm','se','effect','chara','scrlst','talk_mode','talk_text','personal','scene_set','album_set','eventcg','dic'):
                value='SC01' if name=='scrlst' else ''
                (system/(name+'.csv')).write_bytes(b'\xff\xfe'+value.encode('utf-16-le'))
            (scripts/'SC01.txt').write_bytes(b'\xff\xfe'+'「テスト。」'.encode('utf-16-le'))
            with patch('sys.argv',['extract.py','--source',str(source),'--output',str(output)]),contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(module().public_main(),0)
            self.assertEqual(output.read_text(encoding='utf-8-sig'),'「テスト。」\n')


if __name__ == "__main__":
    unittest.main()
