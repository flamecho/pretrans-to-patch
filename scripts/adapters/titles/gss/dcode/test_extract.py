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

class SyntheticGss(unittest.TestCase):
    def test_complete_scr_and_reject_tail(self):
        import struct
        value=module();payload=b'\x03'+'テスト'.encode('cp932')+b'\0';raw=b'SCR 3.00'.ljust(16,b'\0')+struct.pack('<HHH',0x5a,6+len(payload),1)+payload
        ops,error=value.disasm(raw);self.assertIsNone(error);self.assertEqual(ops[0][1],0x5a);self.assertEqual(ops[0][4],[(3,'テスト')])
        self.assertIsNotNone(value.disasm(raw+b'x')[1]);self.assertIsNotNone(value.disasm(raw[:-1])[1])
    def test_index_and_dynamic_slot(self):
        import struct
        raw=b'LSDARC V.100'+struct.pack('<I',1)+struct.pack('<IIII',0,0,16,16)+b'PRG_ROUTE\0'
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'index.bin';path.write_bytes(raw);self.assertEqual(module().read_index(path)[0][0]['name'],'PRG_ROUTE')
            path.write_bytes(raw+b'x')
            with self.assertRaises(ValueError):module().read_index(path)
        with self.assertRaises(ValueError):module().subst('%s',[(6,'unknown')])


if __name__ == "__main__":
    unittest.main()
