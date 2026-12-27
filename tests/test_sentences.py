import pytest

from doc_grounded_rag.generate.sentences import is_quotable, split_sentences


def test_split_keeps_lists_and_abbreviations_whole() -> None:
    listed = "You qualify if: 1. You work full time, and 2. You enrolled."
    assert split_sentences(
        f"Use it by March 31. {listed} See\nPub. 544 for sales. b. The cost."
    ) == [
        "Use it by March 31.",
        listed,
        "See Pub. 544 for sales.",
        "b. The cost.",
    ]


@pytest.mark.parametrize(
    "sentence,expected",
    [
        ("Reports are due in May.", True),
        ("The Dental Plan covers two cleanings.", True),
        ("• Attach an itemized receipt.", True),
        ("Qualified Charitable Distributions and Gifts.", False),
        ("LEAVE POLICY.", False),
        ("When are reports due?", False),
        ("See Food Inventory, later.", False),
        ("But see chapter 3 for details.", False),
        ("of the correct amount on your return.", False),
        ("The value claimed on your return is 200% or more of", False),
    ],
)
def test_only_complete_statements_are_quotable(sentence: str, expected: bool) -> None:
    assert is_quotable(sentence) is expected
