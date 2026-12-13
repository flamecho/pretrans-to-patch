raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
CHARACTER_NAME_TRANSLATIONS = _ptp_config.value('character_name_translations_79d37fae86')
NAME_REPLACEMENTS = _ptp_config.value('name_replacements_68940a1325')
JAPANESE_SIMPLIFICATIONS = str.maketrans(_ptp_config.value('text_mapping_996f8df5b4'))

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
