"""Create a version-locked delta only from final, independently checked images."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
from pathlib import Path
from miyako_delta import create_delta
from miyako_iso_patcher import APP_TITLE, SOURCE_IDENTITY

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--target', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--source-identity', required=True, type=Path)
    parser.add_argument('--block-size', type=int, default=65536)
    parser.add_argument('--release-ready', action='store_true', help='Use only after final resources and ISO have been frozen and independently verified')
    args = parser.parse_args()
    if args.manifest.exists() or args.output.exists():
        raise FileExistsError('Keep previous candidates; select new output and manifest paths')
    identity = json.loads(args.source_identity.read_text(encoding='utf-8-sig'))
    expected = {'size': identity['iso_size'], 'sha256': identity['iso_sha256'].lower()}
    if expected != SOURCE_IDENTITY:
        raise ValueError('The supplied source identity is not this Miyako PSP source')
    if not args.manifest.parent.is_dir() or args.manifest.parent.resolve() != args.output.parent.resolve():
        raise ValueError('Manifest and delta must use the same existing staging folder')
    result = create_delta(args.source, args.target, args.output, block_size=args.block_size, expected_source=expected)
    result.update({'title': APP_TITLE, 'release_ready': bool(args.release_ready), 'scope': "Delta only; requires the user's exact original ISO. Does not contain a full game image.", 'font_licenses_added_during_exe_build': True})
    with args.manifest.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
