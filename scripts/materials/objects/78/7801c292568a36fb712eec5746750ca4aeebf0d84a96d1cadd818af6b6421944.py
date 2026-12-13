raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
import re
from project import *
parser = argparse.ArgumentParser()
parser.add_argument('--type', default='.*')
parser.add_argument('--method', default='.*')
parser.add_argument('--contains', default=None)
parser.add_argument('--list', action='store_true')
parser.add_argument('--assembly', default='Assembly-CSharp.dll')
parser.add_argument('--limit', type=int, default=None)
parser.add_argument('--fields', action='store_true')
args = parser.parse_args()
types = json.loads((WORK / 'managed_full' / f'{args.assembly}.json').read_text('utf-8-sig'))
for typ in types:
    if not re.search(args.type, typ['type'], re.I):
        continue
    if args.fields:
        print(typ['type'], typ['fields'], flush=True)
    for method in typ['methods']:
        if not re.search(args.method, method['name'], re.I):
            continue
        instructions = method['instructions'] or []
        if isinstance(instructions, dict):
            instructions = [instructions]
        if args.contains and (not any((re.search(args.contains, str(i['operand']), re.I) for i in instructions))):
            continue
        print(method['signature'], f"[0x{method['token']:08x}]", flush=True)
        if not args.list:
            for i in instructions[:args.limit]:
                print(f" {i['offset']:04x} {i['op']} {i['operand'] or ''}")
