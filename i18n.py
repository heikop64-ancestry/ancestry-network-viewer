"""Local, source-based translations. GEDCOM values are never translated."""
import json
from pathlib import Path

_ENGLISH = json.loads(Path(__file__).with_name('translations_en.json').read_text(encoding='utf-8'))
_language = 'de'


def language():
    return _language


def set_language(code):
    global _language
    if code not in ('de', 'en'):
        raise ValueError('Unsupported language')
    _language = code


def tr(source, *values):
    """Translate a source template, then insert unchanged data values."""
    text = _ENGLISH.get(source, source) if _language == 'en' else source
    if _language == 'en' and text == source and source.endswith(':'):
        text = _ENGLISH.get(source[:-1], source[:-1]) + ':'
    return text.format(*values) if values else text


def source_text(text):
    """Recover a static source label when recording live UI bindings."""
    if text in _ENGLISH:
        return text
    if text.endswith(':') and text[:-1] in _ENGLISH:
        return text
    return next((source for source, english in _ENGLISH.items() if english == text), None)
