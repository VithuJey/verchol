"""Ending removal: only a listed noun, or a listed verb of the right class, is accepted (D-18)."""

import pytest

from verchol.endings import strip
from verchol.translit import translit

NOUNS = {"காலம்", "வீடு", "மரம்", "பொருள்", "நிலை", "கருத்து", "காடு", "சொல்", "நான்"}
WEAK = {"செய்", "பாடு", "பேசு", "கொள்", "பெறு", "வா", "இறங்கு"}
STRONG = {"நட", "படி", "எதிர்பார்", "கேள்"}


def listed(stem, kind):
    return stem in {translit(w) for w in {"noun": NOUNS, "weak": WEAK, "strong": STRONG}[kind]}


@pytest.mark.parametrize("word, stem", [
    ("காலத்தில்", "காலம்"), ("வீட்டிற்கு", "வீடு"), ("மரங்களை", "மரம்"), ("பொருட்களை", "பொருள்"),
    ("நிலையைக்", "நிலை"), ("கருத்துக்களைக்", "கருத்து"), ("காட்டில்", "காடு"), ("சொற்களும்", "சொல்"),
    ("செய்கிறான்", "செய்"), ("நடக்கிறான்", "நட"), ("படித்தார்கள்", "படி"), ("பாடுவதை", "பாடு"),
    ("பேசினாள்", "பேசு"), ("கொண்டார்", "கொள்"), ("பெற்றது", "பெறு"), ("கேட்டான்", "கேள்"),
    ("எதிர்பார்க்கப்பட்ட", "எதிர்பார்"), ("இறங்கிவிட்டது", "இறங்கு"), ("வருகிறான்", "வா"), ("எனக்கு", "நான்"),
])
def test_ending_is_removed(word, stem):
    assert translit(stem) in {s for s, _ in strip(translit(word), listed)}


@pytest.mark.parametrize("word", ["அருகே", "நடகிறான்", "செய்க்கிறான்", "கககில்"])
def test_unlisted_or_wrong_class_is_not_guessed(word):
    assert strip(translit(word), listed) == []
