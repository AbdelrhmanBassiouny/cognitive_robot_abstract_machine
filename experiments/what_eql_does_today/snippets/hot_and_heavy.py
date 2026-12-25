"""
A condition in plain Python that a program reads as a syntax tree.
"""


def is_wanted(part) -> bool:
    """
    :param part: A part.
    :return: Whether it is hot and heavy.
    """
    return part.temperature > 70 and part.weight > 3
