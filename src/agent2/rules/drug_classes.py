
# Initial example mapping only.
# This is not a complete or clinically validated drug database.

DRUG_CLASS_MAP = {
    "prednisolone": "corticosteroid",
    "dexamethasone": "corticosteroid",
    "ibuprofen": "nsaid",
    "naproxen": "nsaid",
}

DRUG_CLASS_ALIASES = {
    "corticosteroids": "corticosteroid",

    
    "nsaids": "nsaid",
}


def medication_matches_target(
    medication: str,
    target: str
) -> bool:
    medication = medication.strip().lower()
    target = target.strip().lower()

    # Normalize class names
    target = DRUG_CLASS_ALIASES.get(target, target)

    # Direct medication-name matching
    if target in medication:
        return True

    # Drug class matching
    medication_class = DRUG_CLASS_MAP.get(medication)

    return medication_class == target
