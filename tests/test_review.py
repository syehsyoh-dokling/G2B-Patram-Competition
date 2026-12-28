"""Patram's review of the engine results: agree, reject, correct, send back. No GPU needed."""
import copy
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "track3"))
import review  # noqa: E402
import run_trust  # noqa: E402
import trust  # noqa: E402

TODAY = date(2026, 12, 18)
CASES = {c["case_id"]: c for c in run_trust.load_cases("cases", 0)}


def gold(cid="inv_001"):
    return copy.deepcopy(CASES[cid]["gold_fields"])


def says(verdict, note="See the check results.", **fields):
    return json.dumps({"verdict": verdict, "note": note, "fields": [{"name": k.replace("__", "."), "value": v} for k, v in fields.items()]})


def run(a, b=None, **answers):
    """Run the loop with scripted answers; also return the prompts that were asked.

    Without a scripted answer the targeted re-read confirms what read A says."""
    asked = {}

    def ask(key, prompt, zoom):
        asked[key] = prompt
        assert bool(zoom) == key.endswith("_header") or key.startswith(("gstin", "again", "part_")) or "_large" in key
        if key in ("date", "totals") or key.startswith("gstin"):
            return answers.get(key, "[]")
        if key not in answers and key.startswith("recheck"):
            return json.dumps(trust.flatten(a))
        if key == "marks":
            return answers.get(key, '{"altered": []}')
        if key == "rates":
            return answers.get(key, '{"rates": null}')
        if key.startswith("rows") or key.startswith("discount"):
            return answers.get(key, '{"rows": null}')
        if key.startswith(("table_", "totals_", "place", "part_")):  # version 7
            return answers.get(key, "null")
        if key.startswith("again"):
            return answers.get(key, "null")
        return answers[key]

    return review.run(a, b if b is not None else copy.deepcopy(a), ask, TODAY), asked


def status(res):
    return {k: v["status"] for k, v in review.judge(res, TODAY).items()}


def decision(res):
    return review.final_report(res, TODAY)["decision"]


def test_agree_keeps_the_engine_result():
    res, asked = run(gold(), review1=says("AGREE"))
    assert decision(res) == "APPROVE" and set(status(res).values()) == {"ACCEPT"} and list(asked) == ["date", "rates", "table_columns", "recheck_header", "marks", "review1"]
    res, _ = run(gold("inv_032"), review1=says("AGREE"))
    assert decision(res) == "FLAG"


def test_nothing_is_approved_against_patram_and_no_flag_is_removed_by_it():
    for named in ({}, {"invoice_number": None}):
        res, _ = run(gold(), review1=says("REJECT", **named))
        assert decision(res) == "REVIEW" and "Patram does not agree" in " ".join(review.final_report(res, TODAY)["findings"])
        res, _ = run(gold("inv_032"), review1=says("REJECT", **named))
        assert decision(res) == "FLAG" and "Patram does not agree" in " ".join(review.final_report(res, TODAY)["findings"])


def test_altered_values_go_to_a_person():
    for cid in ("inv_001", "inv_032"):
        res, _ = run(gold(cid), marks='{"altered": ["grand_total"]}', review1=says("AGREE"))
        assert status(res)["grand_total"] == "REVIEW" and decision(res) == "REVIEW"
    res, _ = run(gold(), marks='{"altered": ["line_items", "place_of_supply"]}', review1=says("AGREE"))
    s = status(res)
    assert s["line1.amount"] == s["place_of_supply_state_code"] == "REVIEW" and s["grand_total"] == "ACCEPT"
    assert decision(run(gold(), marks="```json\n[]\n```", review1=says("AGREE"))[0]) == "APPROVE"
    res, _ = run(gold(), marks="I see nothing", review1=says("AGREE"))
    assert decision(res) == "REVIEW" and "ACCEPT" not in status(res).values()


def per_line(rates=(5, 18), date_="2026-01-10"):
    f = gold()
    f.pop("gst_rate_percent", None)
    f.update(cgst_rate_percent=None, sgst_rate_percent=None, igst_rate_percent=None, invoice_date=date_, round_off=0,
             line_items=[dict(description="x", hsn="1", quantity=2, rate=500, amount=1000, gst_rate_percent=r) for r in rates])
    tax = sum(10 * r for r in rates)
    same = f["supplier_gstin"][:2] == f["place_of_supply_state_code"]
    f.update(taxable_value=1000 * len(rates), cgst=tax / 2 if same else 0, sgst=tax / 2 if same else 0, igst=0 if same else tax,
             grand_total=1000 * len(rates) + tax)
    return f


def test_rate_per_line():
    res, _ = run(per_line(), review1=says("AGREE"))
    s = status(res)
    assert decision(res) == "APPROVE" and set(s.values()) == {"ACCEPT"} and "line2.gst_rate_percent" in s and "gst_rate_percent" not in s
    bad = per_line()
    bad["line_items"][1]["gst_rate_percent"] = 5
    res, _ = run(bad, review1=says("AGREE"))
    assert decision(res) == "FLAG" and status(res)["line2.gst_rate_percent"] == "REVIEW"
    assert "added up over the lines" in review.final_report(res, TODAY)["findings"][0]
    del bad["line_items"][1]["gst_rate_percent"]
    assert decision(run(bad, review1=says("AGREE"))[0]) == "REVIEW"


def test_rates_per_item_are_used_only_if_the_tax_fits_or_two_looks_agree():
    f = per_line()
    for li in f["line_items"]:
        del li["gst_rate_percent"]
    f.update(cgst_rate_percent=5, sgst_rate_percent=18, igst_rate_percent=0)
    res, asked = run(f, rates='{"rates": [5, 18]}', review1=says("AGREE"))
    assert "rates" in asked and decision(res) == "APPROVE" and set(status(res).values()) == {"ACCEPT"}
    for bad in ('{"rates": null}', '{"rates": [5]}', '{"rates": [5, 5]}', "none", '{"rates": [5, null]}'):
        res, _ = run(f, rates=bad, review1=says("AGREE"))
        assert decision(res) == "FLAG" and "line1.gst_rate_percent" not in status(res)
    one = copy.deepcopy(gold())
    one["line_items"] = one["line_items"][:1]
    assert "rates" not in run(one, review1=says("AGREE"))[1]  # with one item there is only one rate


def test_one_rate_fits_the_tax_but_an_item_prints_another():
    """rates_021: the seller charged 18% on everything, although one item says 5%. This got through before version 4."""
    f, n = gold(), len(gold()["line_items"])
    rate = trust.flatten(f)["gst_rate_percent"]
    printed = [rate] * (n - 1) + [5 if rate != 5 else 18]
    rows = json.dumps({"rows": [{"amount": li["amount"], "gst_percent": r} for li, r in zip(f["line_items"], printed)]})
    looks = {"rates": json.dumps({"rates": printed}), "rows": rows, "rows_large": rows, "review1": says("AGREE")}
    res, _ = run(f, **looks)
    assert decision(res) == "FLAG"
    res, _ = run(f, **{**looks, "rows": "null", "rows_large": "null"})
    assert decision(res) == "APPROVE"  # one look alone is not enough to accuse the seller


def test_lost_separator_in_the_invoice_number_is_no_difference():
    f = gold()
    again = {**trust.flatten(f), "invoice_number": re.sub("[^A-Z0-9]", "", f["invoice_number"])}
    res, _ = run(f, recheck_header=json.dumps(again), review1=says("AGREE"))
    assert decision(res) == "APPROVE" and trust.flatten(res["a"])["invoice_number"] == f["invoice_number"]


def test_date_is_copied_as_printed_and_read_by_code():
    for t, want in (("02-10-25", "2025-10-02"), ("2 Oct 2025", "2025-10-02"), ("29Jan2026", "2026-01-29"), ("2025-10-02", "2025-10-02"),
                    ("13/12/2025", "2025-12-13"), ("12/13/2025", None), ("soon", None), (None, None), ("031225", None)):
        assert review.printed_date(t) == want, t
    f = gold()
    f["invoice_date"] = "2025-02-10"
    res, _ = run(f, date='"02-10-25"', review1=says("AGREE"))
    assert trust.flatten(res["a"])["invoice_date"] == "2025-10-02" and decision(res) == "APPROVE"
    res, _ = run(f, date='{"invoice_date": "03-10-25"}', review1=says("AGREE"))
    assert status(res)["invoice_date"] == "REVIEW" and decision(res) == "REVIEW"


def block(f, **other):
    rows = {"Taxable Value": f["taxable_value"], "CGST @ 9%": f["cgst"], "SGST @ 9%": f["sgst"], "Round off": f["round_off"], "Grand Total": f["grand_total"]}
    return json.dumps([{"label": k, "amount": f"Rs. {other.get(k.split()[0], v):,.2f}"} for k, v in rows.items()])


def test_totals_block_repairs_misread_taxes_but_never_a_grand_total():
    f = gold()
    assert f["cgst"] > 0
    bad = copy.deepcopy(f)
    bad["cgst"] = bad["sgst"] = 1.25
    res, _ = run(bad, totals=block(f), review1=says("AGREE"))
    assert decision(res) == "APPROVE" and trust.flatten(res["a"])["cgst"] == f["cgst"]
    wrong = copy.deepcopy(f)
    wrong["grand_total"] += 100  # printed like this
    res, _ = run(wrong, totals=block(f), review1=says("AGREE"))
    assert decision(res) == "REVIEW" and trust.flatten(res["a"])["grand_total"] == wrong["grand_total"]
    assert decision(run(wrong, totals=block(wrong), review1=says("AGREE"))[0]) == "FLAG"
    assert "totals" not in run(f, review1=says("AGREE"))[1]


def test_gstin_from_enlarged_parts_needs_a_check_digit_and_a_close_value():
    f = gold()
    right = f["supplier_gstin"]
    bad = {**copy.deepcopy(f), "supplier_gstin": right[:4] + "Q" + right[5:]}
    res, asked = run(bad, gstin_top=json.dumps([" ".join(right)]), review1=says("AGREE"))
    assert decision(res) == "APPROVE" and "gstin_left" not in asked
    far = CASES["inv_010"]["gold_fields"]["supplier_gstin"]
    assert review._distance(far, right) > 4
    res, asked = run(bad, gstin_top=json.dumps([far, bad["supplier_gstin"]]), review1=says("AGREE"))
    assert decision(res) == "FLAG" and "gstin_mid" in asked


def test_gstin_with_spaces_is_the_same_gstin():
    f = gold()
    f["supplier_gstin"] = " ".join(f["supplier_gstin"])
    assert decision(run(f, review1=says("AGREE"))[0]) == "APPROVE"


def test_old_rates_are_right_only_on_old_invoices():
    assert decision(run(per_line((28, 12), "2025-09-21"), review1=says("AGREE"))[0]) == "APPROVE"
    res, _ = run(per_line((28, 12), "2025-09-22"), review1=says("AGREE"))
    assert decision(res) == "FLAG" and "12%, 28%" in review.final_report(res, TODAY)["findings"][0]


def test_correction_of_a_misread_is_confirmed_and_used():
    bad, right = gold(), gold()["grand_total"]
    bad["grand_total"] = right * 10
    res, asked = run(bad, review1=says("CORRECT", grand_total=right), reread1_page=json.dumps({"grand_total": right}), review2=says("AGREE"))
    assert res["changed"] == {"grand_total": right} and decision(res) == "APPROVE"
    assert set(status(res).values()) == {"ACCEPT"}
    assert str(right) not in asked["reread1_page"] and f"{right:,.2f}" not in asked["reread1_page"], "the re-read must be blind"


def test_a_real_invoice_error_cannot_be_corrected_away():
    f = gold("inv_032")  # the printed grand total is wrong
    want = round(f["taxable_value"] + f["cgst"] + f["sgst"] + f["igst"] + f["round_off"], 2)
    printed = json.dumps({"grand_total": f["grand_total"]})
    res, _ = run(f, review1=says("CORRECT", grand_total=want), reread1_page=printed, review2=says("AGREE"))
    assert res["changed"] == {} and decision(res) == "FLAG"
    res, _ = run(f, review1=says("CORRECT", grand_total=want), reread1_page=printed, review2=says("CORRECT", grand_total=want))
    assert decision(res) == "FLAG" and status(res)["grand_total"] == "REVIEW"


def test_new_value_without_an_engine_that_confirms_it_goes_to_a_person():
    res, _ = run(gold(), review1=says("CORRECT", invoice_number="SYN/26-27/999"),
                 reread1_header=json.dumps({"invoice_number": "SYN/26-27/999"}), review2=says("AGREE"))
    assert status(res)["invoice_number"] == "REVIEW" and decision(res) == "REVIEW"


def test_reads_that_differ_are_read_again_before_the_review():
    b = gold()
    b["line_items"][0]["amount"] = 9999.0
    res, asked = run(gold(), b, review1=says("AGREE"))
    assert "line1.amount" in asked["recheck_page"] and "9999" not in asked["recheck_page"]
    assert decision(res) == "APPROVE" and status(res)["line1.amount"] == "ACCEPT"


def misread(cid, name, value):
    f = gold(cid)
    f[name] = value
    return f


def test_misread_gstin_is_read_again_and_fixed():
    right = gold()["supplier_gstin"]
    bad = misread("inv_001", "supplier_gstin", right[:2] + "Z" + right[2:])
    spaced = json.dumps({"supplier_gstin": " ".join(right), "invoice_number": " ".join(gold()["invoice_number"])})
    res, asked = run(bad, recheck_header=spaced, review1=says("AGREE"))
    assert bad["supplier_gstin"] not in asked["recheck_header"], "the re-read must be blind"
    assert res["changed"] == {"supplier_gstin": right} and decision(res) == "APPROVE"
    as_list = json.dumps({"supplier_gstin": list(right), "invoice_number": gold()["invoice_number"]})
    assert decision(run(bad, recheck_header=as_list, review1=says("AGREE"))[0]) == "APPROVE"


def test_gstin_that_is_really_wrong_stays_flagged():
    res, _ = run(gold("inv_018"), review1=says("AGREE"))
    assert decision(res) == "FLAG" and res["changed"] == {}


def test_gstin_that_stays_unclear_goes_to_a_person():
    right = gold()["supplier_gstin"]
    bad, other = right[:7] + "8" + right[8:], right[:7] + "3" + right[8:]
    f = misread("inv_001", "supplier_gstin", bad)
    again = json.dumps({**trust.flatten(f), "supplier_gstin": other})
    assert decision(run(f, recheck_header=again, review1=says("AGREE"))[0]) == "REVIEW"
    # one valid read, one invalid, and the invalid one is seen again
    assert decision(run(f, gold(), review1=says("AGREE"))[0]) == "REVIEW"


def test_invoice_number_has_no_rule_so_a_third_read_must_agree():
    f = misread("inv_001", "invoice_number", "SYN/26-27/155")
    res, _ = run(f, recheck_header=json.dumps(trust.flatten(gold())), review1=says("AGREE"))
    assert status(res)["invoice_number"] == "REVIEW" and decision(res) == "REVIEW" and res["changed"] == {}


def test_header_outside_the_enlarged_part_is_read_from_the_page():
    n = gold()["invoice_number"]
    res, asked = run(gold(), recheck_header='{"invoice_number": null}', recheck_page=json.dumps({"invoice_number": n}), review1=says("AGREE"))
    assert "recheck_page" in asked and decision(res) == "APPROVE"


def test_value_that_only_one_read_could_see_is_not_guessed_again():
    b = misread("inv_001", "grand_total", None)
    res, asked = run(gold(), b, review1=says("AGREE"))
    assert "recheck_page" not in asked and status(res)["grand_total"] == "REVIEW" and decision(res) == "REVIEW"


def test_correction_that_changes_nothing_counts_as_agreement():
    f = gold()
    f.pop("gst_rate_percent")
    f.update(cgst_rate_percent=2.5, sgst_rate_percent=2.5, igst_rate_percent=0)
    for same in (dict(igst=0.0), dict(gst_rate_percent=5), dict(cgst_rate_percent="2.5"), dict(grand_total=f["grand_total"], sgst=f["sgst"])):
        res, asked = run(f, review1=says("CORRECT", **same))
        assert decision(res) == "APPROVE" and res["rounds"][0]["empty"] and "review2" not in asked, same
    res, _ = run(f, review1=says("CORRECT", igst=0.0, grand_total=1.0), reread1_page='{"grand_total": 1.0}', review2=says("AGREE"))
    assert decision(res) == "REVIEW", "a real proposal next to an empty one still counts"
    assert "cgst_rate_percent = 2.5" in asked["review1"] and "igst = not printed on the page" in asked["review1"]


def test_header_image_is_enlarged_but_not_bigger_than_a_page(tmp_path):
    from PIL import Image
    for c in (CASES["inv_001"], CASES["inv_005"]):
        review.header_image(run_trust.SETS["cases"] / c["image"], tmp_path / "h.png")
        w, h = Image.open(tmp_path / "h.png").size
        assert w > 1240 and w * h <= review.MAX_PIXELS


def test_unusable_answers_never_pass_silently():
    for bad in ("", "I agree", '{"verdict": "APPROVE"}', '{"verdict": ["AGREE"]}', '{"verdict": "CORRECT", "fields": "x"}'):
        res, _ = run(gold(), review1=bad)
        assert decision(res) == "REVIEW"
    res, _ = run(gold(), review1=says("REREAD", grand_total=None), reread1_page="nothing", review2=says("AGREE"))
    assert status(res)["grand_total"] == "REVIEW" and decision(res) == "REVIEW"
    res, asked = run(None, gold())
    assert list(asked) == ["again_A", "part_header", "table_columns", "part_totals"]  # asked once more, then in parts, then it is for a person
    assert decision(res) == "REVIEW" and "ACCEPT" not in status(res).values()


def test_odd_model_output_does_not_crash():
    odd = trust.clean({"line_items": ["x", None, {"amount": [1]}], "unreadable_fields": 5, "grand_total": {}, "buyer_gstin": 7,
                       "supplier_gstin": 12, "invoice_date": 3, "document_title": 4, "confident": "yes"})
    res, _ = run(odd, review1=says("REREAD", line1__amount=1, grand_total=2), reread1_page='{"line1.amount": "5", "grand_total": []}',
                 review2=says("AGREE"))
    assert decision(res) == "REVIEW"


def test_rates_are_added_up_and_unregistered_buyer_is_none():
    f = gold()
    f.pop("gst_rate_percent")
    f.update(cgst_rate_percent=2.5, sgst_rate_percent="2.5", igst_rate_percent=0)
    assert trust.flatten(f)["gst_rate_percent"] == 5.0 and set(trust.judge(f, f, "rules", TODAY)["gst_rate_percent"].values()) >= {"ACCEPT"}
    f = gold("inv_002")
    f["buyer_gstin"] = "Unregistered (consumer)"
    assert trust.flatten(f)["buyer_gstin"] is None


def test_reread_of_the_rate_asks_for_the_printed_parts():
    f = gold()
    f["gst_rate_percent"] = 2.5
    res, asked = run(f, review1=says("REREAD", gst_rate_percent=None), review2=says("AGREE"),
                     reread1_page='{"cgst_rate_percent": 2.5, "sgst_rate_percent": 2.5, "igst_rate_percent": 0}')
    assert "cgst_rate_percent" in asked["reread1_page"] and decision(res) == "APPROVE"


def test_note_is_shown_only_when_backed_by_the_engines():
    rep = review.tool_report(gold("inv_032"), gold("inv_032"), TODAY)
    total = f"{gold('inv_032')['grand_total']:,.2f}"
    assert rep["decision"] == "FLAG" and total in rep["findings"][0]
    ok = f"The grand total {total} does not match the sum. Do not approve it; ask the supplier for a corrected invoice."
    assert review.final_text(ok, rep) == {"text": ok, "by": "patram", "rejected_because": None}
    for text in ("The total should be 77777.77.", "All checks passed and it is approved.", "", "word " * 100):
        out = review.final_text(text, rep)
        assert out["by"] == "code" and "Do not pay yet" in out["text"]


def test_every_case_gets_a_report():
    for c in CASES.values():
        f = c["gold_fields"]
        rep = review.tool_report(f, f, TODAY)
        assert (rep["findings"] == []) == (rep["decision"] == "APPROVE"), c["case_id"]
        assert review.verify(review.plain_text(rep), rep) is None, (c["case_id"], review.plain_text(rep))


def test_reread_prompt_names_table_rows_only_when_asked_for():
    assert "line1" not in review.reread_prompt(["invoice_number", "supplier_gstin"])
    assert "line1, line2" in review.reread_prompt(["line2.amount"])


def test_a_page_without_a_usable_answer_is_read_once_more():
    f = gold()
    res, asked = run(None, f, again_A=json.dumps(f), recheck_header=json.dumps(trust.flatten(f)), review1=says("AGREE"))
    assert "again_A" in asked and "again_B" not in asked and decision(res) == "APPROVE"


def test_rows_with_their_rates_count_only_if_every_sum_fits():
    f = per_line()
    good = json.dumps({"rows": [{"amount": li["amount"], "gst_percent": li["gst_rate_percent"]} for li in f["line_items"]]})
    wrong = json.dumps({"rows": [{"amount": li["amount"], "gst_percent": 12} for li in f["line_items"]]})
    for li in f["line_items"]:
        del li["gst_rate_percent"]
    f.update(cgst_rate_percent=5, sgst_rate_percent=18, igst_rate_percent=0)
    res, asked = run(f, rows=good, review1=says("AGREE"))
    assert "rows" in asked and "rows_large" not in asked and decision(res) == "APPROVE"
    res, asked = run(f, rows=wrong, review1=says("AGREE"))
    assert "rows_large" in asked and decision(res) == "FLAG"  # rates that do not give the printed tax never count


def test_letters_and_digits_that_look_alike_in_a_gstin():
    assert trust.rules.gstin_lookalike("270UJCP6180E1ZQ") == "27OUJCP6180E1ZQ"
    right = gold()["supplier_gstin"]
    wrong = right[:-1] + ("A" if right[-1] != "A" else "B")
    assert trust.rules.gstin_lookalike(wrong) != right or trust.rules.gstin_ok(wrong)


def test_printed_rates_of_a_wrong_tax():
    """The tax fits no rate, and two looks at the table copy the same rates: the check then uses these, and the invoice stays wrong."""
    a = {"line_items": [{"quantity": 1, "rate": 100, "amount": 100.0}, {"quantity": 1, "rate": 200, "amount": 200.0}], "taxable_value": 300.0,
         "cgst_rate_percent": 0, "sgst_rate_percent": 0, "igst_rate_percent": 0, "cgst": 10.0, "sgst": 10.0, "igst": 0.0, "round_off": 0.0, "grand_total": 320.0,
         "supplier_gstin": "x", "buyer_gstin": None, "invoice_date": "2026-05-01", "invoice_number": "1", "place_of_supply_state_code": "27"}
    rows = '{"rows": [{"amount": 100, "gst_percent": "5%"}, {"amount": 200, "gst_percent": "18%"}]}'
    x, y = review._printed_rates(a, a, ['{"rates": [18, 5]}', rows, rows], review.trust.rules.date.today())
    assert [li["gst_rate_percent"] for li in x["line_items"]] == [5, 18] and "igst_rate_percent" not in y
    assert review._printed_rates(a, a, ['{"rates": [18, 5]}', rows, "null"], review.trust.rules.date.today())[0] is a  # one look is not enough


def test_taxes_of_a_torn_page_are_not_zero():
    """new_033 of fresh7: the totals were torn off and the taxes came back as 0."""
    f = gold()
    f.update(taxable_value=None, grand_total=None, round_off=None, cgst=0, sgst=0, igst=0, cgst_rate_percent=0, sgst_rate_percent=0, igst_rate_percent=0)
    res, _ = run(f, review1=says("AGREE"))
    s = status(res)
    assert decision(res) == "REVIEW" and all(s[k] != "ACCEPT" for k in ("cgst", "sgst", "igst", "gst_rate_percent", "grand_total"))
