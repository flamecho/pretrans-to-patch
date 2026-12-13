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

class SyntheticWsc(unittest.TestCase):
    def test_narration_and_truncation(self):
        value=module();raw='テスト%K%P'.encode('cp932')
        self.assertEqual(list(value.walk_text(b'\x41'+b'\0'*4+raw+b'\0')),[('narr',raw)])
        for raw_bad in (b'\x41'+b'\0'*4+b'truncated', b'\xab', b'\x4b'+b'\0'*19):
            with self.subTest(raw=raw_bad),self.assertRaises(ValueError):list(value.walk_text(raw_bad))
    def test_archive_bounds(self):
        import struct
        data=struct.pack('<I4sII',1,b'WSC\0',1,16)+b'SAMPLE\0'.ljust(13,b'\0')+struct.pack('<II',3,37)+b'abc'
        value=module();self.assertEqual(value.parse_arc(data),[('SAMPLE',3,37,'WSC')])
        with self.assertRaises(ValueError):value.parse_arc(data[:-1])

class SyntheticCli(unittest.TestCase):
    def test_unsupported_script_requires_explicit_partial(self):
        import struct, contextlib, io
        value=module()
        valid=b'\x41'+b'\0'*4+'テスト%K%P'.encode('cp932')+b'\0'
        bad=b'\xab'
        encrypted=[bytes(value.rotl8(b,2) for b in blob) for blob in (valid,bad)]
        start=16+42
        table=b'A\0'.ljust(13,b'\0')+struct.pack('<II',len(valid),start)+b'MAINMENU\0'.ljust(13,b'\0')+struct.pack('<II',1,start+len(valid))
        archive=struct.pack('<I4sII',1,b'WSC\0',2,16)+table+b''.join(encrypted)
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);source=base/'Rio.arc';source.write_bytes(archive);output=base/'reading.txt'
            argv=['extract.py','--source',str(source),'--output',str(output)]
            with patch('sys.argv',argv),contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError,'unsupported script MAINMENU'):module().public_main()
            self.assertFalse(output.exists())
            warning=io.StringIO()
            with patch('sys.argv',argv+['--allow-partial']),contextlib.redirect_stderr(warning),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(module().public_main(),0)
            self.assertIn('PARTIAL: skipped unsupported script MAINMENU',warning.getvalue())
            self.assertEqual(output.read_text(encoding='utf-8-sig'),'テスト\n')
            self.assertEqual(source.read_bytes(),archive)


if __name__ == "__main__":
    unittest.main()
