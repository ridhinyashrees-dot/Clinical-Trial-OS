
# Initial example mapping only.
# This is not a complete or clinically validated drug database.

DRUG_CLASS_MAP = {
    "prednisolone": "corticosteroid",
    "dexamethasone": "corticosteroid",
    "ibuprofen": "nsaid",
    "naproxen": "nsaid",
}

# Names accepted for exact identity checks. A name here does not imply an
# additional drug-class relationship unless DRUG_CLASS_MAP explicitly gives it.
SUPPORTED_MEDICATION_NAMES = set(DRUG_CLASS_MAP) | {"salbutamol"}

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
