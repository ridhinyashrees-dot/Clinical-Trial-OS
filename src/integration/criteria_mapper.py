"""Adapt Agent 1 criteria fields to Agent 2's existing text-list interface."""

from agent1.schemas import Trial

def map_trial_criteria(trial: Trial) -> tuple[list[str], list[str]]:
    """Return inclusion and exclusion text without fabricating criterion content.

    Agent 2 accepts lists of criterion strings and performs its own parsing.
    Each present source field is passed intact as a single list item. An absent
    field is returned as its original text, including an empty string; screening
    reports that source-data gap separately without fabricating a trial criterion.
    """
    inclusion = (trial.inclusion_criteria or "").strip()
    exclusion = (trial.exclusion_criteria or "").strip()
    return (
        [inclusion],
        [exclusion],
    )
