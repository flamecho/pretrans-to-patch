"""Explicit JSON text intake with reported unescaped-control fallback.

Does not identify visible fields, normalize strings, or write resources. Callers
must record the asset identity and classify parse failures instead of skipping
them. Byte decoding belongs to the proven container/encoding adapter.
"""
from dataclasses import dataclass
import json
from typing import Any, Iterator


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Non-JSON constant: {value}")


@dataclass(frozen=True)
class TextJson:
    value: Any
    mode: str
    strict_error: dict | None = None


def parse_text_json(text: str, *, allow_unescaped_controls: bool = False) -> TextJson:
    """Strict first; opt-in only to JSON string control-character relaxation.

    Duplicate keys, non-finite constants and other broken syntax always fail.
    The fallback preserves CR/LF/tab characters in their exact string values.
    It is appropriate only after the title's resource consumer is established.
    """
    if not isinstance(text, str):
        raise TypeError("Supply decoded text, using the proven source encoding")
    options = {"object_pairs_hook": _unique_object, "parse_constant": _reject_constant}
    try:
        return TextJson(json.loads(text, **options), "strict")
    except json.JSONDecodeError as error:
        if not allow_unescaped_controls:
            raise
        diagnostic = {"message": error.msg, "line": error.lineno,
                      "column": error.colno, "offset": error.pos}
        value = json.loads(text, strict=False, **options)
        return TextJson(value, "unescaped-controls", diagnostic)


def string_leaves(value: Any, path: tuple = ()) -> Iterator[tuple[tuple, str]]:
    """Yield string values with stable dict-key/list-index selectors, not keys.

    Results are an inventory, not a claim that every string is player-visible.
    """
    if isinstance(value, dict):
        for key, child in value.items():
            yield from string_leaves(child, (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from string_leaves(child, (*path, index))
    elif isinstance(value, str):
        yield path, value
