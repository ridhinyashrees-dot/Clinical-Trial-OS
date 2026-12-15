"""Language detection (English / Tamil / Tanglish) and fixed localized text.

Everything that states a screening result is fixed text chosen by code, so the
wording of a result never depends on a language model.
"""

from __future__ import annotations

import re

from .schemas import Language

_TAMIL = re.compile(r"[஀-௿]")

# Romanised Tamil words that are not ordinary English words.
_TANGLISH = {
    "enakku", "ennoda", "vayasu", "vayathu", "illai", "illa", "irukku", "irukkum",
    "mathirai", "maathirai", "venum", "venuma", "sollunga", "pannunga", "naan",
    "unga", "ungaluku", "eppadi", "enna", "aama", "aamam", "seri", "mudiyala",
    "mudiyathu", "moochu", "irukka", "podanum", "kudunga", "thevai", "pengal",
    "ponnu", "paiyan", "iruntha", "irundhu", "ennaku", "eduthukiren", "edukkiren",
    "vanthu", "romba", "konjam", "theriyala", "theriyadhu", "ungalukku", "nenju",
    "mayakkam", "irumal", "ippo", "appuram", "sollu", "panren", "pannen", "irukken",
}


def detect_language(text: str, previous: Language = Language.EN) -> Language:
    """Tamil script -> TA; romanised Tamil words -> TANGLISH; else keep context/English."""
    if _TAMIL.search(text):
        return Language.TA
    words = set(re.findall(r"[a-z]+", text.casefold()))
    if words & _TANGLISH:
        return Language.TANGLISH
    # Very short, signal-free replies ("yes", "30") keep the conversation language.
    if len(words) <= 3 and previous is not Language.EN:
        return previous
    return Language.EN


STATUS_LABEL = {
    "eligible": {
        Language.EN: "no problems found so far",
        Language.TA: "இதுவரை தடை இல்லை",
        Language.TANGLISH: "ippo varaikum thadai illa",
    },
    "ineligible": {
        Language.EN: "a requirement is not met",
        Language.TA: "ஒரு தேவை பூர்த்தியாகவில்லை",
        Language.TANGLISH: "oru thevai poorthi aagala",
    },
    "needs_more_information": {
        Language.EN: "more information needed",
        Language.TA: "கூடுதல் தகவல் தேவை",
        Language.TANGLISH: "kooduthal thagaval thevai",
    },
}

_T: dict[str, dict[Language, str]] = {
    "overview_header": {
        Language.EN: "I found {n} possible trials for {disease}. Here are the top {k}:",
        Language.TA: "{disease} நோய்க்கு பொருந்தக்கூடிய {n} ஆய்வுகளைக் கண்டுபிடித்தேன். முதல் {k} இதோ:",
        Language.TANGLISH: "{disease}-ku porundhakoodiya {n} trials kandupidichen. Top {k} inge:",
    },
    "relevance": {
        Language.EN: "Relevance score {score}/100 (how well it matches your details - not eligibility)",
        Language.TA: "பொருத்த மதிப்பெண் {score}/100 (உங்கள் விவரங்களுடன் பொருந்துவதற்கு மட்டும் - தகுதி அல்ல)",
        Language.TANGLISH: "Porutha score {score}/100 (unga details-oda match aaguradhu mattum - thaguthi illa)",
    },
    "screening_says": {
        Language.EN: "Screening result (from Agent 2): {label}.",
        Language.TA: "திரையிடல் முடிவு (Agent 2): {label}.",
        Language.TANGLISH: "Screening result (Agent 2): {label}.",
    },
    "status_eligible": {
        Language.EN: "The screening check found no problem with this trial so far. This is NOT a final decision - the study team must confirm.",
        Language.TA: "இந்த ஆய்வில் இதுவரை எந்தத் தடையும் திரையிடலில் தெரியவில்லை. இது இறுதி முடிவு அல்ல - ஆய்வுக் குழுவே உறுதிப்படுத்த வேண்டும்.",
        Language.TANGLISH: "Indha trial-la ippo varaikum thadai edhuvum screening-la theriyala. Idhu final decision illa - study team dhaan confirm pannanum.",
    },
    "status_ineligible": {
        Language.EN: "The screening check shows at least one requirement of this trial is not met (see below).",
        Language.TA: "இந்த ஆய்வின் குறைந்தது ஒரு தேவை பூர்த்தியாகவில்லை என்று திரையிடல் காட்டுகிறது (கீழே பார்க்கவும்).",
        Language.TANGLISH: "Indha trial-oda kuraindhadhu oru thevai poorthi aagala nu screening kaattudhu (keezhe paarunga).",
    },
    "status_needs_more_information": {
        Language.EN: "The screening check cannot be completed yet: some items are unknown or need the study team to confirm.",
        Language.TA: "திரையிடலை இன்னும் முடிக்க முடியவில்லை: சில தகவல்கள் தெரியவில்லை அல்லது ஆய்வுக் குழு சரிபார்க்க வேண்டும்.",
        Language.TANGLISH: "Screening-ai innum mudikka mudiyala: sila thagaval theriyala illa study team check pannanum.",
    },
    "you_meet": {
        Language.EN: "[+] Met: {d}",
        Language.TA: "[+] பூர்த்தி: {d}",
        Language.TANGLISH: "[+] Poorthi: {d}",
    },
    "you_do_not_meet": {
        Language.EN: "[x] Not met: {d}",
        Language.TA: "[x] பூர்த்தியாகவில்லை: {d}",
        Language.TANGLISH: "[x] Poorthi aagala: {d}",
    },
    "exclusion_applies": {
        Language.EN: "[x] This would stop you joining: {d}",
        Language.TA: "[x] இது சேர்வதைத் தடுக்கும்: {d}",
        Language.TANGLISH: "[x] Idhu serarthai thadukkum: {d}",
    },
    "exclusion_clear": {
        Language.EN: "[+] Does not apply to you: {d}",
        Language.TA: "[+] உங்களுக்கு பொருந்தாது: {d}",
        Language.TANGLISH: "[+] Ungalukku porundhadhu: {d}",
    },
    "unknown_item": {
        Language.EN: "[?] Not yet known: {d}",
        Language.TA: "[?] இன்னும் தெரியவில்லை: {d}",
        Language.TANGLISH: "[?] Innum theriyala: {d}",
    },
    "unknown_count": {
        Language.EN: "[?] {n} item(s) not yet known",
        Language.TA: "[?] {n} விஷயங்கள் இன்னும் தெரியவில்லை",
        Language.TANGLISH: "[?] {n} vishayangal innum theriyala",
    },
    "study_team_only": {
        Language.EN: "{n} item(s) can only be confirmed by the study team or a doctor.",
        Language.TA: "{n} விஷயங்களை ஆய்வுக் குழு அல்லது மருத்துவர் மட்டுமே உறுதிப்படுத்த முடியும்.",
        Language.TANGLISH: "{n} vishayangalai study team illa doctor mattum dhaan confirm panna mudiyum.",
    },
    "sites": {
        Language.EN: "Sites: {sites}",
        Language.TA: "மருத்துவமனைகள்: {sites}",
        Language.TANGLISH: "Hospitals: {sites}",
    },
    "ask_header": {
        Language.EN: "To move forward, could you tell me:",
        Language.TA: "தொடர்ந்து செல்ல, இதைச் சொல்ல முடியுமா:",
        Language.TANGLISH: "Thodara, idha sollunga:",
    },
    "manual_note": {
        Language.EN: "(Only the study team can confirm this - I will just note your answer.)",
        Language.TA: "(இதை ஆய்வுக் குழு மட்டுமே உறுதிப்படுத்தும் - உங்கள் பதிலை குறித்துக்கொள்கிறேன்.)",
        Language.TANGLISH: "(Idha study team dhaan confirm pannum - ungal badhilai note pannikaren.)",
    },
    "q_manual": {
        Language.EN: "Does this apply to you: \"{d}\"? (yes / no / not sure)",
        Language.TA: "இது உங்களுக்கு பொருந்துமா: \"{d}\"? (ஆம் / இல்லை / தெரியவில்லை)",
        Language.TANGLISH: "Idhu ungalukku porundhumaa: \"{d}\"? (aama / illai / theriyala)",
    },
    "q_lab": {
        Language.EN: "Do you have a recent lab result for {p} (in {u})? If not, just say you don't have it.",
        Language.TA: "{p} க்கான சமீபத்திய ஆய்வக முடிவு ({u}) உங்களிடம் உள்ளதா? இல்லையெனில் 'இல்லை' என்று சொல்லுங்கள்.",
        Language.TANGLISH: "{p} recent lab result ({u}) ungakitta irukka? Illana 'illa' nu sollunga.",
    },
    "q_sex": {
        Language.EN: "Your sex (female / male) - optional, you may skip it.",
        Language.TA: "உங்கள் பாலினம் (பெண் / ஆண்) - விருப்பம், தவிர்க்கலாம்.",
        Language.TANGLISH: "Ungal gender (female / male) - optional, skip pannalam.",
    },
    "q_medications": {
        Language.EN: "Which medicines do you take now, and is that list complete? (or say none)",
        Language.TA: "நீங்கள் இப்போது எடுக்கும் மருந்துகள் என்ன, இந்தப் பட்டியல் முழுமையானதா? (இல்லையெனில் 'இல்லை')",
        Language.TANGLISH: "Ippo enna mathirai edukkureenga, indha list full-aa? (illana 'illa')",
    },
    "need_info": {
        Language.EN: "To look for trials I need: {items}.",
        Language.TA: "ஆய்வுகளைத் தேட எனக்குத் தேவை: {items}.",
        Language.TANGLISH: "Trials thedaradhukku enakku thevai: {items}.",
    },
    "item_disease": {
        Language.EN: "the respiratory condition you have been diagnosed with",
        Language.TA: "உங்களுக்கு உள்ள சுவாச நோய்",
        Language.TANGLISH: "ungalukku irukkura respiratory noi",
    },
    "item_age": {
        Language.EN: "your age in years",
        Language.TA: "உங்கள் வயது (ஆண்டுகளில்)",
        Language.TANGLISH: "unga vayasu (years-la)",
    },
    "updated": {
        Language.EN: "Thanks - I updated your {field} to {value} and re-checked the trials.",
        Language.TA: "நன்றி - உங்கள் {field} ஐ {value} ஆக மாற்றி ஆய்வுகளை மீண்டும் சரிபார்த்தேன்.",
        Language.TANGLISH: "Nandri - unga {field}-ai {value} nu maathi trials-ai marubadiyum check pannen.",
    },
    "recorded_lab": {
        Language.EN: "Thanks - I recorded {p} = {v} {u} and re-checked the trials.",
        Language.TA: "நன்றி - {p} = {v} {u} என்று பதிவு செய்து ஆய்வுகளை மீண்டும் சரிபார்த்தேன்.",
        Language.TANGLISH: "Nandri - {p} = {v} {u} nu record pannen, trials-ai marubadiyum check pannen.",
    },
    "recorded_answer": {
        Language.EN: "Noted: \"{d}\" -> {a}. I will keep this for the study team; the automatic screening cannot use it, so it does not change the result.",
        Language.TA: "குறித்துக்கொண்டேன்: \"{d}\" -> {a}. இதை ஆய்வுக் குழுவுக்காக வைத்திருக்கிறேன்; தானியங்கி திரையிடலால் இதைப் பயன்படுத்த முடியாது, எனவே முடிவு மாறாது.",
        Language.TANGLISH: "Note pannikitten: \"{d}\" -> {a}. Idha study team-kaaga vechirukken; automatic screening idha use panna mudiyaadhu, so result maaraadhu.",
    },
    "answer_words": {
        Language.EN: "yes|no|not sure|declined",
        Language.TA: "ஆம்|இல்லை|தெரியவில்லை|மறுத்தார்",
        Language.TANGLISH: "aama|illai|theriyala|marutthaar",
    },
    "changes_header": {
        Language.EN: "After re-checking, here is what changed:",
        Language.TA: "மீண்டும் சரிபார்த்த பின் மாற்றங்கள்:",
        Language.TANGLISH: "Marubadiyum check pannina pin maatrangal:",
    },
    "no_changes": {
        Language.EN: "I re-checked; the screening status of these trials did not change.",
        Language.TA: "மீண்டும் சரிபார்த்தேன்; இந்த ஆய்வுகளின் திரையிடல் நிலையில் மாற்றம் இல்லை.",
        Language.TANGLISH: "Marubadiyum check pannen; indha trials-oda screening status maaralai.",
    },
    "criterion_resolved": {
        Language.EN: "{id}: now known - {d}",
        Language.TA: "{id}: இப்போது தெரிந்தது - {d}",
        Language.TANGLISH: "{id}: ippo therinjudhu - {d}",
    },
    "notice_synthetic": {
        Language.EN: "These trial records are synthetic practice data, not real registered trials.",
        Language.TA: "இவை செயற்கை (மாதிரி) ஆய்வுப் பதிவுகள்; உண்மையான பதிவு செய்யப்பட்ட ஆய்வுகள் அல்ல.",
        Language.TANGLISH: "Idhu synthetic practice data, unmaiyaana registered trials illa.",
    },
    "notice_prototype": {
        Language.EN: "This is a software prototype, not medical advice. Only the study team or your doctor can decide about joining.",
        Language.TA: "இது ஒரு மென்பொருள் முன்மாதிரி மட்டுமே; மருத்துவ ஆலோசனை அல்ல. சேரலாமா என்பதை ஆய்வுக் குழு அல்லது உங்கள் மருத்துவர் மட்டுமே முடிவு செய்வார்.",
        Language.TANGLISH: "Idhu oru software prototype, medical advice illa. Serlaamaa nu study team illa doctor dhaan mudivu pannuvaanga.",
    },
    "emergency": {
        Language.EN: "This may be an emergency. Call 112 (India) or go to the nearest hospital now. Do not wait for a clinical trial.",
        Language.TA: "இது அவசர நிலையாக இருக்கலாம். உடனே 112 ஐ அழையுங்கள் அல்லது அருகிலுள்ள மருத்துவமனைக்குச் செல்லுங்கள். மருத்துவ ஆய்வுக்காகக் காத்திருக்க வேண்டாம்.",
        Language.TANGLISH: "Idhu emergency-aa irukkalaam. Udane 112-ku call pannunga illa nearest hospital-ku ponga. Clinical trial-kaaga wait pannaadheenga.",
    },
    "unsupported_disease": {
        Language.EN: "I do not have trials for that condition. I can search for: {list}.",
        Language.TA: "அந்த நோய்க்கான ஆய்வுகள் என்னிடம் இல்லை. நான் தேடக்கூடியவை: {list}.",
        Language.TANGLISH: "Andha noi-kku trials ennitta illa. Naan thedakkoodiyavai: {list}.",
    },
    "no_trials": {
        Language.EN: "No trials were found for these details.",
        Language.TA: "இந்த விவரங்களுக்கு ஆய்வுகள் எதுவும் கிடைக்கவில்லை.",
        Language.TANGLISH: "Indha details-ku trials edhuvum kidaikkala.",
    },
    "invalid_age": {
        Language.EN: "Please give a valid age in years (1 to 120).",
        Language.TA: "சரியான வயதை (1 முதல் 120 ஆண்டுகள்) சொல்லுங்கள்.",
        Language.TANGLISH: "Sariyaana vayasai (1 mudhal 120 years) sollunga.",
    },
    "already_known": {
        Language.EN: "You have already told me that, so I have not asked again.",
        Language.TA: "இதை ஏற்கனவே சொல்லிவிட்டீர்கள், அதனால் மீண்டும் கேட்கவில்லை.",
        Language.TANGLISH: "Idhai munnaadiye sollitteenga, adhanaala marubadiyum kekkala.",
    },
    "nothing_more": {
        Language.EN: "I have no further questions for now. You can ask me about any trial (for example by its ID) or give me updated details.",
        Language.TA: "இப்போதைக்கு வேறு கேள்விகள் இல்லை. எந்த ஆய்வைப் பற்றியும் (ஐடி மூலம்) கேட்கலாம், அல்லது புதிய விவரங்களைத் தரலாம்.",
        Language.TANGLISH: "Ippodhaikku vera kelvigal illa. Edhaavadhu trial pathi (ID solli) kekkalaam, illa pudhu details tharalaam.",
    },
    "help": {
        Language.EN: "I can explain the trials found, explain what the requirements mean, ask for missing details and re-check. Mention a trial ID such as SYN-TR-029 to hear more.",
        Language.TA: "கண்டறிந்த ஆய்வுகளை விளக்கவும், தேவைகளின் பொருளை எளிமையாகச் சொல்லவும், விடுபட்ட விவரங்களைக் கேட்டு மீண்டும் சரிபார்க்கவும் முடியும். SYN-TR-029 போன்ற ஆய்வு ஐடியைச் சொல்லுங்கள்.",
        Language.TANGLISH: "Kandupidicha trials-ai vilakkalaam, requirements enna artham nu solla, missing details kettu marubadiyum check pannalaam. SYN-TR-029 maadhiri ID sollunga.",
    },
    "trial_not_found": {
        Language.EN: "I could not find that trial in the current results.",
        Language.TA: "தற்போதைய முடிவுகளில் அந்த ஆய்வு இல்லை.",
        Language.TANGLISH: "Ippo irukkura results-la andha trial illa.",
    },
    "llm_down": {
        Language.EN: "(The language service is unavailable, so I am using simple built-in wording.)",
        Language.TA: "(மொழிச் சேவை கிடைக்கவில்லை, எனவே எளிய உள்ளமைந்த சொற்களைப் பயன்படுத்துகிறேன்.)",
        Language.TANGLISH: "(Language service kidaikkala, so simple built-in wording use pannuren.)",
    },
}

FIELD_NAME = {
    "age": {Language.EN: "age", Language.TA: "வயது", Language.TANGLISH: "vayasu"},
    "sex": {Language.EN: "sex", Language.TA: "பாலினம்", Language.TANGLISH: "gender"},
    "disease": {Language.EN: "condition", Language.TA: "நோய்", Language.TANGLISH: "noi"},
    "medications": {Language.EN: "medicines", Language.TA: "மருந்துகள்", Language.TANGLISH: "mathirai"},
    "location": {Language.EN: "location", Language.TA: "இடம்", Language.TANGLISH: "idam"},
}


def t(key: str, language: Language, **kwargs) -> str:
    return _T[key][language].format(**kwargs)


def answer_word(answer: str, language: Language) -> str:
    words = dict(zip(("yes", "no", "unsure", "declined"), _T["answer_words"][language].split("|")))
    return words.get(answer, answer)
