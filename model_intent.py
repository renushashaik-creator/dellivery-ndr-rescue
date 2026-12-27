"""Optional model classification using a fixed, non-identifying vocabulary."""
import json
import os
import re
import urllib.request

# Only these words can leave the process. Unknown words and all numbers are replaced.
VOCAB = set("""i we my the a an this that it is was have had do did not no never
want need order ordered buying bought purchase delivery parcel package return cancel
refuse refused reject wrong please can cannot cant pay payment online prepaid cash
cod link switch send yes no again dont remember recall recognize accept take
main maine mujhe mera meri yeh ye order kiya nahi chahiye lena cancel karo
paise cash online payment bhej do nahi haan
मैं मैंने मुझे मेरा मेरी यह ऑर्डर नहीं चाहिए लिया किया वापस भुगतान ऑनलाइन
நான் எனக்கு இது ஆர்டர் இல்லை வேண்டாம் வாங்கவில்லை ரத்து பணம் ஆன்லைன் செலுத்த""".split())

SCHEMA = {"type": "object", "properties": {
    "intent": {"type": "string", "enum": ["rto", "prepaid", "other"]}},
    "required": ["intent"], "additionalProperties": False}


def minimize(text):
    tokens = [word.strip(".,!?;:।()[]{}\"") for word in text.casefold().split()]
    tokens = [word for word in tokens if word]
    return " ".join(token if token in VOCAB else "[omitted]" for token in tokens[:120])


def classify(text):
    key = os.environ.get("OPENAI_API_KEY")
    if not key or os.environ.get("MODEL_FALLBACK") != "1":
        return "other"
    payload = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"),
        "store": False,
        "input": [
            {"role": "system", "content": "Classify delivery intent from a lossy word sequence. Return rto only for clear refusal or non-order, prepaid only for a clear request to pay online, otherwise other. Omitted tokens contain no usable information. Never infer missing details."},
            {"role": "user", "content": minimize(text)}],
        "text": {"format": {"type": "json_schema", "name": "delivery_intent", "strict": True, "schema": SCHEMA}},
    }
    req = urllib.request.Request("https://api.openai.com/v1/responses", data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            response = json.load(r)
        for item in response.get("output", []):
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    value = json.loads(part["text"]).get("intent")
                    return value if value in ("rto", "prepaid", "other") else "other"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return "other"
