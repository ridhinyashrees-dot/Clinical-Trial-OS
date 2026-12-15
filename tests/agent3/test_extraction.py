from agent3.extraction import canonical_disease, ground, rule_extract
from agent3.schemas import AnswerUpdate, LabUpdate, PendingQuestion, Update


def test_rules_extract_english_profile():
    u = rule_extract("I am a 30 year old woman with asthma")
    assert (u.age, u.sex, u.disease) == (30, "female", "Asthma")


def test_rules_extract_tamil_and_tanglish():
    u = rule_extract("எனக்கு ௩௦ வயது, ஆஸ்துமா, நான் பெண்")
    assert (u.age, u.sex, u.disease) == (30, "female", "Asthma")
    u = rule_extract("enakku 45 vayasu, COPD irukku, naan male")
    assert (u.age, u.sex, u.disease) == (45, "male", "COPD")


def test_months_are_not_taken_as_years():
    assert rule_extract("my baby is 8 months old").age is None


def test_bare_number_answers_age_only_when_age_is_pending():
    assert rule_extract("32", [PendingQuestion("age", "essential", "age")]).age == 32
    assert rule_extract("32").age is None


def test_lab_value_with_unit_and_pending_bare_number():
    u = rule_extract("my vitamin D is 15 ng/mL")
    assert u.labs and u.labs[0].value == 15 and u.labs[0].unit == "ng/ml"
    pending = [PendingQuestion("lab:serum 25-hydroxyvitamin d", "lab", "x", param="serum 25-hydroxyvitamin d", unit="ng/ml")]
    u = rule_extract("15", pending)
    assert u.labs and u.labs[0].value == 15


def test_numbered_yes_no_answers_map_to_the_right_question():
    pending = [PendingQuestion(f"manual:q{i}", "manual", f"Q{i}") for i in range(1, 4)]
    u = rule_extract("1 no 2 yes 3 not sure", pending)
    assert {(a.key, a.answer) for a in u.answers} == {
        ("manual:q1", "no"), ("manual:q2", "yes"), ("manual:q3", "unsure")}


def test_plain_yes_is_ambiguous_with_several_open_questions():
    pending = [PendingQuestion(f"manual:q{i}", "manual", f"Q{i}") for i in range(1, 3)]
    assert rule_extract("yes", pending).answers == []


def test_single_question_plain_answers_in_three_languages():
    q = [PendingQuestion("manual:x", "manual", "X")]
    for word, expected in (("no", "no"), ("illai", "no"), ("இல்லை", "no"), ("aama", "yes"), ("ஆம்", "yes")):
        assert rule_extract(word, q).answers[0].answer == expected


def test_ground_drops_values_the_patient_never_wrote():
    proposed = Update(age=99, sex="male", disease="COPD", medications=["warfarin"],
                      labs=[LabUpdate(value=7.0, unit="ng/ml")],
                      answers=[AnswerUpdate(key="manual:ghost", answer="yes")])
    out = ground(proposed, "I am 30 with asthma and take salbutamol", [])
    assert out.age is None and out.sex is None and out.disease is None
    assert out.medications is None and out.labs == [] and out.answers == []


def test_ground_keeps_what_was_written():
    proposed = Update(age=30, sex="female", disease="asthma", medications=["salbutamol"])
    out = ground(proposed, "I am a 30 year old woman with asthma, I take salbutamol", [])
    assert (out.age, out.sex, out.disease, out.medications) == (30, "female", "Asthma", ["salbutamol"])


def test_canonical_disease_aliases():
    assert canonical_disease("TB") == "Pulmonary Tuberculosis"
    assert canonical_disease("diabetes") is None
