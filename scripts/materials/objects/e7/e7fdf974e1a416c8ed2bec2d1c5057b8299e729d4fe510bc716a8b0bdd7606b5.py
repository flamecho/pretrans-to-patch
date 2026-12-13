"""
BFFNT Writer - Writes modified BFFNT files back to disk.

Reconstructs the binary BFFNT format from the parsed data structure,
allowing modifications to be saved.
"""
import struct
from typing import BinaryIO, Dict, List, Optional
from io import BytesIO
from .parser import BFFNTFile, FFNTHeader, FINF, TGLP, CWDH, CMAP, KRNG, CMAPType, CMAPDirect, CMAPTable, CMAPScan, CharWidthEntry, TextureFormat, PlatformType

class BFFNTWriter:
    """Writer for BFFNT font files."""

    def __init__(self, bffnt: BFFNTFile):
        self.bffnt = bffnt
        self.little_endian = True

    def _write_u8(self, f: BinaryIO, value: int) -> None:
        f.write(struct.pack('B', value & 255))

    def _write_s8(self, f: BinaryIO, value: int) -> None:
        f.write(struct.pack('b', value))

    def _write_u16(self, f: BinaryIO, value: int) -> None:
        fmt = '<H' if self.little_endian else '>H'
        f.write(struct.pack(fmt, value & 65535))

    def _write_s16(self, f: BinaryIO, value: int) -> None:
        fmt = '<h' if self.little_endian else '>h'
        f.write(struct.pack(fmt, value))

    def _write_u32(self, f: BinaryIO, value: int) -> None:
        fmt = '<I' if self.little_endian else '>I'
        f.write(struct.pack(fmt, value & 4294967295))

    def _write_magic(self, f: BinaryIO, magic: str) -> None:
        f.write(magic.encode('ascii'))

    def _align(self, f: BinaryIO, alignment: int) -> None:
        """Align file position to given boundary."""
        pos = f.tell()
        aligned = pos + alignment - 1 & ~(alignment - 1)
        if aligned > pos:
            f.write(bytes(aligned - pos))

    def write(self, output_path: str) -> None:
        """
        Write the BFFNT file to disk.
        
        Args:
            output_path: Path to save the BFFNT file
        """
        with open(output_path, 'wb') as f:
            self._write_stream(f)

    def write_bytes(self) -> bytes:
        """
        Write the BFFNT file and return as bytes.
        
        Returns:
            Complete BFFNT file as bytes
        """
        buffer = BytesIO()
        self._write_stream(buffer)
        return buffer.getvalue()

    def _write_stream(self, f: BinaryIO) -> None:
        """Write BFFNT to a binary stream."""
        header = self.bffnt.header
        self.little_endian = header.bom == 65534
        header_start = f.tell()
        self._write_header_placeholder(f)
        finf_start = f.tell()
        self._write_finf_placeholder(f)
        tglp_start = f.tell()
        self._write_tglp_placeholder(f)
        self._align(f, 4096)
        texture_data_start = f.tell()
        self._write_texture_data(f)
        tglp_intended_end = tglp_start + self.bffnt.tglp.section_size
        current_pos = f.tell()
        if current_pos < tglp_intended_end:
            f.write(bytes(tglp_intended_end - current_pos))
        elif current_pos > tglp_intended_end:
            self._align(f, 4)
        cwdh_start = f.tell()
        self._write_cwdh_chain(f)
        self._align(f, 4)
        cmap_start = f.tell()
        self._write_cmap_chain(f)
        if self.bffnt.krng is not None:
            self._write_krng(f)
        file_size = f.tell()
        tglp_section_size = cwdh_start - tglp_start
        f.seek(tglp_start)
        self._write_tglp_with_offset(f, texture_data_start, tglp_section_size)
        f.seek(finf_start)
        self._write_finf(f, tglp_start + 8, cwdh_start + 8, cmap_start + 8)
        f.seek(header_start)
        self._write_header(f, file_size)

    def _write_header_placeholder(self, f: BinaryIO) -> None:
        """Write header with placeholder values."""
        f.write(bytes(self.bffnt.header.header_size))

    def _write_header(self, f: BinaryIO, file_size: int) -> None:
        """Write the FFNT header with correct values."""
        header = self.bffnt.header
        self._write_magic(f, header.magic)
        f.write(struct.pack('>H', header.bom))
        self._write_u16(f, header.header_size)
        self._write_u32(f, header.version)
        self._write_u32(f, file_size)
        self._write_u16(f, header.section_count)
        self._write_u16(f, 0)

    def _write_finf_placeholder(self, f: BinaryIO) -> None:
        """Write FINF with placeholder for offsets."""
        self._write_magic(f, 'FINF')
        f.write(bytes(self.bffnt.finf.section_size - 4))

    def _write_finf(self, f: BinaryIO, tglp_offset: int, cwdh_offset: int, cmap_offset: int) -> None:
        """Write the FINF section with correct offsets."""
        finf = self.bffnt.finf
        self._write_magic(f, 'FINF')
        self._write_u32(f, finf.section_size)
        self._write_u8(f, finf.font_type)
        self._write_u8(f, finf.height)
        self._write_u8(f, finf.width)
        self._write_u8(f, finf.ascent)
        self._write_u16(f, finf.line_feed)
        self._write_u16(f, finf.alter_char_index)
        self._write_s8(f, finf.default_left)
        self._write_u8(f, finf.default_glyph_width)
        self._write_u8(f, finf.default_char_width)
        self._write_u8(f, finf.char_encoding)
        self._write_u32(f, tglp_offset)
        self._write_u32(f, cwdh_offset)
        self._write_u32(f, cmap_offset)

    def _write_tglp_placeholder(self, f: BinaryIO) -> None:
        """
        Write the TGLP section header with placeholder for data offset.
        """
        tglp = self.bffnt.tglp
        self._write_magic(f, 'TGLP')
        self._write_u32(f, 0)
        self._write_u8(f, tglp.cell_width)
        self._write_u8(f, tglp.cell_height)
        self._write_u8(f, tglp.sheet_count)
        self._write_u8(f, tglp.max_char_width)
        self._write_u32(f, tglp.sheet_size)
        self._write_u16(f, tglp.baseline)
        self._write_u16(f, tglp.texture_format.value)
        self._write_u16(f, tglp.cells_per_row)
        self._write_u16(f, tglp.cells_per_column)
        self._write_u16(f, tglp.sheet_width)
        self._write_u16(f, tglp.sheet_height)
        self._write_u32(f, 0)

    def _write_tglp_with_offset(self, f: BinaryIO, sheet_data_offset: int, section_size: int) -> None:
        """
        Write the TGLP section header with correct data offset and section size.
        
        Args:
            sheet_data_offset: Absolute file position of sheet data
            section_size: Total size of TGLP section including texture data
        """
        tglp = self.bffnt.tglp
        self._write_magic(f, 'TGLP')
        self._write_u32(f, section_size)
        self._write_u8(f, tglp.cell_width)
        self._write_u8(f, tglp.cell_height)
        self._write_u8(f, tglp.sheet_count)
        self._write_u8(f, tglp.max_char_width)
        self._write_u32(f, tglp.sheet_size)
        self._write_u16(f, tglp.baseline)
        self._write_u16(f, tglp.texture_format.value)
        self._write_u16(f, tglp.cells_per_row)
        self._write_u16(f, tglp.cells_per_column)
        self._write_u16(f, tglp.sheet_width)
        self._write_u16(f, tglp.sheet_height)
        self._write_u32(f, sheet_data_offset)

    def _write_cwdh_chain(self, f: BinaryIO) -> None:
        """Write all CWDH sections as a linked list."""
        cwdh_list = self.bffnt.cwdh_list
        for i, cwdh in enumerate(cwdh_list):
            section_start = f.tell()
            self._write_magic(f, 'CWDH')
            section_size_pos = f.tell()
            self._write_u32(f, 0)
            self._write_u16(f, cwdh.first_index)
            self._write_u16(f, cwdh.last_index)
            next_offset_pos = f.tell()
            self._write_u32(f, 0)
            for entry in cwdh.entries:
                self._write_s8(f, entry.left)
                self._write_u8(f, entry.glyph_width)
                self._write_u8(f, entry.char_width)
            self._align(f, 4)
            section_end = f.tell()
            section_size = section_end - section_start
            f.seek(section_size_pos)
            self._write_u32(f, section_size)
            f.seek(section_end)
            if i < len(cwdh_list) - 1:
                current_end = f.tell()
                next_section_start = current_end + 8
                f.seek(next_offset_pos)
                self._write_u32(f, next_section_start)
                f.seek(current_end)

    def _write_cmap_chain(self, f: BinaryIO) -> None:
        """Write all CMAP sections as a linked list."""
        cmap_list = self.bffnt.cmap_list
        is_nx = self.bffnt.header.platform == PlatformType.NX
        for i, cmap in enumerate(cmap_list):
            section_start = f.tell()
            self._write_magic(f, 'CMAP')
            section_size_pos = f.tell()
            self._write_u32(f, 0)
            if is_nx:
                self._write_u32(f, cmap.code_begin)
                self._write_u32(f, cmap.code_end)
            else:
                self._write_u16(f, cmap.code_begin)
                self._write_u16(f, cmap.code_end)
            self._write_u16(f, cmap.mapping_type.value)
            self._write_u16(f, 0)
            next_offset_pos = f.tell()
            self._write_u32(f, 0)
            if cmap.mapping_type == CMAPType.DIRECT and isinstance(cmap.mapping_data, CMAPDirect):
                self._write_u16(f, cmap.mapping_data.offset)
            elif cmap.mapping_type == CMAPType.TABLE and isinstance(cmap.mapping_data, CMAPTable):
                for idx in cmap.mapping_data.table:
                    self._write_s16(f, idx)
            elif cmap.mapping_type == CMAPType.SCAN and isinstance(cmap.mapping_data, CMAPScan):
                self._write_u16(f, len(cmap.mapping_data.entries))
                if is_nx:
                    self._write_u16(f, 0)
                for char_code, glyph_index in cmap.mapping_data.entries:
                    if is_nx:
                        self._write_u32(f, char_code)
                        self._write_s16(f, glyph_index)
                        self._write_u16(f, 0)
                    else:
                        self._write_u16(f, char_code)
                        self._write_s16(f, glyph_index)
            self._align(f, 4)
            section_end = f.tell()
            section_size = section_end - section_start
            f.seek(section_size_pos)
            self._write_u32(f, section_size)
            f.seek(section_end)
            if i < len(cmap_list) - 1:
                current_end = f.tell()
                next_section_start = current_end + 8
                f.seek(next_offset_pos)
                self._write_u32(f, next_section_start)
                f.seek(current_end)

    def _write_texture_data(self, f: BinaryIO) -> None:
        """Write texture sheet data."""
        for sheet_data in self.bffnt.tglp.sheet_data:
            f.write(sheet_data)

    def _write_krng(self, f: BinaryIO) -> None:
        """Write KRNG (kerning) section."""
        krng = self.bffnt.krng
        if krng is None:
            return
        section_start = f.tell()
        self._write_magic(f, 'KRNG')
        self._write_u32(f, krng.section_size)
        f.write(krng.data)

def _build_char_map_from_cmap(cmap_list: List[CMAP]) -> Dict[int, int]:
    """Build char_map from CMAP structures."""
    char_map = {}
    for cmap in cmap_list:
        if cmap.mapping_type == CMAPType.DIRECT and isinstance(cmap.mapping_data, CMAPDirect):
            for i, code in enumerate(range(cmap.code_begin, cmap.code_end + 1)):
                glyph = cmap.mapping_data.offset + i
                if glyph >= 0:
                    char_map[code] = glyph
        elif cmap.mapping_type == CMAPType.TABLE and isinstance(cmap.mapping_data, CMAPTable):
            for i, glyph in enumerate(cmap.mapping_data.table):
                code = cmap.code_begin + i
                if glyph >= 0:
                    char_map[code] = glyph
        elif cmap.mapping_type == CMAPType.SCAN and isinstance(cmap.mapping_data, CMAPScan):
            for code, glyph in cmap.mapping_data.entries:
                if glyph >= 0:
                    char_map[code] = glyph
    return char_map

def sync_char_map_to_cmap(bffnt: BFFNTFile) -> None:
    """
    Synchronize the char_map dictionary back to the CMAP structures.
    
    This function MODIFIES existing CMAP structures in-place rather than
    rebuilding them, to maintain compatibility with the game which expects
    the exact same CMAP structure.
    
    For updates: modifies glyph indices in existing CMAP entries
    For additions: adds new entries to the last SCAN-type CMAP, or creates one
    For deletions: marks entries as -1 (invalid)
    """
    if not bffnt.char_map:
        return
    original_char_map = _build_char_map_from_cmap(bffnt.cmap_list)
    if bffnt.char_map == original_char_map:
        return
    new_mappings = {}
    updated_mappings = {}
    deleted_codes = set()
    for code, glyph in bffnt.char_map.items():
        if code not in original_char_map:
            new_mappings[code] = glyph
        elif original_char_map[code] != glyph:
            updated_mappings[code] = glyph
    for code in original_char_map:
        if code not in bffnt.char_map:
            deleted_codes.add(code)
    for cmap in bffnt.cmap_list:
        if cmap.mapping_type == CMAPType.DIRECT and isinstance(cmap.mapping_data, CMAPDirect):
            for code in range(cmap.code_begin, cmap.code_end + 1):
                if code in updated_mappings or code in deleted_codes:
                    entries = []
                    for i, c in enumerate(range(cmap.code_begin, cmap.code_end + 1)):
                        original_glyph = cmap.mapping_data.offset + i
                        if c in deleted_codes:
                            continue
                        elif c in updated_mappings:
                            entries.append((c, updated_mappings[c]))
                            del updated_mappings[c]
                        else:
                            entries.append((c, original_glyph))
                    cmap.mapping_type = CMAPType.SCAN
                    cmap.mapping_data = CMAPScan(entries=entries)
                    if entries:
                        cmap.code_begin = entries[0][0]
                        cmap.code_end = entries[-1][0]
                    break
        elif cmap.mapping_type == CMAPType.TABLE and isinstance(cmap.mapping_data, CMAPTable):
            for i, code in enumerate(range(cmap.code_begin, cmap.code_end + 1)):
                if code in updated_mappings:
                    cmap.mapping_data.table[i] = updated_mappings[code]
                    del updated_mappings[code]
                elif code in deleted_codes:
                    cmap.mapping_data.table[i] = -1
        elif cmap.mapping_type == CMAPType.SCAN and isinstance(cmap.mapping_data, CMAPScan):
            new_entries = []
            for code, glyph in cmap.mapping_data.entries:
                if code in deleted_codes:
                    continue
                elif code in updated_mappings:
                    new_entries.append((code, updated_mappings[code]))
                    del updated_mappings[code]
                else:
                    new_entries.append((code, glyph))
            cmap.mapping_data.entries = new_entries
            if new_entries:
                cmap.code_begin = min((e[0] for e in new_entries))
                cmap.code_end = max((e[0] for e in new_entries))
    if new_mappings:
        codes_added_to_table = set()
        for cmap in bffnt.cmap_list:
            if cmap.mapping_type == CMAPType.TABLE and isinstance(cmap.mapping_data, CMAPTable):
                for code, glyph in list(new_mappings.items()):
                    if cmap.code_begin <= code <= cmap.code_end:
                        idx = code - cmap.code_begin
                        if 0 <= idx < len(cmap.mapping_data.table):
                            cmap.mapping_data.table[idx] = glyph
                            codes_added_to_table.add(code)
        for code in codes_added_to_table:
            del new_mappings[code]
    if new_mappings:
        scan_cmap = None
        for cmap in reversed(bffnt.cmap_list):
            if cmap.mapping_type == CMAPType.SCAN and isinstance(cmap.mapping_data, CMAPScan):
                scan_cmap = cmap
                break
        if scan_cmap is None:
            entries = sorted(new_mappings.items())
            scan_cmap = CMAP(section_size=0, code_begin=entries[0][0], code_end=entries[-1][0], mapping_type=CMAPType.SCAN, next_offset=0, mapping_data=CMAPScan(entries=entries))
            bffnt.cmap_list.append(scan_cmap)
        else:
            current_entries = list(scan_cmap.mapping_data.entries)
            for code, glyph in new_mappings.items():
                current_entries.append((code, glyph))
            current_entries.sort(key=lambda x: x[0])
            scan_cmap.mapping_data.entries = current_entries
            scan_cmap.code_begin = min((e[0] for e in current_entries))
            scan_cmap.code_end = max((e[0] for e in current_entries))

def save_bffnt(bffnt: BFFNTFile, output_path: str) -> None:
    """
    Convenience function to save a BFFNT file.
    
    Args:
        bffnt: BFFNT file structure to save
        output_path: Path to save the file
    """
    sync_char_map_to_cmap(bffnt)
    writer = BFFNTWriter(bffnt)
    writer.write(output_path)

def update_bffnt_textures(bffnt: BFFNTFile, new_bntx_data: bytes, num_sheets: int=None) -> None:
    """
    Update the texture data in a BFFNT file.
    
    For Switch (NX) platform, the BNTX blob is divided into num_sheets parts,
    each of size (total_size / num_sheets). This matches how the original
    format stores the data and how Switch Toolbox handles it.
    
    Args:
        bffnt: BFFNT file to modify
        new_bntx_data: New BNTX texture data (complete blob)
        num_sheets: Number of texture sheets in the BNTX array
    """
    if num_sheets is None or num_sheets < 1:
        num_sheets = bffnt.tglp.sheet_count if bffnt.tglp.sheet_count > 0 else 1
    total_size = len(new_bntx_data)
    sheet_size = total_size // num_sheets
    sheet_data_list = []
    offset = 0
    for i in range(num_sheets):
        chunk = new_bntx_data[offset:offset + sheet_size]
        sheet_data_list.append(chunk)
        offset += sheet_size
    if offset < total_size:
        sheet_data_list[-1] = sheet_data_list[-1] + new_bntx_data[offset:]
        sheet_size = len(sheet_data_list[0])
    bffnt.tglp.sheet_data = sheet_data_list
    bffnt.tglp.sheet_size = sheet_size
    bffnt.tglp.sheet_count = num_sheets
