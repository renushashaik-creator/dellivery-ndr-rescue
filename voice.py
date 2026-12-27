"""Optional Twilio outbound call. One call attempt per case, with no recording."""
import base64
import os
import urllib.parse
import urllib.request
import json
import re
from xml.etree.ElementTree import Element, SubElement, tostring

SAY_LANG = {"en": "en-IN", "hinglish": "en-IN", "hi": "hi-IN", "ta": "ta-IN"}
SCRIPTS = {
    "en": "Hello from Dellivery. We could not complete your delivery. Please open your delivery chat link to choose a new slot, update your address, or request online payment. Thank you.",
    "hinglish": "Namaste, Dellivery se bol rahe hain. Aapki delivery complete nahi hui. Delivery chat link kholkar naya slot ya address bata dijiye. Dhanyavaad.",
    "hi": "नमस्ते, डेलिवरी से बोल रहे हैं। आपकी डिलीवरी पूरी नहीं हो सकी। कृपया डिलीवरी चैट लिंक खोलकर नया समय या पता बताएं। धन्यवाद।",
    "ta": "வணக்கம், டெலிவரியிலிருந்து பேசுகிறோம். உங்கள் டெலிவரி முடியவில்லை. டெலிவரி அரட்டை இணைப்பைத் திறந்து புதிய நேரம் அல்லது முகவரியைத் தெரிவிக்கவும். நன்றி.",
}


def configured():
    return os.environ.get("VOICE_ENABLED") == "1" and all(os.environ.get(k) for k in
        ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER"))


def eligible(phone):
    from whatsapp import number
    try:
        allowed = {number(n.strip()) for n in os.environ.get("VOICE_OPTED_IN_NUMBERS", "").split(",") if n.strip()}
        return number(phone) in allowed
    except ValueError:
        return False


def call(phone, lang):
    if not configured():
        raise RuntimeError("Voice is not configured")
    root = Element("Response")
    locale = SAY_LANG.get(lang, "en-IN")
    SubElement(root, "Say", {"language": locale, "voice": f"Google.{locale}-Standard-A"}).text = SCRIPTS.get(lang, SCRIPTS["en"])
    SubElement(root, "Hangup")
    sid, token = os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"]
    digits = re.sub(r"\D", "", str(phone))
    if len(digits) == 10:
        digits = "91" + digits
    if not 8 <= len(digits) <= 15:
        raise ValueError("Invalid destination")
    data = urllib.parse.urlencode({"To": "+" + digits, "From": os.environ["TWILIO_FROM_NUMBER"],
                                  "Twiml": tostring(root, encoding="unicode")}).encode()
    auth = base64.b64encode((sid + ":" + token).encode()).decode()
    req = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
                                 data=data, headers={"Authorization": "Basic " + auth,
                                                     "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.load(response)["sid"]
