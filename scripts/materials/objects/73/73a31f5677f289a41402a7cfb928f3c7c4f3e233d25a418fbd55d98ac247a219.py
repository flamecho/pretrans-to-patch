"""Guarded source edits; do not rebuild a release before typography approval."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import subprocess
from revision_support import BASE, WORK, save, progress
from extract_and_match import decode
from build_ui_resources import encode_like, PLACES
METHOD = 'function ResolveMessageTokens(src){\nvar result="";var cursor=0;var close;var key;var value;\nwhile(cursor<src.length){\nif(src.charAt(cursor)!="["){result+=src.charAt(cursor);cursor++;continue;}\nclose=cursor+1;key="";\nwhile(close<src.length && src.charAt(close)!="]"){key+=src.charAt(close);close++;}\nif(close>=src.length){result+=src.charAt(cursor);cursor++;continue;}\nvalue=void;\nif(key=="firstname"){value=f[F_FIRST_NAME];}\nelse if(key=="familyname"){value=f[F_FAMILY_NAME];}\nelse{value=this.tagParams[key];}\nif(value===void){result+="["+key+"]";}\nelse{result+=""+value;}\ncursor=close+1;\n}\nreturn result;\n}'.replace('\n', '')

def main():
    out = WORK / 'prepared_native'
    out.mkdir(exist_ok=True)
    path = BASE / 'translated_native/system.cpk/ShortScenario.tjs'
    raw = path.read_bytes()
    text = decode(raw)
    before = 'msgText=msgText.replace(/\\[firstname\\]/,f[F_FIRST_NAME]);msgText=msgText.replace(/\\[familyname\\]/,f[F_FAMILY_NAME]);var tags=ExtractTagName(msgText);for(i=0;i<tags.count;i++){if(this.tagParams[tags[i]] !==void){msgText=msgText.replace(new RegExp("\\\\["+tags[i]+"\\\\]"),this.tagParams[tags[i]]);}}'
    assert text.count(before) == 1
    anchor = 'function ShortScenario(w,p,uses,tp)'
    assert text.count(anchor) == 1
    revised = text.replace(before, 'msgText=this.ResolveMessageTokens(msgText);', 1)
    revised = revised.replace(anchor, METHOD + anchor, 1)
    target = out / 'system.cpk/ShortScenario.tjs'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encode_like(raw, revised))
    name_path = BASE / 'translated_native/system.cpk/InputNamePanel.tjs'
    name_raw = name_path.read_bytes()
    name_text = decode(name_raw)
    name_revised = name_text
    for old, new in [('drawText(178,42,"＝",', 'drawText(178,42,"·",'), ('this.inputName[0]+"＝"+this.inputName[1]', 'this.inputName[0]+"·"+this.inputName[1]')]:
        assert name_revised.count(old) == 1
        name_revised = name_revised.replace(old, new, 1)
    assert name_revised.count('"＝"') == 1
    (out / 'system.cpk/InputNamePanel.tjs').write_bytes(encode_like(name_raw, name_revised))
    relation_path = BASE / 'translated_native/system_resident.cpk/relatename_image.csv'
    relation_raw = relation_path.read_bytes()
    relation_text = decode(relation_raw)
    assert relation_text.count('name_o_hime,船') == 1
    relation_text = relation_text.replace(_ptp_config.value('original_text_eaef12f643'), _ptp_config.value('replacement_text_092a8ba961'), 1)
    (out / 'system_resident.cpk').mkdir(exist_ok=True)
    (out / 'system_resident.cpk/relatename_image.csv').write_bytes(encode_like(relation_raw, relation_text))
    js = METHOD.replace('value=void;', 'value=undefined;').replace('===void', '===undefined')
    cases = []
    for stay in sorted(set(PLACES.values())):
        cases.extend([{'source': '确定选择[stay]吗？', 'stay': stay, 'first': '爱丽丝', 'last': '利德尔', 'expected': '确定选择' + stay + '吗？'}, {'source': '[stay] / [stay] [br][firstname]·[familyname]', 'stay': stay, 'first': '测试姓名甲', 'last': '测试姓名乙', 'expected': stay + ' / ' + stay + ' [br]测试姓名甲·测试姓名乙'}])
    cases += [{'source': '[br][font size="23"]未知[unknown]以及[未闭合', 'stay': '塔', 'first': '甲', 'last': '乙', 'expected': '[br][font size="23"]未知[unknown]以及[未闭合'}, {'source': '[firstname]·[familyname]', 'stay': '', 'first': '爱[br]丽', 'last': '利$1德尔', 'expected': '爱[br]丽·利$1德尔'}]
    verifier = js + '\nconst F_FIRST_NAME="first",F_FAMILY_NAME="last";let f;' + '\nconst cases=' + json.dumps(cases, ensure_ascii=False) + ';\n' + 'for(const c of cases){f={first:c.first,last:c.last};' + 'const actual=ResolveMessageTokens.call({tagParams:{stay:c.stay}},c.source);' + 'if(actual!==c.expected)throw Error(JSON.stringify({actual,expected:c.expected}));}' + 'console.log(JSON.stringify({status:"PASS",checks:cases.length,game_launched:false}));'
    check_path = WORK / 'verify_inline_tokens.js'
    check_path.write_text(verifier, encoding='utf-8')
    node = Path(_ptp_config.value('input_153d7e4f30'))
    check = subprocess.run([str(node), str(check_path)], check=True, text=True, encoding='utf-8', capture_output=True)
    token_checks = json.loads(check.stdout)
    rows = []
    edits = []
    for line in (BASE / 'text_audit/scenario_wording_frozen.jsonl').read_text('utf-8').splitlines():
        row = json.loads(line)
        old = row['target_wording']
        changed = False
        for field in ['target_wording', 'target_styled']:
            pieces = re.split('(\\[[^\\]]*\\])', row[field])
            for i in range(0, len(pieces), 2):
                pieces[i] = pieces[i].replace('＝', '·')
                assert '=' not in pieces[i], (row['id'], pieces[i])
            value = ''.join(pieces)
            assert re.findall('\\[[^\\]]*\\]', value) == re.findall('\\[[^\\]]*\\]', row[field])
            changed |= value != row[field]
            row[field] = value
            row[field + '_sha256'] = hashlib.sha256(value.encode('utf-8')).hexdigest()
        if changed:
            edits.append({'id': row['id'], 'source': row['source'], 'before': old, 'after': row['target_wording'], 'reason': 'user requested person-name separator · with fullwidth native advance'})
        rows.append(row)
    audit = WORK / 'text_audit'
    audit.mkdir(exist_ok=True)
    (audit / 'scenario_wording_frozen.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
    save(audit / 'name_separator_edits.json', edits)
    save(audit / 'inline_variable_repair.json', {'status': 'PREPARED_NOT_PACKAGED', 'source_sha256': hashlib.sha256(raw).hexdigest(), 'target_sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'source': str(path), 'target': str(target), 'old_consumer': 'ExtractTagName + RegExp replace', 'new_consumer': 'single scan of original input, dynamic names / tagParams, unknown control tags retained', 'checks': token_checks, 'isolated_shared_js_tjs_subset_only': True, 'runtime_tested': False, 'old_regex_failure_root_cause_confirmed': False, 'name_entry_display_separator_replacements': 2, 'keyboard_mathematical_equals_preserved': True, 'image_evidence_name_correction': {'resource': 'name/name_o_hime.gim', 'source_csv_label': '船', 'image_text': '姫', 'chinese': '公主'}, 'note': 'User screenshot proves literal [stay]. Regex path bypassed; exact runtime root cause remains unconfirmed.'})
    progress(f"已准备变量消费者修正：用逐字符扫描替代现有标签正则路径，{token_checks['checks']}项中文居所/重复变量/自定义姓名/原控制码保留检查通过；{len(edits)}条正文姓名等号已在独立措辞台账改为·。尚未写入发布补丁，原版及v0.1.1不改动。")
if __name__ == '__main__':
    main()
