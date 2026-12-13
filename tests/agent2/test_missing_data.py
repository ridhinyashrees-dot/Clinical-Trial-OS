
from agent2.rules.medication_history import evaluate_medication_history
from agent2.schemas import TrialCriterion, EvaluationStatus


def create_criterion(operator="not_contains"):
    return TrialCriterion(
        criterion_id="MED001",
        description="Patient must not use prednisolone",
        category="medication",
        parameter="prednisolone",
        operator=operator,
    )


def test_medication_not_present():
    result = evaluate_medication_history(
        ["salbutamol"],
        create_criterion(),
        history_complete=True
    )

    assert result.status == EvaluationStatus.MET


def test_medication_present():
    result = evaluate_medication_history(
        ["prednisolone"],
        create_criterion()
    )

    assert result.status == EvaluationStatus.NOT_MET


def test_missing_medication_history():
    result = evaluate_medication_history(
        None,
        create_criterion()
    )

    assert result.status == EvaluationStatus.UNKNOWN


def test_required_medication_present():
    result = evaluate_medication_history(
        ["prednisolone"],
        create_criterion("contains")
    )

    assert result.status == EvaluationStatus.MET


def test_unsupported_operator():
    result = evaluate_medication_history(
        ["prednisolone"],
        create_criterion("equals")
    )

    assert result.status == EvaluationStatus.UNKNOWN

def test_drug_class_matching():
    criterion = create_criterion()
    criterion.parameter = "corticosteroids"
    criterion.operator = "not_contains"

    result = evaluate_medication_history(
        ["prednisolone"],
        criterion,
        history_complete=True
    )

    assert result.status == EvaluationStatus.UNKNOWN
    assert result.manual_review_required is True


def test_drug_class_matching_nsaid():
    criterion = create_criterion()
    criterion.parameter = "nsaid"
    criterion.operator = "not_contains"

    result = evaluate_medication_history(
        ["ibuprofen"],
        criterion,
        history_complete=True
    )

    assert result.status == EvaluationStatus.UNKNOWN
    assert result.manual_review_required is True


def test_medication_class_not_found_in_complete_history():
    criterion = create_criterion()
    criterion.parameter = "corticosteroids"
    criterion.operator = "not_contains"

    result = evaluate_medication_history(
        ["salbutamol"],
        criterion,
        history_complete=True
    )

    assert result.status == EvaluationStatus.UNKNOWN


def test_medication_class_absence_from_fully_mapped_history():
    criterion = create_criterion()
    criterion.parameter = "corticosteroids"
    criterion.operator = "not_contains"

    result = evaluate_medication_history(
        ["ibuprofen"],
        criterion,
        history_complete=True,
    )

    assert result.status == EvaluationStatus.UNKNOWN
    assert result.manual_review_required is True
def test_required_medication_missing_in_incomplete_history():
    result = evaluate_medication_history(
        ["salbutamol"],
        create_criterion(),
        history_complete=False
    )

    assert result.status == EvaluationStatus.UNKNOWN
