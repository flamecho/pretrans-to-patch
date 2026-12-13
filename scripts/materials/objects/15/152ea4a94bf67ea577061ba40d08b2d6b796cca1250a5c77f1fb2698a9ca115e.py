raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
CHARACTER_NAME_TRANSLATIONS = _ptp_config.value('character_name_translations_bc924dc96a')
NAME_REPLACEMENTS = _ptp_config.value('name_replacements_376f166ba8')
JAPANESE_SIMPLIFICATIONS = str.maketrans(_ptp_config.value('text_mapping_2d4d8cbca1'))

def translate_name(source):
    if not source:
        return source
    if source in CHARACTER_NAME_TRANSLATIONS:
        return CHARACTER_NAME_TRANSLATIONS[source]
    parts = source.split('＆')
    translated_parts = []
    for part in parts:
        if part in CHARACTER_NAME_TRANSLATIONS:
            translated_parts.append(CHARACTER_NAME_TRANSLATIONS[part])
            continue
        translated = part
        for japanese, chinese in sorted(NAME_REPLACEMENTS, key=lambda replacement: len(replacement[0]), reverse=True):
            translated = translated.replace(japanese, chinese)
        translated = translated.translate(JAPANESE_SIMPLIFICATIONS)
        translated_parts.append(translated)
    return '与'.join(translated_parts)
