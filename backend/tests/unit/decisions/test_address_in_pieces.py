"""An address that comes in several messages, and a correction of one part of it."""

import pytest

from secondknock.contracts import AddressDraft
from secondknock.decisions.state import merge_address


@pytest.mark.parametrize(
    ("known", "new", "line1"),
    [
        ("B-17", "Rose Street", "B-17, Rose Street"),
        ("B-17", "7 Rose Nagar", "B-17, 7 Rose Nagar"),
        ("Flat 302", "Lotus Heights", "Flat 302, Lotus Heights"),
        ("Flat 302, Lotus Heights", "4th Cross, Example Layout",
         "Flat 302, Lotus Heights, 4th Cross, Example Layout"),
        ("Makaan 22, Azad Nagar", "gali no 3", "Makaan 22, Azad Nagar, gali no 3"),
        # The customer starts again with the whole address.
        ("Flat 302", "Flat 302, Lotus Heights", "Flat 302, Lotus Heights"),
        ("Flat 5, Rose Street", "Plot 9, Lake Road", "Plot 9, Lake Road"),
    ],
)  # fmt: skip
def test_pieces_are_joined_until_the_pincode_is_there(known: str, new: str, line1: str) -> None:
    assert merge_address(AddressDraft(known), AddressDraft(new)).line1 == line1


KNOWN = AddressDraft("44-A, Park Lane, Sample Marg", "Example School", "110016")


@pytest.mark.parametrize(
    ("new", "line1"),
    [
        ("46-A", "46-A, Park Lane, Sample Marg"),
        ("Flat no 46-A", "46-A, Park Lane, Sample Marg"),
        ("46-A, Park Lane", "46-A, Park Lane, Sample Marg"),
        ("2nd floor", "44-A, Park Lane, Sample Marg, 2nd floor"),
        # Repeating a part changes nothing.
        ("44-A", "44-A, Park Lane, Sample Marg"),
        ("park lane", "44-A, Park Lane, Sample Marg"),
        ("7 Sample Street", "7 Sample Street"),
    ],
)
def test_a_correction_changes_only_the_part_that_was_named(new: str, line1: str) -> None:
    corrected = merge_address(KNOWN, AddressDraft(new))
    assert corrected == AddressDraft(line1, "Example School", "110016")


@pytest.mark.parametrize(
    ("line1", "after"),
    [
        ("Rose Villa, Church Street, 5600", "Rose Villa, Church Street"),
        ("Rose Villa, Church Street, 56003", "Rose Villa, Church Street"),
        # These are houses.
        ("Rose Villa, Church Street, 1204", "Rose Villa, Church Street, 1204"),
        ("Rose Villa, Church Street, 56", "Rose Villa, Church Street, 56"),
        ("5600, Church Street", "5600, Church Street"),
        ("B-1, 5600", "B-1, 5600"),
    ],
)
def test_half_a_pincode_leaves_the_street_when_the_whole_one_comes(line1: str, after: str) -> None:
    merged = merge_address(AddressDraft(line1), AddressDraft(pincode="560038"))
    assert merged == AddressDraft(after, None, "560038")


def test_a_part_of_the_landmark_does_not_shorten_it() -> None:
    assert merge_address(KNOWN, AddressDraft(landmark="school")).landmark == "Example School"
    assert merge_address(KNOWN, AddressDraft(landmark="Lake Temple")).landmark == "Lake Temple"
