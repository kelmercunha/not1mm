"""Settings -> Custom: cluster and bandmap filters by the contest's mode."""

import importlib
from types import MethodType, SimpleNamespace

import pytest

from not1mm.__main__ import MainWindow
from not1mm.bandmap import BandMapWindow
from not1mm.lib import custom_options


def _contest(module):
    cls = importlib.import_module(f"not1mm.plugins.{module}").Contest
    return SimpleNamespace(Mode=cls.Mode, Bands=getattr(cls, "Bands", None))


# (freq kHz, cluster comment, what it is)
SPOTS = {
    "cw_20": (14025.0, "", "CW"),
    "ft8_20": (14074.0, "FT8 -12dB", "DIGI"),
    "ssb_20": (14250.0, "59", "SSB"),
    "cw_40_tag": (7150.0, "CW 25 WPM", "CW"),
    "ssb_40": (7180.0, "", "SSB"),
    "ssb_10": (28450.0, "", "SSB"),
    "cw_10": (28025.0, "", "CW"),
    "js8_10": (28078.0, "JS8", "DIGI"),
}


def _allowed(choice, contest, key):
    main = SimpleNamespace(pref={"cluster_mode_filter": choice}, contest=contest)
    freq, comment, _ = SPOTS[key]
    return MainWindow._spot_allowed_for_contest(main, {"freq": freq, "comment": comment})


@pytest.mark.parametrize(
    "module, keeps",
    [
        ("cq_ww_ssb", {"ssb_20", "ssb_40", "ssb_10"}),
        ("cq_ww_cw", {"cw_20", "cw_40_tag", "cw_10"}),
        ("arrl_10m", {"ssb_10", "cw_10"}),  # mixed, and 10 m only
    ],
)
def test_cluster_contest_mode(module, keeps):
    contest = _contest(module)
    kept = {k for k in SPOTS if _allowed("auto", contest, k)}
    assert kept == keeps


def test_cluster_explicit_choices_and_off():
    contest = _contest("cq_ww_ssb")
    assert {k for k in SPOTS if _allowed("off", contest, k)} == set(SPOTS)
    assert {k for k in SPOTS if _allowed("CW", contest, k)} == {"cw_20", "cw_40_tag", "cw_10"}
    both = {k for k in SPOTS if _allowed("SSB+CW", contest, k)}
    assert both == {k for k, v in SPOTS.items() if v[2] != "DIGI"}


def _bandmap(contest, hide):
    bm = SimpleNamespace(
        settings={"bandmap_hide_other_modes": hide},
        spots=SimpleNamespace(main_window=SimpleNamespace(contest=contest)),
    )
    bm._contest = MethodType(BandMapWindow._contest, bm)
    bm._spot_is_visible = MethodType(BandMapWindow._spot_is_visible, bm)
    return bm


@pytest.mark.parametrize(
    "module, shown",
    [
        ("cq_ww_ssb", {"SSB"}),
        ("cq_ww_cw", {"CW"}),
        ("arrl_10m", {"SSB", "CW"}),
    ],
)
def test_bandmap_hides_other_modes(module, shown):
    bm = _bandmap(_contest(module), True)
    for freq, comment, kind in SPOTS.values():
        spot = {"callsign": "K1ABC", "freq": freq, "comment": comment}
        assert bm._spot_is_visible(spot) == (kind in shown), (module, freq, comment)
    assert bm._spot_is_visible({"callsign": "CQ", "freq": 14025.0})  # CQ mark stays


def test_bandmap_option_off_shows_every_mode():
    bm = _bandmap(_contest("cq_ww_ssb"), False)
    for freq, comment, _ in SPOTS.values():
        assert bm._spot_is_visible({"callsign": "K1ABC", "freq": freq, "comment": comment})


def test_rtty_contest_is_not_filtered():
    assert custom_options.contest_modes(_contest("cq_ww_rtty")) is None
