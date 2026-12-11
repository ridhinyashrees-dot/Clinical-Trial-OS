"""Render structured responses using only values returned by Stage 1 tools."""
from .models import AssistantResponse


def render(response: AssistantResponse) -> str:
    lines = [response.disclaimer, "", response.message]
    for index, item in enumerate(response.matches, start=1):
        trial = item.trial
        lines.extend(["", f"{index}. {trial.trial_id}: {trial.public_title}",
                      f"   India recruitment status: {trial.recruitment_status_india.value}",
                      f"   Relevance score: {item.score}/100 (not eligibility)",
                      f"   Reasons: {'; '.join(item.reasons)}"])
        if item.matching_sites:
            lines.append("   Matching/considered sites: " + "; ".join(
                f"{site.site_name}, {site.city}, {site.state} ({site.site_recruitment_status.value})"
                for site in item.matching_sites))
    if response.excluded:
        lines.extend(["", "Excluded trials:"])
        lines.extend(f"  {trial_id}: {reason}" for trial_id, reason in response.excluded.items())
    if response.details:
        trial = response.details.trial
        lines.extend(["", f"Full record: {trial.trial_id} – {trial.public_title}",
                      f"Disease: {trial.disease.value}",
                      f"India recruitment status: {trial.recruitment_status_india.value}",
                      f"Age range (months): {trial.age_min_months}–{trial.age_max_months}",
                      f"Inclusion criteria: {trial.inclusion_criteria or 'not available'}",
                      f"Exclusion criteria: {trial.exclusion_criteria or 'not available'}",
                      "Sites:"])
        lines.extend(f"  {s.site_name}, {s.city}, {s.state} ({s.site_recruitment_status.value})" for s in response.details.sites)
        lines.append("Eligibility has not been assessed.")
    if response.sources:
        lines.extend(["", "Source validation:"])
        lines.extend(f"  {s.trial_id}: {s.status}. {s.message}" for s in response.sources)
    lines.extend(f"Note: {warning}" for warning in response.warnings)
    return "\n".join(lines)
