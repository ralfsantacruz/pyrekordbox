from datetime import datetime

import pytest

from pyrekordbox.masterdb.smartlist import Operator, Property, SmartList


@pytest.mark.parametrize(
    "value",
    [
        "Techno (Raw / Deep)",
        "Techno (Peak Time / Driving)",
        "Techno (Raw / Deep / Hypnotic)",
        'Text /> & <tag> "quoted"',
    ],
)
@pytest.mark.parametrize("field", ["value_left", "value_right", "unit"])
def test_xml_preserves_condition_values(value, field):
    smart = SmartList()
    smart.playlist_id = 123456
    values = {"value_left": "", "value_right": "", "unit": ""}
    values[field] = value
    smart.add_condition(Property.GENRE, Operator.EQUAL, **values)

    source = smart.to_xml()
    assert " />" not in source
    assert source.endswith("/></NODE>")

    restored = SmartList()
    restored.parse(source)
    assert restored.conditions == smart.conditions
    assert restored.playlist_id == str(smart.playlist_id)


@pytest.mark.parametrize(
    "playlist_id, written",
    [(129960920, "129960920"), (2952325674, "-1342641622")],
)
def test_xml_writes_playlist_id_as_signed_32_bit(playlist_id, written):
    smart = SmartList()
    smart.playlist_id = playlist_id
    source = smart.to_xml()
    assert f'Id="{written}"' in source

    restored = SmartList()
    restored.parse(source)
    assert restored.playlist_id == str(playlist_id)


@pytest.mark.parametrize("operator", [Operator.IN_LAST, Operator.NOT_IN_LAST])
def test_filter_clause_in_last_months(operator):
    smart = SmartList()
    smart.add_condition(Property.STOCK_DATE, operator, "3", unit="month")

    (t0,) = smart.filter_clause().compile().params.values()
    assert 85 <= (datetime.now() - t0).days <= 95
