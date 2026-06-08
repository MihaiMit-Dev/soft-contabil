import re

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_index_renders() -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Mapare conturi" in r.text
    assert "Plan lunar" in r.text


def test_mapare_get_auto_maps_demo_sources() -> None:
    r = client.get("/mapare")
    assert r.status_code == 200
    # "Sales revenue" should auto-map to canonical 611 with an AI badge.
    assert "Sales revenue" in r.text
    assert "611" in r.text
    assert "AI" in r.text
    # The unrelated source stays unmapped / flagged for review.
    assert "nemapat" in r.text or "REVIZUIRE" in r.text


def test_mapare_correction_marks_row_manual() -> None:
    # Build a fresh table and grab its id from the correction form action.
    page = client.get("/mapare").text
    tabel_id = re.search(r"/mapare/([0-9a-f]{32})/corectie", page).group(1)
    r = client.post(
        f"/mapare/{tabel_id}/corectie",
        data={"rand": "5", "cont_canonic_cod": "612", "surse_text": "9999 | zzz | P&L"},
    )
    assert r.status_code == 200
    assert "MANUAL" in r.text


def test_planning_get_generates_monthly_outlook() -> None:
    r = client.get("/planning")
    assert r.status_code == 200
    assert "Outlook" in r.text
    # 12 month columns rendered.
    assert "L12" in r.text
    # manual override badge for the 10% / 0% rows.
    assert "Procent efectiv" in r.text


def test_planning_post_respects_manual_override() -> None:
    r = client.post(
        "/planning",
        data={"an": "2026", "assumptions": "venituri | 1000 | 5 | 0"},
    )
    assert r.status_code == 200
    # 0% manual => flat line; January equals the base 1,000.
    assert "1,000" in r.text
