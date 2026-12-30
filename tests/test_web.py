import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from blindspot.session import LIMITS
from blindspot.web.app import FILES, SLOT, WEB, create_app, export_site

EVIL = "</script><script>alert(1)</script>"


def result(agent="agent_a", said=EVIL):
    item = dict(id="i1", source="blindspot", type="failed_settled", record_id="pay_1", amount=485_000, message=said,
                agent_missed=True, resolution=None, title="Failed payment settled")
    return dict(agent=agent, month="August 2026", payments=214, planted=30, seconds=3.1,
                gate=dict(passed=True, rules=[]), halted=None, why=None, map=[], items=[item], gaps=[],
                match_rate=dict(agent=1.0, checked=.99), decision="DON'T SIGN", limits=LIMITS)


@pytest.fixture
def folder(tmp_path):
    for name in ("agent_a", "agent_b"):
        (tmp_path / f"{name}.json").write_text(json.dumps(result(name)), encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(folder):
    return TestClient(create_app(folder))


def post(client, agent="agent_a", **body):
    return client.post(f"/api/results/{agent}/resolve", json={"item_id": "i1", "reason": "refunded on 2 Sep"} | body)


def test_pages_and_results_are_served(client):
    assert client.get("/").text == client.get("/index.html").text
    for name in ("index.html", "results.html", "try.html"):
        page = client.get(f"/{name}")
        assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    assert client.get("/app.py").status_code == 404
    assert [r["agent"] for r in client.get("/api/results").json()] == ["agent_a", "agent_b"]


def test_resolving_changes_the_decision_and_is_saved(client, folder):
    assert post(client).json()["decision"] == "SIGN"
    saved = json.loads((folder / "agent_a.json").read_text(encoding="utf-8"))
    assert (saved["decision"], saved["items"][0]["resolution"]) == ("SIGN", "refunded on 2 Sep")


@pytest.mark.parametrize("reason", ["", "  "])
def test_blank_reason_is_refused_and_nothing_changes(client, folder, reason):
    before = (folder / "agent_a.json").read_bytes()
    answer = post(client, reason=reason)
    assert answer.status_code == 422 and answer.json()["detail"] == "Write a reason before resolving this."
    assert (folder / "agent_a.json").read_bytes() == before


def test_unknown_agent_or_item_is_not_found(client):
    assert post(client, agent="nobody").status_code == 404
    assert post(client, agent="..%2Fagent_a").status_code == 404
    assert post(client, item_id="nope").status_code == 404


def test_other_sites_cannot_use_the_local_server(client):
    assert client.get("/api/results", headers={"host": "evil.example"}).status_code == 400


def test_export_holds_the_results_and_escapes_agent_text(folder, tmp_path):
    out = tmp_path / "site"
    export_site(folder, out)
    page = (out / "results.html").read_text(encoding="utf-8")
    assert LIMITS in page and "agent_b" in page
    assert EVIL not in page and page.count("<script") == source("results.html").count("<script")


def source(name):
    return (WEB / name).read_text(encoding="utf-8")


def test_an_export_has_every_file_and_knows_it_has_no_server(folder, tmp_path):
    export_site(folder, tmp_path / "site")
    assert {p.name for p in (tmp_path / "site").iterdir()} == {*FILES, "records.json", "checker.zip"}
    for name in ("results.html", "try.html"):
        assert SLOT in source(name) and SLOT not in (tmp_path / "site" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", FILES)
def test_links_between_the_pages_lead_somewhere(name):
    if name.endswith(".html"):
        for link in re.findall(r'(?:href|src)="([^"#:]+?)(?:#[^"]*)?"', source(name)):
            assert link in {*FILES, "./", "records.json"}, link


@pytest.mark.parametrize("name", FILES)
def test_no_page_builds_html_from_data(name):
    assert not any(word in source(name) for word in ("innerHTML", "insertAdjacentHTML", "document.write", "outerHTML"))


def test_page_says_when_the_agents_words_are_reworded():
    assert "r.reworded" in source("results.html")


def test_the_landing_page_shows_only_what_the_saved_results_say():
    page, data = source("index.html"), Path(__file__).parents[1] / "data"
    load = lambda name: json.loads((data / name).read_text(encoding="utf-8"))
    paid = {p["id"]: p["amount"] for p in load("months/demo.json")["payments"]}
    records = json.loads(re.search(r'<script id="records" type="application/json">(.*?)</script>', page)[1])
    agents = {name: load(f"sample_results/agent_{name}.json") for name in "abc"}
    missed = [(x["record"], kind["title"], x) for kind in agents["a"]["map"] for x in kind["examples"] if x["result"] == "missed"]
    assert records["missed"] == [[paid[i], x["amount"], title, x["said"].startswith("Matched")] for i, title, x in missed]
    assert sorted(records["paid"]) == sorted(v for k, v in paid.items() if k not in {i for i, _, _ in missed})
    rows = re.findall(r'data-hid="(\d+)" data-missed="(\d+)"><h3>Agent (.)</h3>', page)
    assert [(int(h), int(m)) for h, m, _ in rows] == [(r["planted"], r["planted"] - sum(k["caught"] for k in r["map"])) for r in agents.values()]
