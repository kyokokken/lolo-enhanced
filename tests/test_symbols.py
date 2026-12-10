from tools.symbols import load_symbols, lua_preamble


def test_load_symbols(tmp_path):
    inc = tmp_path / "original.inc"
    inc.write_text(
        "; comment\n"
        "RAM_LEVEL = $0057 ; current room\n"
        "LEVEL_COUNT = 50\n"
        "DrawLevel   =   $C0DE\n"
        "\n"
    )
    assert load_symbols(inc) == {"RAM_LEVEL": 0x57, "LEVEL_COUNT": 50, "DrawLevel": 0xC0DE}


def test_lua_preamble():
    text = lua_preamble({"RAM_LEVEL": 0x57, "LEVEL_COUNT": 50})
    assert text.startswith("SYM = {")
    assert "RAM_LEVEL = 0x0057" in text and "LEVEL_COUNT = 0x0032" in text
