"""Localized presentation of pedigree coefficients."""
from i18n import language, tr


UNAVAILABLE = 'n/a'


def pedigree_percentage_digits(coefficient):
    digits = f'{coefficient * 100:.3f}'.rstrip('0').rstrip('.')
    if digits == '0':
        digits = '0.0'
    return digits.replace('.', ',') if language() == 'de' else digits


def pedigree_coefficient(result):
    if result is None or result.partial and result.coefficient == 0:
        return None
    return result.coefficient


def pedigree_percentage(result, *, include_unit=True):
    if pedigree_coefficient(result) is None:
        return UNAVAILABLE
    digits = pedigree_percentage_digits(result.coefficient)
    if include_unit:
        return tr('{0} % (Teilwert)' if result.partial else '{0} %', digits)
    return tr('{0} (Teilwert)', digits) if result.partial else digits
