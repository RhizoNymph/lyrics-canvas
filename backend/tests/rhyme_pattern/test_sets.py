"""Ranked word sets (services/rhyme_pattern/sets.py): pure beam search over ranked slot columns."""

from itertools import product

import pytest

from app.services.rhyme_order import BAND_RANK
from app.services.rhyme_pattern.sets import (
    MAX_PICK_REUSE,
    SET_BEAM,
    SET_TOP,
    SetOption,
    SetSearchError,
    beam_sets,
    distinct_sounds,
    last_word,
    ranked_sets,
    select_diverse,
    set_score,
)


def opt(
    id: str,
    score: float,
    fits: bool = False,
    text: str | None = None,
    similarity: float | None = None,
    sound: tuple | None = None,
) -> SetOption[str]:
    return SetOption(
        item=id, id=id, text=text if text is not None else id, score=score, fits=fits, similarity=similarity, sound=sound
    )


def _ids(s) -> list[str]:
    return [p.id for p in s.picks]


# --- formula ---


def test_constants_match_the_contract():
    assert SET_TOP == 12
    assert SET_BEAM == 200
    assert MAX_PICK_REUSE == 2


def test_set_score_formula():
    # (0.6 * 0.8 + 0.4 * 0.9) * (0.85 + 0.15 * 1 / 2)
    assert set_score([0.8, 1.0], 1) == pytest.approx((0.6 * 0.8 + 0.4 * 0.9) * (0.85 + 0.15 * 0.5))
    assert set_score([1.0, 1.0, 1.0], 3) == pytest.approx(1.0)
    assert set_score([1.0, 1.0], 0) == pytest.approx(0.85)


def test_set_fields():
    [s] = ranked_sets([[opt("a", 0.9, fits=True)], [opt("b", 0.7)]], "rhyme", 5)
    assert _ids(s) == ["a", "b"]
    assert s.weakest == 0.7
    assert s.mean == pytest.approx(0.8)
    assert s.fits == 1
    assert s.band == "loose"
    assert s.similarity is None
    assert s.score == round((0.6 * 0.7 + 0.4 * 0.8) * (0.85 + 0.15 * 0.5), 4)


def test_score_and_mean_are_rounded_to_4_decimals():
    [s] = ranked_sets([[opt("a", 0.912345)], [opt("b", 0.812345)], [opt("c", 0.777777)]], "rhyme", 1)
    assert s.score == round(s.score, 4)
    assert s.mean == round(s.mean, 4)


def test_band_is_band_of_weakest():
    [s] = ranked_sets([[opt("a", 1.0)], [opt("b", 0.86)]], "rhyme", 1)
    assert s.band == "strong"


def test_single_slot_sets_are_its_candidates():
    sets = ranked_sets([[opt("a", 0.9), opt("b", 0.8)]], "rhyme", 10)
    assert [_ids(s) for s in sets] == [["a"], ["b"]]


# --- empty inputs ---


def test_no_slots_no_sets():
    assert ranked_sets([], "rhyme", 20) == []


def test_an_empty_slot_means_no_sets():
    assert ranked_sets([[opt("a", 0.9)], []], "rhyme", 20) == []
    assert ranked_sets([[], [opt("a", 0.9)]], "meaning", 20) == []


def test_no_complete_set_when_every_combination_repeats_a_word():
    assert ranked_sets([[opt("a", 0.9, text="Steady")], [opt("b", 0.9, text="steady")]], "rhyme", 20) == []


# --- no repeated words ---


def test_texts_are_distinct_case_insensitively():
    cols = [[opt("a", 1.0, text="Heavy")], [opt("b", 1.0, text="heavy"), opt("c", 0.8, text="petty")]]
    sets = ranked_sets(cols, "rhyme", 20)
    assert [_ids(s) for s in sets] == [["a", "c"]]


def test_no_shared_last_word():
    cols = [[opt("a", 1.0, text="so steady")], [opt("b", 1.0, text="Steady!"), opt("c", 0.9, text="ready")]]
    sets = ranked_sets(cols, "rhyme", 20)
    assert [_ids(s) for s in sets] == [["a", "c"]]


def test_last_word_ignores_case_and_punctuation():
    assert last_word("Keep it Steady!") == "steady"
    assert last_word("rock 'n' roll") == "roll"
    assert last_word("don't") == "dont"
    assert last_word("42") == "42"
    assert last_word("") == ""


def test_the_same_word_in_three_slots_is_used_once():
    cols = [[opt("a1", 1.0, text="gone")], [opt("b1", 1.0, text="gone"), opt("b2", 0.9, text="on")],
            [opt("c1", 1.0, text="on"), opt("c2", 0.9, text="song")]]
    sets = ranked_sets(cols, "rhyme", 20)
    for s in sets:
        words = [last_word(p.text) for p in s.picks]
        assert len(set(words)) == len(words)
    assert [_ids(s) for s in sets] == [["a1", "b2", "c2"]]


# --- ordering ---


def test_rhyme_order_score_then_weakest_then_ids():
    cols = [[opt("a", 1.0), opt("b", 0.9)], [opt("c", 0.9), opt("d", 0.8)]]
    sets = ranked_sets(cols, "rhyme", 20)
    assert [_ids(s) for s in sets] == [["a", "c"], ["b", "c"], ["a", "d"], ["b", "d"]]
    keys = [(-s.score, -s.weakest, tuple(_ids(s))) for s in sets]
    assert keys == sorted(keys)


def test_rhyme_order_ties_on_score_break_on_weakest():
    # x+p: weakest .7, mean .9 -> .42 + .36 = .78 ; y+q: weakest .75, mean .825 -> .45 + .33 = .78
    cols = [[opt("x", 0.7), opt("y", 0.75)], [opt("p", 1.1), opt("q", 0.9)]]
    sets = ranked_sets(cols, "rhyme", 20)
    by_ids = {tuple(_ids(s)): s for s in sets}
    xp, yq = by_ids[("x", "p")], by_ids[("y", "q")]
    assert xp.score == yq.score
    assert sets.index(yq) < sets.index(xp)


def test_rhyme_order_ties_break_on_pick_ids():
    cols = [[opt("b", 0.9), opt("a", 0.9)], [opt("c", 0.9)]]
    sets = ranked_sets(cols, "rhyme", 20)
    assert [_ids(s) for s in sets] == [["a", "c"], ["b", "c"]]


def test_fits_raise_the_score():
    cols = [[opt("plain", 0.9), opt("fit", 0.9, fits=True)], [opt("c", 0.9, fits=True)]]
    sets = ranked_sets(cols, "rhyme", 20)
    assert _ids(sets[0]) == ["fit", "c"]
    assert sets[0].fits == 2 and sets[1].fits == 1
    assert sets[0].score > sets[1].score


def test_meaning_order_band_then_similarity_then_score():
    cols = [
        [opt("near", 0.8, similarity=0.99), opt("perfect_lo", 1.0, similarity=0.1), opt("perfect_hi", 0.96, similarity=0.6)],
        [opt("z", 1.0, similarity=0.5)],
    ]
    sets = ranked_sets(cols, "meaning", 20)
    assert [_ids(s)[0] for s in sets] == ["perfect_hi", "perfect_lo", "near"]
    assert sets[0].similarity == pytest.approx(0.55)
    assert sets[1].similarity == pytest.approx(0.3)
    ranks = [BAND_RANK[s.band] for s in sets]
    assert ranks == sorted(ranks)


def test_meaning_order_equal_similarity_falls_back_to_score():
    cols = [[opt("lo", 0.96, similarity=0.5), opt("hi", 1.0, similarity=0.5)], [opt("z", 1.0, similarity=0.5)]]
    sets = ranked_sets(cols, "meaning", 20)
    assert [_ids(s)[0] for s in sets] == ["hi", "lo"]


def test_meaning_similarity_is_rounded_mean_and_none_without_similarities():
    [s] = ranked_sets([[opt("a", 1.0, similarity=0.12344)], [opt("b", 1.0, similarity=0.12347)]], "meaning", 1)
    assert s.similarity == round((0.12344 + 0.12347) / 2, 4)
    [r] = ranked_sets([[opt("a", 1.0)], [opt("b", 1.0)]], "meaning", 1)
    assert r.similarity is None


def test_rhyme_order_has_no_similarity_even_when_options_carry_one():
    [s] = ranked_sets([[opt("a", 1.0, similarity=0.5)], [opt("b", 1.0, similarity=0.5)]], "rhyme", 1)
    assert s.similarity is None


# --- limits ---


def test_set_limit_caps_the_result():
    cols = [[opt(f"a{i}", 1.0 - i / 100) for i in range(5)], [opt(f"b{i}", 1.0 - i / 100) for i in range(5)]]
    assert len(ranked_sets(cols, "rhyme", 3)) == 3
    assert len(ranked_sets(cols, "rhyme", 50)) == 25


def test_only_the_top_options_of_each_column_are_used():
    col = [opt(f"a{i:02d}", 1.0 - i / 100) for i in range(20)]
    sets = ranked_sets([col], "rhyme", 50)
    assert [_ids(s)[0] for s in sets] == [f"a{i:02d}" for i in range(SET_TOP)]
    sets = ranked_sets([col], "rhyme", 50, top=3)
    assert len(sets) == 3


def test_top_is_taken_in_column_order_not_by_score():
    # meaning order puts a weak candidate first; it is still among the top options
    col = [opt("first", 0.5)] + [opt(f"x{i}", 1.0) for i in range(3)]
    sets = ranked_sets([col], "rhyme", 50, top=2)
    assert sorted(_ids(s)[0] for s in sets) == ["first", "x0"]


def test_beam_matches_exhaustive_search_when_wide_enough():
    cols = [
        [opt(f"s{slot}w{i}", round(1.0 - ((i * 7 + slot * 3) % 11) / 40, 4), fits=(i + slot) % 3 == 0,
             text=f"{slot}{i} " + ["heavy", "ready", "petty", "jetty", "sweaty", "steady"][(i + slot) % 6])
         for i in range(6)]
        for slot in range(3)
    ]
    sets = beam_sets(cols, "rhyme", beam=10_000)
    expected = []
    for combo in product(*cols):
        words = [last_word(o.text) for o in combo]
        if len(set(words)) != len(words):
            continue
        expected.append(combo)
    expected.sort(key=lambda c: (-round(set_score([o.score for o in c], sum(o.fits for o in c)), 4),
                                 -min(o.score for o in c), tuple(o.id for o in c)))
    assert [_ids(s) for s in sets] == [[o.id for o in c] for c in expected]


def test_narrow_beam_keeps_at_most_beam_partials():
    cols = [[opt(f"s{s}_{i}", 1.0 - i / 50, text=f"w{chr(97 + s)}x{chr(97 + i)}") for i in range(12)] for s in range(4)]
    sets = ranked_sets(cols, "rhyme", 50, beam=5)
    assert 0 < len(sets) <= 5
    # the best set survives a narrow beam (each slot's first option)
    assert _ids(sets[0]) == ["s0_0", "s1_0", "s2_0", "s3_0"]


def test_eight_slots_full_width_is_fast_and_bounded():
    cols = [[opt(f"s{s}_{i}", 1.0 - i / 50, text=f"w{chr(97 + s)}x{chr(97 + i)}") for i in range(12)] for s in range(8)]
    sets = ranked_sets(cols, "rhyme", 50)
    assert len(sets) == 50
    assert all(len(s.picks) == 8 for s in sets)


def test_picks_carry_the_given_items_in_slot_order():
    item_a, item_b = object(), object()
    cols = [[SetOption(item=item_a, id="a", text="a", score=1.0, fits=False, similarity=None, sound=None)],
            [SetOption(item=item_b, id="b", text="b", score=1.0, fits=False, similarity=None, sound=None)]]
    [s] = ranked_sets(cols, "rhyme", 1)
    assert s.picks[0].item is item_a and s.picks[1].item is item_b


@pytest.mark.parametrize(("limit", "top", "beam"), [(0, 12, 200), (1, 0, 200), (1, 12, 0)])
def test_invalid_limits_are_errors(limit, top, beam):
    with pytest.raises(SetSearchError):
        ranked_sets([[opt("a", 1.0)]], "rhyme", limit, top=top, beam=beam)


# --- diversity: homophones ---

BLOND = (("B", "L"), "AA", ("N", "D"), 1)
BOND = (("B",), "AA", ("N", "D"), 1)


def test_distinct_sounds_keeps_the_first_of_each_pronunciation():
    col = [opt("blond", 1.0, sound=(BLOND,)), opt("blonde", 1.0, sound=(BLOND,)), opt("bond", 0.9, sound=(BOND,))]
    assert [o.id for o in distinct_sounds(col, 12)] == ["blond", "bond"]


def test_distinct_sounds_never_collapses_options_without_a_sound():
    col = [opt("a", 1.0), opt("b", 1.0), opt("c", 1.0, sound=(BOND,)), opt("d", 1.0, sound=(BOND,))]
    assert [o.id for o in distinct_sounds(col, 12)] == ["a", "b", "c"]


def test_distinct_sounds_takes_top_after_collapsing():
    col = [opt(f"x{i}", 1.0, sound=(("x",),)) for i in range(5)] + [opt(f"y{i}", 0.9, sound=((f"y{i}",),)) for i in range(3)]
    assert [o.id for o in distinct_sounds(col, 3)] == ["x0", "y0", "y1"]


def test_distinct_sounds_reads_the_column_lazily():
    pulled: list[int] = []

    def column():
        for i in range(100):
            pulled.append(i)
            yield opt(f"w{i}", 1.0, sound=((f"w{i}",),))

    assert len(distinct_sounds(column(), 12)) == 12
    assert len(pulled) == 12


def test_homophones_never_both_reach_the_sets():
    cols = [
        [opt("eddie", 0.95, sound=(("E", "D"), ("IY",))), opt("eddy", 0.95, sound=(("E", "D"), ("IY",))), opt("petty", 0.9)],
        [opt("blond", 0.9, sound=(BLOND,)), opt("blonde", 0.9, sound=(BLOND,)), opt("bond", 0.9, sound=(BOND,))],
    ]
    sets = ranked_sets(cols, "rhyme", 20)
    used = {p.id for s in sets for p in s.picks}
    assert used == {"eddie", "petty", "blond", "bond"}
    assert len(sets) == 4


def test_beyond_top_positions_fill_in_after_collapsing():
    col = [opt("a", 1.0, sound=(("A",),)), opt("a2", 1.0, sound=(("A",),)), opt("b", 0.9, sound=(("B",),))]
    sets = ranked_sets([col], "rhyme", 20, top=2)
    assert [_ids(s) for s in sets] == [["a"], ["b"]]


# --- diversity: pick reuse ---


def test_a_pick_appears_in_at_most_two_sets_while_others_remain():
    # one dominant pick in slot 0 would otherwise lead every set
    cols = [
        [opt("star", 1.0), opt("moon", 0.9), opt("sun", 0.85)],
        [opt(f"b{i}", 1.0 - i / 100, text=f"word{chr(97 + i)}") for i in range(4)],
    ]
    sets = ranked_sets(cols, "rhyme", 6)
    assert len(sets) == 6
    counts: dict[str, int] = {}
    for s in sets:
        for p in s.picks:
            counts[p.text] = counts.get(p.text, 0) + 1
    assert counts["star"] == 2 and counts["moon"] == 2 and counts["sun"] == 2
    assert all(v <= MAX_PICK_REUSE for v in counts.values())
    assert [_ids(s)[0] for s in sets[:2]] == ["star", "star"]


def test_reuse_counts_lowercased_text():
    cols = [[opt("a", 1.0, text="Star"), opt("b", 0.99, text="STAR"), opt("c", 0.5, text="moon")], [opt("z", 1.0, text="zed")]]
    sets = ranked_sets(cols, "rhyme", 3)
    # "zed" is in every set, so the walk keeps two and fills the third from the skipped
    assert [_ids(s)[0] for s in sets] == ["a", "b", "c"]


def test_skipped_sets_fill_in_rank_order_after_the_walk():
    cols = [[opt("star", 1.0), opt("moon", 0.5)], [opt(f"b{i}", 1.0 - i / 100, text=f"word{chr(97 + i)}") for i in range(4)]]
    sets = ranked_sets(cols, "rhyme", 8)
    firsts = [_ids(s) for s in sets]
    # walk: star+b0, star+b1, moon+b0, moon+b1 ; fills in rank order: star+b2, star+b3, moon+b2, moon+b3
    assert firsts == [
        ["star", "b0"], ["star", "b1"], ["moon", "b0"], ["moon", "b1"],
        ["star", "b2"], ["star", "b3"], ["moon", "b2"], ["moon", "b3"],
    ]


def test_select_diverse_is_a_prefix_property_of_the_limit():
    cols = [[opt(f"a{i}", 1.0 - i / 30, text=f"x{chr(97 + i)}") for i in range(6)],
            [opt(f"b{i}", 1.0 - i / 40, text=f"y{chr(97 + i)}") for i in range(6)]]
    ranked = beam_sets(cols, "rhyme")
    full = select_diverse(ranked, 30)
    for n in (1, 5, 12, 30):
        assert select_diverse(ranked, n) == full[:n]


def test_select_diverse_keeps_ranked_sets_when_none_repeat_too_often():
    cols = [[opt("a", 1.0), opt("b", 0.9)], [opt("c", 0.9), opt("d", 0.8)]]
    ranked = beam_sets(cols, "rhyme")
    assert select_diverse(ranked, 20) == ranked


@pytest.mark.parametrize("limit", [0, -1])
def test_select_diverse_needs_a_positive_limit(limit):
    with pytest.raises(SetSearchError):
        select_diverse([], limit)
