"""The two switches added after the evaluations beyond LongMemEval-S."""

from ledger.subjects import different_people, fact_subject
from ledger.temporal import dates_in


def test_dates_in_reads_written_out_days():
    ref = "2023-07-01T10:00"
    assert dates_in("Which yoga studio was I going to on 14 June 2023?", ref) == ["2023-06-14"]
    assert dates_in("on June 14, 2023", ref) == ["2023-06-14"]
    assert dates_in("on 3rd May", ref) == ["2023-05-03"]
    assert dates_in("on 20 July", ref) == ["2022-07-20"]          # not after the reference
    assert dates_in("as of 2023-06-14", ref) == ["2023-06-14"]
    assert dates_in("What did I do last week?", ref) == []
    assert dates_in("in June 2023", ref) == []
    assert dates_in("on 31 February 2023", ref) == []


def test_fact_subject():
    assert fact_subject("The user's Spanish tutor is Ines Vidal.") == "user"
    assert fact_subject("The user's sister has a Spanish tutor named Elena.") == "rel:sister"
    assert fact_subject("The user's older brother lives in Pune.") == "rel:brother"
    assert fact_subject("Farah has a Spanish tutor named Carmen Serrano.") == "name:farah"
    assert fact_subject("The assistant suggested Brooks Ghost 16.") == "assistant"


def test_different_people_only_in_clear_cases():
    user = "The user's Spanish tutor is Ines Vidal."
    assert different_people(user, "Farah has a Spanish tutor named Carmen Serrano.")
    assert different_people(user, "The user's sister has a Spanish tutor named Elena.")
    assert not different_people(user, "The user's Spanish tutor is now Carmen Serrano.")
    # the same pet or person named on both sides stays connected
    assert not different_people("The user's dog Biscuit is registered at Pawprint.",
                                "Biscuit is registered at Old Mill Animal Clinic.")
    assert not different_people("The user's daughter's swimming coach is Renata Solis.",
                                "The user's daughter's swimming coach is now Viktor Hale.")
    assert not different_people("The user lives in Pune.", "The assistant noted the move.")


def test_month_names_need_a_capital():
    assert dates_in("Which studio did I go to on 3 May 2023?", "2023-07-01") == ["2023-05-03"]
    assert dates_in("How often may 2 people share a desk?", "2023-07-01") == []


def _fact(fid, text, said, newer=None, origin="user"):
    return {"fid": fid, "text": text, "kind": "user_fact", "mentioned_at": said,
            "event_date": None, "valid_from": said, "superseded_by": newer,
            "source_turn_ids": f'["{fid.split(":")[0]}:t0"]', "origin": origin}


def test_render_marks_the_value_in_force_and_ignores_other_peoples_facts():
    from ledger.memory import Ledger, LedgerConfig

    frows = {
        "s1:f0": _fact("s1:f0", "The user goes to Juniper Room for yoga.", "2023-06-09", "s2:f0"),
        "s2:f0": _fact("s2:f0", "The user goes to Copper Moon Yoga now.", "2023-06-20", "s3:f0"),
        "s3:f0": _fact("s3:f0", "Farah goes to Lantern Yoga.", "2023-06-25"),
    }
    cfg = LedgerConfig(asof_markers=True, subject_guard=True)
    a = {"current_state": False}
    text, _, _ = Ledger._render_memories(None, "ns", {f: 1.0 for f in frows}, frows, 4000, cfg,
                                         a, asof_day="2023-06-14")
    lines = {ln.split(") ", 1)[1].split(" (src")[0]: ln for ln in text.splitlines()[1:]}
    assert "[in force on 2023-06-14" in lines["The user goes to Juniper Room for yoga."]
    assert "[first stated after 2023-06-14" in lines["The user goes to Copper Moon Yoga now."]
    # Farah's fact does not replace the user's: Copper Moon stays current
    assert "[current]" in lines["The user goes to Copper Moon Yoga now."]
    assert "in force" not in lines["Farah goes to Lantern Yoga."]

    off = LedgerConfig()
    text_off, _, _ = Ledger._render_memories(_StoreStub(frows), "ns", {f: 1.0 for f in frows},
                                             frows, 4000, off, a)
    assert "in force" not in text_off and "[superseded on 2023-06-25]" in text_off


class _StoreStub:
    def __init__(self, frows):
        self.store = self
        self.frows = frows

    def fact_chain(self, ns, fid):
        return [self.frows[fid]]


def test_guard_alone_changes_nothing_without_cross_person_links():
    """With no link between two different people, subject_guard renders exactly what the
    frozen Ledger renders."""
    from ledger.memory import Ledger, LedgerConfig

    frows = {
        "s1:f0": _fact("s1:f0", "The user goes to Juniper Room for yoga.", "2023-06-09", "s2:f0"),
        "s2:f0": _fact("s2:f0", "The user goes to Copper Moon Yoga now.", "2023-06-20"),
        "s3:f0": _fact("s3:f0", "The user lives in Pune.", "2023-05-01", "s4:f0"),
        # an assistant statement does not replace the user's fact for the label, but the
        # stored link still brings it into the chain, as before
        "s4:f0": _fact("s4:f0", "The user lives in Mumbai, the assistant noted.", "2023-05-09",
                       origin="assistant"),
    }

    class Chains:
        def fact_chain(self, ns, fid):
            for order in (["s1:f0", "s2:f0"], ["s3:f0", "s4:f0"]):
                if fid in order:
                    return [frows[f] for f in order]
            return [frows[fid]]

    me = type("M", (), {"store": Chains()})()
    a = {"current_state": False}
    for scores in ({"s2:f0": 2.0, "s3:f0": 1.0}, {"s1:f0": 2.0, "s3:f0": 1.0},
                   {"s4:f0": 1.0}, {"s3:f0": 1.0, "s2:f0": 0.5}):
        old, _, _ = Ledger._render_memories(me, "ns", scores, frows, 4000, LedgerConfig(), a)
        new, _, _ = Ledger._render_memories(me, "ns", scores, frows, 4000,
                                            LedgerConfig(subject_guard=True), a)
        assert old == new
