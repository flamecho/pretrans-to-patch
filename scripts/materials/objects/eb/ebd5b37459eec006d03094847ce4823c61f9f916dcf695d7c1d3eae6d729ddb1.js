// CHD v5 (zstd) -> ISO  : 完整实现 map 解码（Huffman RLE pass1 + 位流 pass2）与 hunk 还原
const fs = require('fs');
const zlib = require('zlib');

const FILE = process.argv[2];
const OUT = process.argv[3];

const fdr = fs.openSync(FILE, 'r');
function rd(pos, n) { const b = Buffer.alloc(n); fs.readSync(fdr, b, 0, n, Number(pos)); return b; }
const be = (b, o, n) => { let v = 0n; for (let i = 0; i < n; i++) v = (v << 8n) | BigInt(b[o + i]); return Number(v); };

const hdr = rd(0, 124);
const hunkbytes = be(hdr, 56, 4), unitbytes = be(hdr, 60, 4);
const logical = be(hdr, 32, 8), mapoffset = be(hdr, 40, 8), metaoffset = be(hdr, 48, 8);
const hunkcount = Math.floor(logical / hunkbytes);
console.log({ hunkbytes, unitbytes, logical, mapoffset, metaoffset, hunkcount });

const mh = rd(mapoffset, 16);
const mapbytes = be(mh, 0, 4), firstoffs = be(mh, 4, 6), mapcrc = be(mh, 10, 2);
const lengthbits = mh[12], selfbits = mh[13], parentbits = mh[14];
console.log({ mapbytes, firstoffs, mapcrc: mapcrc.toString(16), lengthbits, selfbits, parentbits });

const mz = rd(mapoffset + 16, mapbytes);

class BS {
  constructor(buf) { this.b = buf; this.pos = 0; }
  peek(n) { let v = 0; for (let i = 0; i < n; i++) { const p = this.pos + i; v = v * 2 + ((this.b[p >> 3] >> (7 - (p & 7))) & 1); } return v; }
  read(n) { const v = this.peek(n); this.pos += n; return v; }
  remove(n) { this.pos += n; }
}

const MAXBITS = 8, NUMCODES = 16;
const lens = new Uint8Array(NUMCODES);
{
  const bs = new BS(mz);
  const nb = 4;
  let cur = 0;
  while (cur < NUMCODES) {
    let n = bs.read(nb);
    if (n !== 1) lens[cur++] = n;
    else {
      n = bs.read(nb);
      if (n === 1) lens[cur++] = n;
      else { let rep = bs.read(nb) + 3; while (rep-- > 0) lens[cur++] = n; }
    }
  }
  console.log('tree consumed bytes(bits)', bs.pos, 'lens hist', Array.from({ length: 18 }, (_, i) => lens.filter(x => x === i).length).join(','));
}

// canonical codes
const bithisto = new Array(34).fill(0);
for (const l of lens) bithisto[l]++;
{
  let curstart = 0;
  for (let codelen = 32; codelen > 0; codelen--) {
    const nextstart = (curstart + bithisto[codelen]) >> 1;
    bithisto[codelen] = curstart;
    curstart = nextstart;
  }
}
const codes = new Int32Array(NUMCODES);
for (let i = 0; i < NUMCODES; i++) if (lens[i] > 0) codes[i] = bithisto[lens[i]]++;

// lookup table 1<<16
const LUT = new Int32Array(1 << MAXBITS).fill(-1);
for (let c = 0; c < NUMCODES; c++) {
  const n = lens[c]; if (!n) continue;
  const shift = MAXBITS - n;
  const start = codes[c] << shift, end = ((codes[c] + 1) << shift);
  if (end > LUT.length) { console.log('BAD CODE', c, codes[c], n); process.exit(1); }
  for (let i = start; i < end; i++) LUT[i] = (c << 5) | n;
}

// pass 1: types
const types = new Uint8Array(hunkcount);
let pass1pos;
{
  // re-consume tree from scratch: bitstream continues from same bs
  const bs = new BS(mz);
  const nb = 4; let cur = 0;
  while (cur < NUMCODES) {
    let n = bs.read(nb);
    if (n !== 1) cur++;
    else { n = bs.read(nb); if (n === 1) cur++; else { let rep = bs.read(nb) + 3; cur += rep; } }
  }
  pass1pos = bs.pos;
  let repcount = 0, lastcomp = 0;
  for (let i = 0; i < hunkcount; i++) {
    if (repcount > 0) { types[i] = lastcomp; repcount--; }
    else {
      const win = bs.peek(MAXBITS);
      const e = LUT[win];
      if (e < 0) { console.log('LUT miss at hunk', i); process.exit(1); }
      bs.remove(e & 31);
      const val = e >> 5;
      if (val === 7) { types[i] = lastcomp; repcount = 2 + ((() => { const w = bs.peek(MAXBITS); const x = LUT[w]; bs.remove(x & 31); return x >> 5; })()); }
      else if (val === 8) {
        types[i] = lastcomp;
        const a = (() => { const w = bs.peek(MAXBITS); const x = LUT[w]; bs.remove(x & 31); return x >> 5; })();
        const b = (() => { const w = bs.peek(MAXBITS); const x = LUT[w]; bs.remove(x & 31); return x >> 5; })();
        repcount = 2 + 16 + (a << 4) + b;
      } else { types[i] = lastcomp = val; }
    }
  }
  const hist = {};
  for (const t of types) hist[t] = (hist[t] || 0) + 1;
  console.log('pass1 end bit', bs.pos, 'type hist', hist);
  // pass2
  const rawmap = Buffer.alloc(hunkcount * 12);
  let curoffset = firstoffs, last_self = 0, last_parent = 0;
  for (let i = 0; i < hunkcount; i++) {
    let t = types[i], offset = curoffset, length = 0, crc = 0;
    if (t <= 3) { length = bs.read(lengthbits); curoffset += length; crc = bs.read(16); }
    else if (t === 4) { length = hunkbytes; curoffset += length; crc = bs.read(16); }
    else if (t === 5) { last_self = offset = bs.read(selfbits); }
    else if (t === 6) { offset = bs.read(parentbits); last_parent = offset; }
    else if (t === 10) { last_self++; t = 5; offset = last_self; }
    else if (t === 9) { t = 5; offset = last_self; }
    else if (t === 11) { t = 6; last_parent = offset = Math.floor(i * hunkbytes / unitbytes); }
    else if (t === 13) { last_parent += Math.floor(hunkbytes / unitbytes); t = 6; offset = last_parent; }
    else if (t === 12) { t = 6; offset = last_parent; }
    else { console.log('unknown type', t, i); process.exit(1); }
    rawmap[i * 12] = t;
    rawmap.writeUIntBE(length, i * 12 + 1, 3);
    rawmap.writeUIntBE(offset, i * 12 + 4, 6);
    rawmap.writeUIntBE(crc, i * 12 + 10, 2);
    types[i] = t;
  }
  console.log('pass2 end bit', bs.pos, 'of', mapbytes * 8);

  // crc16 over rawmap
  const TBL = [];
  for (let i = 0; i < 256; i++) { let c = i << 8; for (let k = 0; k < 8; k++) c = (c & 0x8000) ? ((c << 1) ^ 0x1021) & 0xffff : (c << 1) & 0xffff; TBL.push(c); }
  function crc16(buf, init = 0xffff) { let c = init; for (const b of buf) c = ((c << 8) & 0xffff) ^ TBL[((c >> 8) ^ b) & 0xff]; return c; }
  console.log('mapcrc computed', crc16(rawmap).toString(16), 'expected', mapcrc.toString(16));

  // ---- extract ISO ----
  const fdw = fs.openSync(OUT, 'w');
  const fdrw = fs.openSync(OUT, 'r+');
  let written = 0;
  let crcbad = 0, selfBad = 0;
  const hunkbuf = Buffer.alloc(hunkbytes);
  for (let i = 0; i < hunkcount; i++) {
    const t = rawmap[i * 12];
    const length = be(rawmap, i * 12 + 1, 3);
    const offset = be(rawmap, i * 12 + 4, 6);
    const crc = be(rawmap, i * 12 + 10, 2);
    let data;
    if (t === 0) {
      const comp = rd(offset, length);
      try { data = zlib.zstdDecompressSync(comp); } catch (e) { console.log('zstd fail hunk', i, e.message); process.exit(1); }
      if (data.length !== hunkbytes) { console.log('len mismatch hunk', i, data.length); process.exit(1); }
    } else if (t === 4) {
      data = rd(offset, length);
    } else if (t === 5) {
      const srcpos = offset * unitbytes;   // 逻辑偏移
      if (srcpos + hunkbytes > written) { selfBad++; data = Buffer.alloc(hunkbytes); }
      else { data = Buffer.alloc(hunkbytes); fs.readSync(fdrw, data, 0, hunkbytes, srcpos); }
    } else { console.log('type not supported', t); process.exit(1); }
    if (crc16(data) !== crc) crcbad++;
    fs.writeSync(fdw, data, 0, hunkbytes);
    written += hunkbytes;
  }
  console.log('written', written, 'crcbad', crcbad, 'selfForward', selfBad);
  fs.closeSync(fdw); fs.closeSync(fdrw);
}
