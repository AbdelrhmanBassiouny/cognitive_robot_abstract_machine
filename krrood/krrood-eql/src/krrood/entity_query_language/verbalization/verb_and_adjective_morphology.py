"""
The forms of English verbs, and which words read as adjectives.

Nothing here loads ``inflect``, which takes seconds to import; only
:mod:`~krrood.entity_query_language.verbalization.morphology` does.
"""

from __future__ import annotations

import enum

from lemminflect import getInflection, getLemma

# %% participles and adjectives


def is_past_participle(word: str) -> bool:
    """
    :param word: A single English word.
    :return: ``True`` when *word* is a past-participle verb form — regular (*"assigned"*,
        *"located"*) or irregular (*"sent"*, *"given"*, *"written"*) — and ``False`` for a base form
        (*"assign"*), a noun (*"battery"*), or a past tense that differs from the participle
        (*"sang"* vs *"sung"*).

    Deterministic dictionary + rule lookup (``lemminflect``): the word's verb lemma is taken, and the
    word is checked against that lemma's generated ``VBN`` forms. No statistical model, no data
    download — so it is reproducible and offline, unlike a context-sensitive POS tagger.

    >>> is_past_participle("assigned")
    True
    >>> is_past_participle("written")
    True
    >>> is_past_participle("battery")
    False
    """
    lowered = word.lower()
    return any(
        lowered in {form.lower() for form in getInflection(lemma, tag="VBN")}
        for lemma in getLemma(lowered, upos="VERB")
    )


class AdjectivalSuffix(enum.StrEnum):
    """
    Word endings that mark an English word as adjectival.

    A best-effort shape test — not a part-of-speech tagger — used only as the fallback
    after the deterministic :func:`is_past_participle` check.
    """

    IC = "ic"
    AL = "al"
    OUS = "ous"
    IVE = "ive"
    ABLE = "able"
    IBLE = "ible"
    ENT = "ent"
    ANT = "ant"
    ARY = "ary"
    FUL = "ful"
    LESS = "less"
    ISH = "ish"
    ING = "ing"
    ED = "ed"


def is_likely_adjective(word: str) -> bool:
    """
    :param word: A single English word.
    :return: ``True`` when *word*'s ending marks it as adjectival (*"operational"*, *"aquatic"*,
        *"venomous"*), else ``False``.

    A best-effort suffix heuristic, not a part-of-speech tagger: offline tools cannot reliably
    identify a general adjective, so a suffix-less adjective (*"airborne"*) is a genuine miss that a
    caller corrects with an explicit hint. Use it only as a fallback after the deterministic
    :func:`is_past_participle` test.

    >>> is_likely_adjective("operational")
    True
    >>> is_likely_adjective("venomous")
    True
    >>> is_likely_adjective("milk")
    False
    """
    return word.lower().endswith(tuple(AdjectivalSuffix))


# %% inflecting verbs


def third_person_singular(lemma: str) -> str:
    """
    :param lemma: A verb in its base (lemma) form.
    :return: The third-person-singular present form (*"work"* → *"works"*, *"have"* → *"has"*,
        *"go"* → *"goes"*), via ``lemminflect``'s ``VBZ`` inflection; falls back to ``lemma + "s"``
        for an unknown word.

    >>> third_person_singular("work")
    'works'
    >>> third_person_singular("have")
    'has'
    >>> third_person_singular("contain")
    'contains'
    """
    forms = getInflection(lemma, tag="VBZ")
    return forms[0] if forms else lemma + "s"


def present_participle(lemma: str) -> str:
    """
    :param lemma: A verb in its base (lemma) form.
    :return: The present participle (*"open"* → *"opening"*, *"close"* → *"closing"*),
        via ``lemminflect``'s ``VBG`` inflection; falls back to ``lemma + "ing"`` for an
        unknown word.

    >>> present_participle("open")
    'opening'
    >>> present_participle("close")
    'closing'
    """
    forms = getInflection(lemma, tag="VBG")
    return forms[0] if forms else lemma + "ing"


def verb_lemma(word: str) -> str:
    """
    :param word: An English verb surface form.
    :return: Its base (lemma) form (*"connects"* → *"connect"*, *"is"* → *"be"*), via
        ``lemminflect``; the word unchanged when no verb lemma is known.

    >>> verb_lemma("connects")
    'connect'
    >>> verb_lemma("is")
    'be'
    """
    lemmas = getLemma(word.lower(), upos="VERB")
    return lemmas[0] if lemmas else word
