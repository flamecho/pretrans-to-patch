"""Reviewed Chinese text for Tsukikage dictionary and character-book strings."""
import _ptp_source_config_e4007157ff as _ptp_config
NATIVE_BOOK_TEXT = _ptp_config.value('native_book_text_71c45545b4')
NATIVE_BOOK_TERM_RANGE = (842309, 843118)
NATIVE_BOOK_ENTRY_RANGE = (843118, 854261)
NATIVE_BOOK_PROFILE_RANGE = (854261, 857600)

def native_book_category(offset: int) -> str:
    if NATIVE_BOOK_TERM_RANGE[0] <= offset < NATIVE_BOOK_TERM_RANGE[1]:
        return 'dictionary_term'
    if NATIVE_BOOK_ENTRY_RANGE[0] <= offset < NATIVE_BOOK_ENTRY_RANGE[1]:
        return 'dictionary_entry'
    if NATIVE_BOOK_PROFILE_RANGE[0] <= offset < NATIVE_BOOK_PROFILE_RANGE[1]:
        return 'character_profile'
    raise KeyError(hex(offset))
