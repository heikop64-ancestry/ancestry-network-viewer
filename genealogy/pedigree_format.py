"""Localized presentation of pedigree coefficients."""
from i18n import language, tr


UNAVAILABLE = 'n/a'
PEDIGREE_DECIMAL_PLACES = range(5)
DEFAULT_PEDIGREE_DECIMAL_PLACES = 3
_decimal_places = DEFAULT_PEDIGREE_DECIMAL_PLACES


def pedigree_decimal_places():
    return _decimal_places


def set_pedigree_decimal_places(places):
    global _decimal_places
    if places not in PEDIGREE_DECIMAL_PLACES:
        raise ValueError('Pedigree precision must be between 0 and 4')
    _decimal_places = places


def pedigree_percentage_digits(coefficient, *, decimal_places=None):
    places = _decimal_places if decimal_places is None else decimal_places
    digits = f'{coefficient * 100:.{places}f}'
    if places:
        digits = digits.rstrip('0').rstrip('.')
        if digits == '0':
            digits = '0.0'
    return digits.replace('.', ',') if language() == 'de' else digits


def pedigree_coefficient(result):
    if result is None or result.partial and result.coefficient == 0:
        return None
    return result.coefficient


def pedigree_percentage(result, *, include_unit=True, decimal_places=None):
    if pedigree_coefficient(result) is None:
        return UNAVAILABLE
    digits = pedigree_percentage_digits(result.coefficient, decimal_places=decimal_places)
    if include_unit:
        return tr('{0} % (Teilwert)' if result.partial else '{0} %', digits)
    return tr('{0} (Teilwert)', digits) if result.partial else digits
