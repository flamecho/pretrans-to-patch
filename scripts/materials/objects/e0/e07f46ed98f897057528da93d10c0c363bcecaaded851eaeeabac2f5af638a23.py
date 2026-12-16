"""Bake the approved B weight into the v0.1.4 native font only."""
import argparse
import collections
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import texture2ddecoder
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont

from build_full_font import block_pixels, han, keep_palette_encode
from make_font_preview import FONTS, RASTER_EM, SUPERSAMPLE, encode_blocks, independent_decode
from native_font import NativeFont
from preview_horizontal_weight import FINAL_ALPHA_CUTOFF, raster_horizontal
from project_io import REPORT, WORK, progress, save_json, sha


ROOT = WORK / "analysis/fontweight_v015"
OUT = WORK / "build/fontweight_v015/font"


def inputs():
    approval = json.loads((ROOT / "approval.json").read_text(encoding="utf-8"))
    assert approval["selected"] == "B" and approval["appearance_approved"]
    original = NativeFont((WORK / "build/font/main.bffnt").read_bytes())
    assert sha(original.data) == "c393bd0ec75253150f928bfc763f900718273875fa8c0a01b9a307908abf385f"
    approved = NativeFont(Path(approval["approved_sample_font"]).read_bytes())
    assert sha(approved.data) == approval["approved_sample_font_sha256"]
    assert approved.cmap == original.cmap and approved.metrics == original.metrics
    legacy_audit = json.loads((WORK / "build/font/glyphs.json").read_text(encoding="utf-8"))
    fits = {c: record["horizontal_ink_fit"] for c, record in legacy_audit.items() if record["horizontal_ink_fit"]}
    assert len(fits) == 18 and all(fit == [57, 56] for fit in fits.values())
    face_path = FONTS / "SourceHanSerifSC-Bold.otf"
    assert sha(face_path.read_bytes()) == "706b8c0de2deff6cbc0c87e2cdedfd33a78b7ffd76cebb4549012f197ba611fe"
    face = ImageFont.truetype(str(face_path), RASTER_EM * SUPERSAMPLE)
    sample_chars = set(approval["approved_sample_characters"])
    targets = sorted((c for c in original.cmap if han(c) and c not in sample_chars), key=ord)
    source_cmap = TTFont(face_path).getBestCmap()
    assert not [c for c in targets if ord(c) not in source_cmap]
    return approval, original, approved, fits, face, targets


def raster_one(face, char, native, fits):
    if char not in fits:
        return raster_horizontal(face, char, native, 5)
    source_width, target_width = fits[char]
    metric = native.metrics[native.cmap[char]]
    proxy = SimpleNamespace(cell_w=native.cell_w + 8, cell_h=native.cell_h,
                            cmap=native.cmap, metrics={native.cmap[char]: (metric[0], source_width, metric[2])})
    mask, audit = raster_horizontal(face, char, proxy, 5)
    fitted = mask.crop((0, 0, source_width, native.cell_h)).resize((target_width, native.cell_h), Image.Resampling.LANCZOS)
    fitted = fitted.point(lambda value: 0 if value <= FINAL_ALPHA_CUTOFF else value)
    assert fitted.getbbox() and fitted.getbbox()[2] <= metric[1]
    audit.update(horizontal_fit_retained_from_baseline=[source_width, target_width],
                 raster_sha256=sha(fitted.tobytes()), metric_unchanged=list(metric))
    return fitted, audit


def preflight():
    approval, original, approved, fits, face, targets = inputs()
    OUT.mkdir(parents=True, exist_ok=False)
    array = np.lib.format.open_memmap(OUT / "rasters.npy", mode="w+", dtype=np.uint8,
                                      shape=(len(targets), original.cell_h, original.cell_w))
    records, failures = {}, []
    progress(f"B方案完整字形预检开始：{len(targets)}个汉字重新栅格化，{len(approval['approved_sample_characters'])}个批准样本锁定；沿用18个原有57→56像素的水平适配，所有原生度量保持。")
    for i, c in enumerate(targets):
        try:
            mask, audit = raster_one(face, c, original, fits)
            array[i] = np.asarray(mask)
            records[c] = audit
        except AssertionError as error:
            failures.append({"char": c, "index": i, "error": repr(error)})
        if (i + 1) % 256 == 0 or i == len(targets) - 1:
            array.flush()
            save_json(OUT / "raster_progress.json", {"completed": i + 1, "total": len(targets), "failures": failures})
            progress(f"B完整字形预检{i + 1}/{len(targets)}，已发现{len(failures)}项需复核边界；源轮廓栅格及现有度量核对中。")
    result = {"baseline_font_sha256": sha(original.data), "approved_sample_font_sha256": sha(approved.data),
              "approval_sha256": sha((ROOT / "approval.json").read_bytes()),
              "targets": targets, "raster_shape": list(array.shape), "glyphs": records,
              "failures": failures, "passed": not failures,
              "retained_original_horizontal_fits": fits, "runtime_tested": False}
    array.flush()
    save_json(OUT / "raster_audit.json", result)
    save_json(ROOT / "raster_preflight.json", {k: v for k, v in result.items() if k not in ("targets", "glyphs")})
    if failures:
        raise RuntimeError(f"{len(failures)} glyph geometry cases require review; full native font not written")
    progress("B方案完整源轮廓预检通过，所有待绘制字形均满足原生字格与度量，开始BC4重封装。")


def bake():
    approval, original, approved, fits, face, targets = inputs()
    audit = json.loads((OUT / "raster_audit.json").read_text(encoding="utf-8"))
    assert audit["passed"] and not audit["failures"] and audit["targets"] == targets
    assert audit["baseline_font_sha256"] == sha(original.data)
    array = np.load(OUT / "rasters.npy", mmap_mode="r")
    assert list(array.shape) == audit["raster_shape"]
    per_layer = collections.defaultdict(list)
    for j, c in enumerate(targets):
        assert sha(array[j].tobytes()) == audit["glyphs"][c]["raster_sha256"]
        per_layer[original.cmap[c] // (original.cols * original.rows)].append((c, j))
    data = bytearray(approved.data)
    layer_audit = []
    for layer in range(original.sheets):
        before_image = approved.sheet(layer)
        image = before_image.copy()
        lock = np.ones((original.tex_h, original.tex_w), dtype=np.uint8)
        for c, j in per_layer[layer]:
            slot = original.cmap[c] % (original.cols * original.rows)
            y, x = divmod(slot, original.cols)
            x, y = 1 + x * (original.cell_w + 1), 1 + y * (original.cell_h + 1)
            image.paste(Image.fromarray(array[j]), (x, y))
            lock[y:y + original.cell_h, x:x + original.cell_w] = 0
        before, after = block_pixels(before_image), block_pixels(image)
        protected = block_pixels(Image.fromarray(lock)).astype(bool)
        dirty = np.any(before != after, axis=1)
        free, boundary = dirty & ~protected.any(axis=1), dirty & protected.any(axis=1)
        encoded = np.frombuffer(approved.linear_bc4(layer), np.uint8).reshape(-1, 8).copy()
        encoded[free] = encode_blocks(after[free])
        encoded[boundary] = keep_palette_encode(after[boundary], encoded[boundary], protected[boundary])
        if dirty.any():
            decoded = independent_decode(encoded[dirty])
            assert np.array_equal(decoded[protected[dirty]], before[dirty][protected[dirty]])
            extension = np.frombuffer(texture2ddecoder.decode_bc4(encoded[dirty].tobytes(), 4 * int(dirty.sum()), 4), np.uint8)
            extension = extension.reshape(4, int(dirty.sum()), 4, 4)[:, :, :, 2].transpose(1, 0, 2).reshape(-1, 16)
            assert np.array_equal(decoded, extension)
            start = original.bntx_off + original.pixel_off + layer * original.layer_size
            for offset, block in zip(original.offsets.reshape(-1)[dirty], encoded[dirty]):
                data[start + int(offset):start + int(offset) + 8] = block.tobytes()
        layer_audit.append({"layer": layer, "dirty_blocks": int(dirty.sum()), "protected_boundary_blocks": int(boundary.sum()),
                            "protected_pixels_exact": True, "independent_decoders_equal": True})
        if layer % 4 == 3 or layer == original.sheets - 1:
            progress(f"B完整字库已封装{layer + 1}/{original.sheets}层；批准样本、英数字、标点及非目标字形边界逐像素锁定。")
    path = OUT / "main.bffnt"
    assert not path.exists()
    with path.open("xb") as handle:
        handle.write(data)
    final = NativeFont(path.read_bytes())
    assert final.cmap == original.cmap and final.metrics == original.metrics
    assert len(final.data) == len(original.data)
    pixel_start = original.bntx_off + original.pixel_off
    pixel_end = pixel_start + original.image_size
    assert final.data[:pixel_start] == original.data[:pixel_start]
    assert final.data[pixel_end:] == original.data[pixel_end:]
    sample_results, unchanged, changed = {}, 0, 0
    target_set = set(targets)
    for c in final.cmap:
        glyph = final.glyph(c)
        if c in approval["approved_sample_characters"]:
            assert glyph.tobytes() == approved.glyph(c).tobytes(), (c, "approved sample changed")
            sample_results[c] = {"decoded_sha256": sha(glyph.tobytes()), "metric": list(final.metrics[final.cmap[c]])}
        elif c not in target_set:
            assert glyph.tobytes() == original.glyph(c).tobytes(), (c, "untargeted glyph changed")
            unchanged += 1
        if han(c):
            box = glyph.getbbox()
            assert box and box[2] <= final.metrics[final.cmap[c]][1], (c, "decoded quad clipping", box)
        changed += glyph.tobytes() != original.glyph(c).tobytes()
    required = set((WORK / "build/font/required_characters.txt").read_text(encoding="utf-8"))
    assert not required - final.cmap.keys()
    result = {"passed": True, "version": "0.1.5", "font_file": str(path), "sha256": sha(data), "bytes": len(data),
              "baseline_font_sha256": sha(original.data), "approved_sample_font_sha256": sha(approved.data),
              "approval": approval, "rerasterized_glyphs": len(targets), "changed_glyphs": changed,
              "approved_sample_count": len(sample_results), "approved_sample_glyphs": sample_results,
              "untargeted_glyphs_exact": unchanged, "all_mappings_and_metrics_unchanged": True,
              "non_texture_font_bytes_exact": True, "native": final.summary(), "required_character_count": len(required),
              "missing_required_characters": [], "decoded_glyph_clipping_errors": [], "bc4_layers": layer_audit,
              "baseline_horizontal_fits_retained": fits, "runtime_tested": False}
    save_json(OUT / "font_audit.json", result)
    save_json(ROOT / "font_audit.json", result)
    save_json(REPORT / "横画加粗_B完整字库核验.json", result)
    progress(f"B完整字库回读通过：{len(final.cmap)}映射、{len(required)}所需字符无缺字；{len(sample_results)}个批准样本像素和度量与B小样相等，其他保留字形及非纹理字节不变。")
    print(json.dumps({k: v for k, v in result.items() if k not in ("approved_sample_glyphs", "bc4_layers", "native", "approval", "baseline_horizontal_fits_retained")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bake", action="store_true")
    args = parser.parse_args()
    bake() if args.bake else preflight()
