"""Practice questions and exact arithmetic for the study tutor."""
from dataclasses import dataclass
from fractions import Fraction
import re


@dataclass(frozen=True)
class Exercise:
    title: str
    prompt: str
    solution: Fraction


EXERCISES = {
    'somma': Exercise('Somma', 'Quanto fa 1/2 + 1/3?', Fraction(5, 6)),
    'differenza': Exercise('Differenza', 'Quanto fa 3/4 − 1/2?', Fraction(1, 4)),
    'prodotto': Exercise('Prodotto', 'Quanto fa 2/3 × 3/4?', Fraction(1, 2)),
}


def parse_answer(answer: str) -> Fraction:
    match = re.fullmatch(r'([+-]?[0-9]+)(?:\s*/\s*([+-]?[0-9]+))?', answer.strip())
    if match is None:
        raise ValueError('Expected an integer or a fraction')
    numerator, denominator = match.groups()
    return Fraction(int(numerator), int(denominator or '1'))
