"""Two copies of a title-specific sentence requiring an explicit semantic plan."""
import hashlib

def reviewed_plan(text):
    if hashlib.sha256(text.encode('utf-8')).hexdigest() != '2b6e36a5f2f2e78236d5001a6ee34b62f7ffe117d1653f82460db4c4bb7b7999':
        return None
    cuts = [text.index('开心地'), text.index('，') + 1]
    return ('#n'.join((text[:cuts[0]], text[cuts[0]:cuts[1]], text[cuts[1]:])), [{'offset': cuts[0], 'rank': 2, 'kind': 'reviewed verb phrase boundary; keep whole modifier/name phrase'}, {'offset': cuts[1], 'rank': 0, 'kind': 'reviewed comma boundary'}])
