from datetime import date, timedelta
from dataclasses import replace
import pytest
from etl.transform.harvest import Harvest, normalize, compare
from storage.objects import Store
from etl.extract.team import message


def test_replay(tmp_path):
    store = Store(str(tmp_path / "storage"))
    path = tmp_path / "file"
    record = message("source", "1", "file", b"first", False)
    with pytest.raises(FileNotFoundError):
        store.land(record, tmp_path)
    path.write_bytes(b"first")
    key = store.land(record, tmp_path, offset=1)
    assert store.land(record, tmp_path, offset=1) == key
    path.write_bytes(b"new")
    with pytest.raises(ValueError):
        store.land(record, tmp_path)
    revised = store.land(message("source", "2", "file", b"new"), tmp_path)
    path.unlink()
    assert store.replay(key)[1] == b"first"
    assert store.replay(revised)[1] == b"new"
    (tmp_path / "storage" / key).with_name("payload").write_bytes(b"bad")
    with pytest.raises(ValueError):
        store.replay(key)


def test_harvest():
    assert normalize(1, "kha", 6, "kt") == dict(area_ha=1000, production_t=6000, yield_t_ha=6, yield_quintals_ha=60)
    for area in (0, -1, float("nan")):
        with pytest.raises(ValueError):
            normalize(area, "ha", 0, "t")
    a = Harvest("AG", "AG1", "MRD", "demo", "s1", 2024, date(2023, 11, 1), date(2024, 3, 31), 1000, 6000)
    b = replace(a, season="s2", start=date(2024, 4, 1), end=date(2024, 11, 30), area_ha=800, production_t=4000)
    rain = {("AG1", a.start + timedelta(days=i)): 2 for i in range(396)}
    rows, _ = compare("demo", [a, b], rain)
    assert [(r["yield_t_ha"], r["rainfall_mm"]) for r in rows] == [(6, 304), (5, 488)]
    assert rows[0]["status"] == "missing_prior"
    with pytest.raises(ValueError):
        compare("demo", [a, a], rain)
    prior = replace(a, year=2023, start=date(2022, 11, 1), end=date(2023, 3, 31), production_t=7000)
    del rain["AG1", date(2024, 2, 29)]
    rows, regional = compare("demo", [prior, a, replace(a, province="B", boundary="B1", area_ha=500)], rain)
    assert rows[1]["difference"] == -1 and rows[1]["valid_days"] == 151
    assert rows[0]["rainfall_mm"] is None
    assert regional["MRD", "demo", "s1", 2024] == 8
    assert compare("demo", [replace(prior, boundary="old"), a], rain)[0][1]["difference"] is None


def test_point(tmp_path, monkeypatch):
    from etl.extract.point import refresh
    from unittest.mock import Mock

    monkeypatch.setattr("etl.extract.point.time.sleep", lambda _: None)
    power = (
        b'{"properties":{"parameter":{"PRECTOTCORR":{"20240101":2}}},"parameters":{"PRECTOTCORR":{"units":"mm/day"}}}'
    )
    meteo = b'{"daily":{"precipitation_sum":[2]},"daily_units":{"precipitation_sum":"mm"}}'
    get = Mock(
        side_effect=[
            Mock(content=b"bad", status_code=200),
            Mock(content=power, status_code=200),
            Mock(content=meteo, status_code=200),
        ]
    )
    store = Store(str(tmp_path))
    first, second = refresh(store, "AG", 10, 105, "2024-01-01", "2024-01-01", get)
    assert store.replay(first)[1] == power and store.replay(second)[0]["units"]["precipitation_sum"] == "mm"
    assert len(list((tmp_path / "errors").glob("*.json"))) == 1
