import pytest

from openzoom_app import extras as X


def test_codes_round_trip():
    for text, code in [("A", 4), ("Ctrl+C", 0x106), ("Ctrl+Shift+A", 0x304), ("RAlt+F5", 0x143E), ("Macro 3", 0x7703), ("TD 1", 0x5701), ("Leader", 0x7C58)]:
        assert X.parse_code(text) == code
        assert X.parse_code(X.code_name(code)) == code


def test_tables_round_trip():
    for table, fields in [(X.TAPDANCE, ["A", "B", "C", "D"]), (X.COMBO, ["A", "S", "Ctrl+X"]), (X.LEADER, ["A", "B", "", "Macro 2"]),
                          (X.OVERRIDE, ["Shift", "BSPC", "DEL"])]:
        data = X.encode(table, fields)
        assert len(data) == X.SIZES[table]
        assert X.decode(table, data) == fields


def test_empty_rows_are_unused():
    for table, n in [(X.TAPDANCE, 4), (X.COMBO, 3), (X.LEADER, 4), (X.OVERRIDE, 3)]:
        assert X.encode(table, [""] * n) == bytes(X.SIZES[table])


def test_bad_input_is_refused():
    with pytest.raises(ValueError):
        X.encode(X.COMBO, ["A", "A", "B"])
    with pytest.raises(ValueError):
        X.encode(X.COMBO, ["A", "", "B"])
    with pytest.raises(ValueError):
        X.encode(X.LEADER, ["", "B", "", "A"])
    with pytest.raises(ValueError):
        X.encode(X.OVERRIDE, ["", "A", "B"])
    with pytest.raises(ValueError):
        X.parse_code("Macro 99")
    with pytest.raises(ValueError):
        X.parse_mods("Banana")
