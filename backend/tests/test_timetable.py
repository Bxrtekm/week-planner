from datetime import date, datetime, time

from app.services.timetable import (
    ExceptionSpec,
    SeriesSpec,
    default_week_labels,
    generate_occurrences,
    monday_of,
)

START = date(2026, 11, 2)
END = date(2026, 11, 15)
WEEKS = {date(2026, 11, 2): "A", date(2026, 11, 9): "B"}


def S(id, wd, weeks):
    return SeriesSpec(id, wd, time(10), time(11, 30), weeks)


def dates(occ):
    return [(o.series_id, o.occurrence_date) for o in occ]


def test_monday_of():
    assert monday_of(date(2026, 10, 1)) == date(2026, 9, 28)


def test_series_in_week_a_only_appears_in_a_weeks():
    occ = generate_occurrences(START, END, WEEKS, [], [S(1, 0, "A")])
    assert dates(occ) == [(1, date(2026, 11, 2))]


def test_series_ab_appears_every_week():
    occ = generate_occurrences(START, END, WEEKS, [], [S(1, 0, "AB")])
    assert dates(occ) == [(1, date(2026, 11, 2)), (1, date(2026, 11, 9))]


def test_off_week_has_no_classes():
    weeks = {date(2026, 11, 2): "A", date(2026, 11, 9): "off"}
    occ = generate_occurrences(START, END, weeks, [], [S(1, 0, "AB")])
    assert dates(occ) == [(1, date(2026, 11, 2))]


def test_day_off_removes_classes():
    exc = [ExceptionSpec(date(2026, 11, 11), "day_off")]
    occ = generate_occurrences(START, END, WEEKS, exc, [S(1, 2, "AB")])
    assert dates(occ) == [(1, date(2026, 11, 4))]


def test_swap_uses_other_weekday_and_label():
    exc = [ExceptionSpec(date(2026, 11, 4), "swap", 4, "B")]
    series = [S(1, 4, "B"), S(2, 2, "A")]
    result = dates(generate_occurrences(START, END, WEEKS, exc, series))
    assert (1, date(2026, 11, 4)) in result
    assert (1, date(2026, 11, 13)) in result
    assert (2, date(2026, 11, 4)) not in result


def test_semester_starting_midweek():
    weeks = {date(2026, 9, 28): "A", date(2026, 10, 5): "B"}
    occ = generate_occurrences(
        date(2026, 10, 1),
        date(2026, 10, 11),
        weeks,
        [],
        [S(1, 0, "AB"), S(2, 3, "AB")],
    )
    assert dates(occ) == [
        (2, date(2026, 10, 1)),
        (1, date(2026, 10, 5)),
        (2, date(2026, 10, 8)),
    ]


def test_occurrence_times_combine_date_and_rule():
    occ = generate_occurrences(START, END, WEEKS, [], [S(1, 0, "A")])
    assert occ[0].start == datetime(2026, 11, 2, 10, 0)
    assert occ[0].end == datetime(2026, 11, 2, 11, 30)


def test_default_labels_alternate_from_a():
    labels = default_week_labels(date(2026, 10, 1), date(2026, 10, 25), {})
    assert labels == {
        date(2026, 9, 28): "A",
        date(2026, 10, 5): "B",
        date(2026, 10, 12): "A",
        date(2026, 10, 19): "B",
    }


def test_default_labels_keep_existing_and_continue_after_off():
    existing = {date(2026, 9, 28): "A", date(2026, 10, 5): "off"}
    labels = default_week_labels(date(2026, 10, 1), date(2026, 10, 25), existing)
    assert labels == {
        date(2026, 9, 28): "A",
        date(2026, 10, 5): "off",
        date(2026, 10, 12): "B",
        date(2026, 10, 19): "A",
    }


def test_default_labels_drop_weeks_outside_range():
    labels = default_week_labels(
        date(2026, 10, 1), date(2026, 10, 25), {date(2026, 10, 26): "A"}
    )
    assert date(2026, 10, 26) not in labels
