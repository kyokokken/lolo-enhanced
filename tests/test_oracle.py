"""The reference of what each room gives, observed on the original."""

import json

import pytest

from tools.symbols import load_symbols

SYM = load_symbols()


def _obs(index, icons, hearts):
    return dict(index=index, icons=icons, slots=[0] * 6, hearts=[
        dict(row=r, col=c, kind=k, shots=s, taken=i + 1, cycling=cyc)
        for i, (r, c, k, s, cyc) in enumerate(hearts)])


def test_reference_from_observations():
    from tools.oracle import reference

    obs = [
        _obs(0, [0xA2, 0xA2, 0xA2], [(6, 12, 0x4C, 0, [False] * 3), (12, 24, 0x4D, 2, [False] * 3)]),
        _obs(23, [0x4B, 0x4B, 0xA2], [(4, 4, 0x4C, 0, [False, False, False]),
                                       (4, 6, 0x4C, 0, [True, False, False]),
                                       (4, 8, 0x4D, 2, [True, True, False])]),
    ]
    ref = reference(obs)
    assert ref["source_body_sha1"] == "adfe24b8cfb6411ddea238058d027ec0458fa3c4"
    assert ref["levels"][0] == {"index": 0, "name": "1-1", "powers": [],
                                "hearts": [{"row": 6, "col": 12, "shots": 0}, {"row": 12, "col": 24, "shots": 2}]}
    assert ref["levels"][1]["name"] == "5-4"
    assert ref["levels"][1]["powers"] == [{"kind": "bridge", "after": 2}, {"kind": "bridge", "after": 3}]


def test_reference_refuses_a_power_that_never_arrives():
    from tools.oracle import OracleError, reference

    with pytest.raises(OracleError, match="room 9"):
        reference([_obs(9, [0x2C, 0xA2, 0xA2], [(4, 4, 0x4C, 0, [False] * 3)])])


def test_committed_reference_shape():
    from tools.oracle import REFERENCE

    ref = json.loads(REFERENCE.read_text())
    assert len(ref["levels"]) == SYM["LEVEL_COUNT"]
    first = ref["levels"][0]
    assert first["hearts"] == [{"row": 6, "col": 12, "shots": 0}, {"row": 12, "col": 24, "shots": 2}]
    assert max(len(lv["powers"]) for lv in ref["levels"]) <= 3


@pytest.fixture(scope="module")
def observations(source_rom_path):
    from tools.oracle import observe

    return observe(source_rom_path)


@pytest.mark.mesen
@pytest.mark.slow
def test_oracle_matches_observation(observations):
    from tools.oracle import REFERENCE, reference

    assert reference(observations) == json.loads(REFERENCE.read_text())


@pytest.mark.mesen
@pytest.mark.slow
def test_oracle_agrees_with_data(observations):
    """What the study read in the data (cell type $4D, power slots) is what the game does."""
    kinds = {1: "arrow", 2: "bridge", 3: "hammer"}
    for o in observations:
        for h in o["hearts"]:
            assert (h["kind"] == SYM["CELL_HEART_SHOTS"]) == (h["shots"] == 2), (o["index"], h)
            assert h["shots"] in (0, 2)
        slots = o["slots"]
        from_data = [dict(kind=kinds[slots[i]], after=slots[3 + i]) for i in range(3) if slots[i]]
        from tools.oracle import reference
        assert reference([o])["levels"][0]["powers"] == from_data, o["index"]
