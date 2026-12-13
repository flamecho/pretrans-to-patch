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

class SyntheticStcm(unittest.TestCase):
    def test_complete_code_and_reject_malformed_tail(self):
        import struct
        value=module();head=bytearray(64);head[:6]=b'STCM2L';head=bytes(head)+b'CODE_START_\0'
        valid=struct.pack('<4I',0,99999,0,16)
        self.assertEqual(len(value.parse(head+valid)),1)
        for bad in (struct.pack('<4I',0,99999,0,0), struct.pack('<4I',0,99999,1,16), b'x', valid[:-1]):
            with self.subTest(length=len(bad)),self.assertRaises(ValueError):value.parse(head+valid+bad)
        with self.assertRaises(ValueError):value.parse(b'wrong'+head[5:]+valid)
    def test_explicit_export_boundary(self):
        import struct
        value=module();head=bytearray(64);head[:6]=b'STCM2L';struct.pack_into('<I',head,32,92)
        data=bytes(head)+b'CODE_START_\0'+struct.pack('<4I',0,99999,0,16)+b'opaque export table'
        self.assertEqual(len(value.parse(data)),1)

    def test_text_prefix_must_not_hide_bad_instruction(self):
        import struct
        head=bytearray(64);head[:6]=b'STCM2L';head=bytes(head)+b'CODE_START_\0';pos=len(head)
        text=struct.pack('<4I',0,1210,1,48)+struct.pack('<3I',pos+28,0,0)+struct.pack('<4I',0,1,1,4)+b'AAA\0'
        data=head+text+struct.pack('<4I',0,99999,0,0)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'source.dat';path.write_bytes(data)
            with self.assertRaises(ValueError):module().extract_file(path)

class RequiredTextRegressions(unittest.TestCase):
    def test_invalid_required_reference_or_decode(self):
        import struct
        header=bytearray(64);header[:6]=b'STCM2L';header=bytes(header)+b'CODE_START_\0';pos=len(header)
        for opcode in (1210,1216,1231):
            for address,raw in ((0,b'AAA\0'),(pos+28,b'\x81\0\0\0'),(pos+28,b'ABCD')):
                command=struct.pack('<4I',0,opcode,1,48)+struct.pack('<3I',address,0,0)+struct.pack('<4I',0,1,1,4)+raw
                with tempfile.TemporaryDirectory() as temp:
                    source=Path(temp)/'source.dat';source.write_bytes(header+command)
                    with self.subTest(opcode=opcode,address=address,raw=raw),self.assertRaises((ValueError,UnicodeDecodeError)):module().extract_file(source)


if __name__ == "__main__":
    unittest.main()
