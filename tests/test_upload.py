"""A friend hides errors in a sample month, uploads it, then enters their list for a score."""
import json
import subprocess
import sys
import zipfile

import pytest
from fastapi.testclient import TestClient

from blindspot.month import Month
from blindspot.upload import MAX_BYTES, MAX_MISTAKES, SAMPLE, BadUpload, answer, check_upload, read_upload, score_upload
from blindspot.web.app import create_app, export_site

TEXT = SAMPLE.read_text(encoding="utf-8")


def edited(change):
    data = json.loads(TEXT)
    change(data)
    return json.dumps(data, indent=1)


def row(data, table, record):
    return next(r for r in data[table] if r["id"] == record)


def fail_a_payment(data):
    row(data, "payments", "pay_uhIqDne0R3KHgX")["status"] = "failed"


def shorten_a_bank_credit(data):
    row(data, "bank", "bnk_2ih5iKQTywUQ0C")["amount"] -= 5_000


def score(text, *mistakes):
    return score_upload(text, [(i, "") for i in mistakes])


# --- Reading the file ---

def test_the_sample_reads_and_has_no_errors_in_it():
    r = check_upload(TEXT)
    assert r["items"] == [] and r["payments"] == 30 and r["decision"] == "SIGN" and r["types"] == 16
    assert read_upload(TEXT) == Month.load(SAMPLE)


def test_a_file_saved_with_a_byte_order_mark_is_read():
    assert read_upload(TEXT.encode("utf-8-sig")) == Month.load(SAMPLE)


def broken(old, new):
    assert old in TEXT
    return TEXT.replace(old, new, 1)


@pytest.mark.parametrize("text, words", [
    ("", ["empty"]),
    (broken('"amount": 39715,', '"amount": 39715'), ["Line 6", "comma"]),
    (broken('"amount": 39715,', '"amount": 39,715,'), ["Line 5"]),
    (broken('"status": "paid",', '"status": "paid,'), ["Line 6", "quote"]),
    (broken('"amount": 39715,', '"amount": "39715",'), ["orders", "order_RnufJZ4W8qM58v", "amount", "whole number", "quotes"]),
    (broken('"amount": 39715,', '"amount": 397.15,'), ["order_RnufJZ4W8qM58v", "whole number"]),
    (broken('"amount": 39715,', '"amount": true,'), ["order_RnufJZ4W8qM58v", "whole number"]),
    (broken('"amount": 39715,', ''), ["order_RnufJZ4W8qM58v", "amount", "missing"]),
    (broken('"amount": 39715,', '"amuont": 39715,'), ["order_RnufJZ4W8qM58v", "amount", "missing"]),
    (broken('"amount": 39715,', '"amount": 39715, "extra": 1,'), ["order_RnufJZ4W8qM58v", "extra"]),
    (broken('"created_on": "2026-08-01"', '"created_on": "1 August"'), ["order_RnufJZ4W8qM58v", "created_on", "2026-08-31"]),
    (broken('"id": "order_RnufJZ4W8qM58v"', '"id": 5'), ["orders", "row 1", "id"]),
    (broken('"orders"', '"oders"'), ["orders", "missing"]),
    ("[]", ["records.json"]),
    ("[" * 100_000, ["read"]),
    ('{"orders": {}}', ["orders"]),
    (broken('"upi": 0', '"upi": "0"'), ["rates"]),
    (broken('"amount": 39715,', '"amount": NaN,'), ["whole number"]),
    (broken('"amount": 39715,', f'"amount": {"9" * 5000},'), ["read"]),
])
def test_a_broken_file_gets_a_message_a_person_can_act_on(text, words):
    with pytest.raises(BadUpload) as error:
        read_upload(text)
    assert all(w in str(error.value) for w in words), str(error.value)


def test_a_file_that_is_not_text_is_refused():
    with pytest.raises(BadUpload, match="not a text file"):
        read_upload(b"\xff\xfe\x00\xd8")


def test_deleting_or_copying_whole_blocks_is_allowed():
    def change(d):
        d["lines"].pop(0)
        d["bank"].append(d["bank"][1])
    assert {i["type"] for i in check_upload(edited(change))["items"]} == {"never_settled", "bank_twice"}


def test_the_first_mistake_a_person_got_past_us_is_now_found():
    text = edited(lambda d: row(d, "orders", "order_RnufJZ4W8qM58v").update(status="not-paid"))
    r = score(text, "order_RnufJZ4W8qM58v")
    assert r["found"] == 1 and r["mistakes"][0]["item"]["type"] == "order_not_marked" and r["others"] == []


def test_findings_do_not_mention_an_agent():
    [item] = check_upload(edited(fail_a_payment))["items"]
    assert item["record_id"] == "pay_uhIqDne0R3KHgX" and item["title"] == "Failed payment settled"
    assert "agent_missed" not in item and check_upload(edited(fail_a_payment))["decision"] == "DON'T SIGN"


# --- Scoring ---

def two(data):
    fail_a_payment(data)
    shorten_a_bank_credit(data)


def test_found_and_missed_are_counted():
    r = score(edited(two), "pay_uhIqDne0R3KHgX", "bnk_2ih5iKQTywUQ0C", "order_9h94QdDQfsf045")
    assert (r["found"], r["hidden"]) == (2, 3)
    assert [m["item"] and m["item"]["type"] for m in r["mistakes"]] == ["failed_settled", "bank_short", None]
    assert r["others"] == []


@pytest.mark.parametrize("record", ["order_RnufJZ4W8qM58v", '  "pay_uhIqDne0R3KHgX", '])
def test_an_order_or_a_sloppily_copied_id_means_its_payment(record):
    assert score(edited(fail_a_payment), record)["found"] == 1


def test_an_id_that_was_deleted_from_the_file_still_counts():
    text = edited(lambda d: d["bank"].remove(row(d, "bank", "bnk_mgxWRSFEszrK5P")))
    r = score(text, "bnk_mgxWRSFEszrK5P")
    assert r["mistakes"][0]["item"]["type"] == "bank_missing"


def test_a_refund_id_means_its_payment():
    text = edited(lambda d: d["lines"].append(row(d, "lines", "rfnd_YOH5CsmtKHxKX3")))
    assert score(text, "rfnd_YOH5CsmtKHxKX3")["found"] == 1


def test_a_changed_line_that_shows_up_in_the_bank_total_counts():
    def change(d):
        row(d, "lines", "pay_uhIqDne0R3KHgX")["net"] += 9_000
    assert score(edited(change), "pay_uhIqDne0R3KHgX")["mistakes"][0]["item"]["type"] == "bank_short"


def test_a_neighbour_in_the_same_settlement_is_not_credited():
    # pay_8U6... shares a settlement with the failed payment, but nothing was found on it.
    assert score(edited(fail_a_payment), "pay_8U6GnDTVx6cEcw")["found"] == 0


def test_one_finding_is_credited_to_one_mistake_only():
    assert score(edited(fail_a_payment), "pay_uhIqDne0R3KHgX", "order_RnufJZ4W8qM58v")["found"] == 1


def test_an_exact_match_is_not_lost_to_a_looser_one():
    r = score(edited(shorten_a_bank_credit), "pay_xWP3JZZoNIjny6", "bnk_2ih5iKQTywUQ0C")
    assert [bool(m["item"]) for m in r["mistakes"]] == [False, True]


def test_findings_that_are_not_on_the_list_are_shown():
    r = score(edited(two), "pay_uhIqDne0R3KHgX")
    assert [i["type"] for i in r["others"]] == ["bank_short"]


def test_one_mistake_with_two_effects_leaves_nothing_unexplained():
    def change(d):
        row(d, "settlements", "setl_APVTrTMupJI7Nh")["utr"] = "wrongreference01"
    r = score(edited(change), "setl_APVTrTMupJI7Nh")
    assert r["found"] == 1 and r["others"] == []


@pytest.mark.parametrize("mistakes, words", [([], "at least one"), ([("  ", "x")], "id"), ([("pay_typo", "")], "pay_typo")])
def test_a_list_we_cannot_use_says_why(mistakes, words):
    with pytest.raises(BadUpload, match=words):
        score_upload(TEXT, mistakes)


# --- The page ---

@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path))


def test_the_old_upload_address_still_works(client):
    page = client.get("/try")
    assert page.status_code == 200 and page.url.path == "/try.html" and 'type="file"' in page.text


def test_the_sample_is_served(client):
    sample = client.get("/api/sample")
    assert sample.text == SAMPLE.read_bytes().decode() and 'filename="records.json"' in sample.headers["content-disposition"]


def test_a_file_can_be_checked_then_scored_and_nothing_is_saved(client, tmp_path):
    text = edited(two)
    assert len(client.post("/api/check", content=text.encode()).json()["items"]) == 2
    answer = client.post("/api/score", json={"text": text, "mistakes": [{"id": "pay_uhIqDne0R3KHgX", "note": "failed it"}]})
    assert (answer.json()["found"], answer.json()["mistakes"][0]["note"]) == (1, "failed it")
    assert list(tmp_path.iterdir()) == []


def test_problems_come_back_as_plain_words(client):
    assert client.post("/api/check", content=b"{").status_code == 422
    assert isinstance(client.post("/api/check", content=b"{").json()["detail"], str)
    for body in (b"{", b'{"text": 5}', b'{"text": "{}", "mistakes": [{"id": 5}]}'):
        answer = client.post("/api/score", content=body)
        assert answer.status_code == 422 and isinstance(answer.json()["detail"], str)


def test_a_huge_file_is_refused(client):
    assert client.post("/api/check", content=b" " * (MAX_BYTES + 1)).status_code == 413


# --- An upload is drawn the way an agent's result is ---

def test_an_upload_has_what_the_pages_draw():
    r = check_upload(edited(two))
    assert r["month"] == "August 2026" and r["agent"] is None and r["map"] == []
    assert r["dots"]["matched"] + r["dots"]["problem"] + r["dots"]["waiting"] == r["payments"]
    assert r["dots"]["problem"] > 0


def test_a_payment_still_on_its_way_is_not_called_a_problem():
    assert check_upload(TEXT)["dots"] == {"matched": 28, "problem": 0, "waiting": 2}


def test_a_month_with_no_payments_can_be_drawn():
    def empty(d):
        for table in ("orders", "payments", "refunds", "settlements", "lines", "bank"):
            d[table] = []
    r = check_upload(edited(empty))
    assert r["payments"] == 0 and r["dots"] == {"matched": 0, "problem": 0, "waiting": 0}


# --- The hosted page has no server, so it runs these same checks in the browser ---

def test_the_browser_gets_the_same_answers_as_the_server(client):
    text, mistakes = edited(two), [{"id": "pay_uhIqDne0R3KHgX", "note": "failed it"}]
    assert json.loads(answer(text)) == client.post("/api/check", content=text.encode()).json()
    assert json.loads(answer(text, json.dumps(mistakes))) == client.post("/api/score", json={"text": text, "mistakes": mistakes}).json()


def test_the_browser_gets_the_same_plain_words_when_something_is_wrong(client):
    assert json.loads(answer("{")) == client.post("/api/check", content=b"{").json()
    many = [{"id": "pay_uhIqDne0R3KHgX", "note": ""}] * (MAX_MISTAKES + 1)
    refused = client.post("/api/score", json={"text": TEXT, "mistakes": many})
    assert refused.status_code == 422 and json.loads(answer(TEXT, json.dumps(many))) == refused.json()


def test_the_exported_checker_runs_alone_and_holds_nothing_private(tmp_path):
    export_site(tmp_path / "none", tmp_path / "site")
    assert (tmp_path / "site" / "records.json").read_bytes() == SAMPLE.read_bytes()
    with zipfile.ZipFile(tmp_path / "site" / "checker.zip") as z:
        names = z.namelist()
        z.extractall(tmp_path / "alone")
    assert not any("private" in n or "agent" in n for n in names)
    code = "import sys; sys.path.insert(0, sys.argv[1]); from blindspot.upload import SAMPLE, answer; print(answer(SAMPLE.read_text(encoding='utf-8')))"
    # -I -S: no installed packages and no project folder, like a browser.
    ran = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(tmp_path / "alone")], capture_output=True, text=True, check=True)
    assert json.loads(ran.stdout) == check_upload(TEXT)


def test_exporting_twice_gives_the_same_checker(tmp_path):
    for name in ("a", "b"):
        export_site(tmp_path / "none", tmp_path / name)
    assert (tmp_path / "a" / "checker.zip").read_bytes() == (tmp_path / "b" / "checker.zip").read_bytes()
