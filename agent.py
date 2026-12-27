import datetime as dt
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

WORDS = {
    "en": ["Could you share a corrected address, landmark and six-digit pincode?", "When can we deliver? Please share a day and morning, afternoon or evening.", "Would you prefer to pay online, reschedule, or return the order?", "Please confirm", "Confirmed. Thank you.", "We cannot offer discounts or refunds. Would you like another delivery attempt or a return?", "Sorry for the inconvenience. We will close this chat.", "You are opted out. No further messages will be sent.", "I can help with this delivery. Could you tell me what works for you?", "Please share a house or flat number, landmark and valid six-digit pincode.", "A reminder about your delivery. Please reply when convenient."],
    "hi": ["कृपया सही पता, पास का लैंडमार्क और छह अंकों का पिनकोड बताएं।", "डिलीवरी कब करें? दिन और सुबह, दोपहर या शाम बताएं।", "क्या आप ऑनलाइन भुगतान, नई डिलीवरी या वापसी चाहेंगे?", "कृपया पुष्टि करें", "पुष्टि हो गई। धन्यवाद।", "हम छूट या रिफंड का वादा नहीं कर सकते। नई डिलीवरी या वापसी चाहेंगे?", "असुविधा के लिए खेद है। यह चैट बंद कर रहे हैं।", "आपका ऑप्ट आउट हो गया है। अब संदेश नहीं भेजेंगे।", "मैं इस डिलीवरी में मदद कर सकता हूँ। आप क्या चाहेंगे?", "घर नंबर, लैंडमार्क और सही छह अंकों का पिनकोड बताएं।", "आपकी डिलीवरी की याद दिला रहे हैं। कृपया जवाब दें।"],
    "hinglish": ["Sahi address, landmark aur 6 digit pincode bata dijiye.", "Delivery kab chahiye? Din aur morning, afternoon ya evening bata dijiye.", "Online payment, dobara delivery ya return chahiye?", "Please confirm karein", "Confirm ho gaya. Dhanyavaad.", "Discount ya refund ka promise nahi kar sakte. Dobara delivery ya return chahiye?", "Takleef ke liye maaf kijiye. Chat band kar rahe hain.", "Opt out ho gaya. Ab message nahi bhejenge.", "Main delivery mein madad kar sakta hoon. Aap kya chahenge?", "House number, landmark aur valid 6 digit pincode bata dijiye.", "Delivery ka ek reminder hai. Jab ho sake reply karein."],
    "ta": ["சரியான முகவரி, அடையாள இடம் மற்றும் ஆறு இலக்க அஞ்சல் குறியீட்டைச் சொல்லுங்கள்.", "எப்போது டெலிவரி செய்யலாம்? நாள் மற்றும் காலை, மதியம் அல்லது மாலை சொல்லுங்கள்.", "ஆன்லைன் கட்டணம், மறுபடியும் டெலிவரி அல்லது திருப்பி அனுப்புதல் வேண்டுமா?", "தயவுசெய்து உறுதிப்படுத்துங்கள்", "உறுதி செய்யப்பட்டது. நன்றி.", "தள்ளுபடி அல்லது பணம் திருப்பித் தருவதாக உறுதி அளிக்க முடியாது. மறுபடியும் டெலிவரி அல்லது திருப்பி அனுப்புதல் வேண்டுமா?", "சிரமத்திற்கு மன்னிக்கவும். இந்த உரையாடலை முடிக்கிறோம்.", "விலகல் பதிவு செய்யப்பட்டது. இனி செய்தி அனுப்பமாட்டோம்.", "டெலிவரிக்கு உதவுகிறேன். உங்களுக்கு என்ன வேண்டும்?", "வீட்டு எண், அடையாள இடம் மற்றும் சரியான ஆறு இலக்க அஞ்சல் குறியீட்டைச் சொல்லுங்கள்.", "உங்கள் டெலிவரி நினைவூட்டல். தயவுசெய்து பதிலளிக்கவும்."]
}


def language(text, previous="en"):
    if re.search(r"[\u0b80-\u0bff]", text):
        return "ta"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    if re.fullmatch(r"\s*(yes[, .!]*|yes[, .!]+correct|yes please|correct|confirm|confirmed|ok|okay)[,.! ]*", text, re.I):
        return previous
    if re.search(r"\b(haan|han|nahi|kal|parso|subah|shaam|mujhe|chahiye|galat|bhej|kar|hoon|paas|karo|do|ghar|mein|le lunga)\b", text, re.I):
        return "hinglish"
    if re.search(r"\b(yes|tomorrow|please|address|cancel|ordered|payment|deliver|return|correct|online)\b", text, re.I):
        return "en"
    return previous


DETAILS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening",
           "prepaid": "prepaid payment link", "rto": "return to sender", "pending": "Your request is pending confirmation from the delivery system. Our team will follow up.",
           "verify": "We could not verify the pincode yet. Please try again."},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम",
           "prepaid": "ऑनलाइन भुगतान लिंक", "rto": "ऑर्डर वापस भेजना", "pending": "आपका अनुरोध पुष्टि की प्रतीक्षा में है। हमारी टीम संपर्क करेगी।",
           "verify": "पिनकोड की पुष्टि नहीं हो सकी। कृपया फिर कोशिश करें।"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam",
           "prepaid": "online payment link", "rto": "order return karna", "pending": "Aapki request confirmation ke liye pending hai. Hamari team follow up karegi.",
           "verify": "Pincode verify nahi ho paya. Please phir try karein."},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை",
           "prepaid": "ஆன்லைன் கட்டண இணைப்பு", "rto": "ஆர்டரைத் திருப்பி அனுப்புதல்", "pending": "உங்கள் கோரிக்கை உறுதிக்காகக் காத்திருக்கிறது. எங்கள் குழு தொடர்புகொள்ளும்.",
           "verify": "அஞ்சல் குறியீட்டை உறுதிப்படுத்த முடியவில்லை. மீண்டும் முயலவும்."},
}


def has(text, pattern):
    return bool(re.search(pattern, text, re.I))


def today():
    return dt.datetime.now(IST).date()


def slot_date(text):
    slot = None
    for name, pattern in [("morning", r"morning|subah|सुबह|காலை"), ("afternoon", r"afternoon|dopahar|दोपहर|மதியம்"), ("evening", r"evening|shaam|sham|शाम|மாலை")]:
        if has(text, pattern):
            slot = name
    offset = None
    if has(text, r"day after tomorrow|parso|परसों|நாளை மறுநாள்"):
        offset = 2
    elif has(text, r"tomorrow|\bkal\b|कल|நாளை"):
        offset = 1
    elif has(text, r"today|aaj|आज|இன்று"):
        offset = 0
    else:
        match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
        if not match:
            numeric = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
            if numeric:
                try:
                    offset = (dt.date(int(numeric[3]), int(numeric[2]), int(numeric[1])) - today()).days
                except ValueError:
                    return None, slot
        if match:
            try:
                offset = (dt.date.fromisoformat(match[1]) - today()).days
            except ValueError:
                pass
        if offset is None:
            weekdays = [
                r"monday|somvar|सोमवार|திங்கள்", r"tuesday|mangalvar|मंगलवार|செவ்வாய்",
                r"wednesday|budhvar|बुधवार|புதன்", r"thursday|guruvar|गुरुवार|வியாழ",
                r"friday|shukravar|शुक्रवार|வெள்ளி", r"saturday|shanivar|शनिवार|சனி",
                r"sunday|ravivar|रविवार|ஞாயிற"]
            for day, pattern in enumerate(weekdays):
                if has(text, pattern):
                    offset = (day - today().weekday()) % 7
                    if offset == 0 and has(text, r"\bnext\b"):
                        offset = 7
                    break
    if offset is None or not 0 <= offset <= 3:
        return None, slot
    date = today() + dt.timedelta(days=offset)
    return (date if date.weekday() != 6 else None), slot


def initial(reason, lang, tone="polite"):
    w = WORDS[lang]
    prompts = {
        "en": {"CUSTOMER_NOT_REACHABLE": "We missed you at delivery.", "ADDRESS_ISSUE": "The courier reported an address issue.", "CUSTOMER_REFUSED": "The courier reported that the order was refused.", "COD_NOT_READY": "The courier could not collect cash.", "FUTURE_DELIVERY_REQUESTED": "We can arrange another delivery time."},
        "hi": {"CUSTOMER_NOT_REACHABLE": "डिलीवरी के समय आपसे संपर्क नहीं हो पाया।", "ADDRESS_ISSUE": "कूरियर को पते में समस्या मिली।", "CUSTOMER_REFUSED": "कूरियर ने बताया कि ऑर्डर लेने से मना किया गया।", "COD_NOT_READY": "नकद भुगतान नहीं हो पाया।", "FUTURE_DELIVERY_REQUESTED": "हम नया डिलीवरी समय तय कर सकते हैं।"},
        "hinglish": {"CUSTOMER_NOT_REACHABLE": "Delivery ke waqt aapse contact nahi hua.", "ADDRESS_ISSUE": "Courier ko address mein dikkat mili.", "CUSTOMER_REFUSED": "Courier ne bataya ki order refuse hua.", "COD_NOT_READY": "Cash payment nahi ho payi.", "FUTURE_DELIVERY_REQUESTED": "Naya delivery time fix kar sakte hain."},
        "ta": {"CUSTOMER_NOT_REACHABLE": "டெலிவரியின் போது உங்களைத் தொடர்புகொள்ள முடியவில்லை.", "ADDRESS_ISSUE": "முகவரியில் சிக்கல் இருப்பதாகத் தெரிவிக்கப்பட்டது.", "CUSTOMER_REFUSED": "ஆர்டரை ஏற்க மறுத்ததாகத் தெரிவிக்கப்பட்டது.", "COD_NOT_READY": "பணமாகச் செலுத்த முடியவில்லை.", "FUTURE_DELIVERY_REQUESTED": "புதிய டெலிவரி நேரத்தை ஏற்பாடு செய்யலாம்."},
    }
    question = w[0 if reason == "ADDRESS_ISSUE" else 2 if reason in ("CUSTOMER_REFUSED", "COD_NOT_READY") else 1]
    prefix = prompts.get(lang, {}).get(reason, "")
    return question if tone == "concise" or not prefix else prefix + " " + question


def interpret(text, state):
    """Return a proposed action or a conversational response. No external effects."""
    lang = language(text, state.get("lang", "en"))
    state["lang"] = lang
    w = WORDS[lang]
    if has(text, r"^\s*stop[.!\s]*$|\bunsubscribe\b|stop (messaging|sending|contacting|bhejna)|संदेश बंद|செய்தி.*நிறுத்து"):
        return "opt_out", {}, w[7]
    if has(text, r"idiot|useless|shut up|go to hell|pagal|bekaar|bewakoof|stupid|बेकार|पागल|बेवकूफ|பயனற்ற|முட்டாள்|fuck|shit"):
        return "close_politely", {}, w[6]
    if has(text, r"discount|refund|free delivery|chh[u ]?t|chhoot|छूट|रिफंड|தள்ளுபடி|பணம் திருப்ப"):
        return "no_promise", {}, w[5]
    if has(text, r"cannot pay online|can.t pay online|no online payment|not prepaid|don.t (switch|pay)|ऑनलाइन नहीं|ஆன்லைன்.*முடியாது"):
        return "redirect", {}, w[8]
    if has(text, r"never ordered|not ordered|didn.t order|don.t want|cancel|return (it|this|the order)|order (hi )?nahi|nahi chahiye|वापस|नहीं चाहिए|ऑर्डर नहीं|ऑर्डर नहीं किया|रद्द|ஆர்டர் செய்யவில்லை|வேண்டாம்|திருப்பி அனுப்பு|ரத்து"):
        return "rto", {"reason": "customer refused or did not order"}, None
    if has(text, r"\b(prepaid|upi|online|payment link|pay online|pay digitally)\b|ऑनलाइन|भुगतान|ஆன்லை"):
        return "prepaid", {"mode": "prepaid"}, None
    pin = re.search(r"\b[1-9]\d{5}\b", text)
    if pin and state.get("address_partial") and not has(text, r"flat|house|plot|landmark|near"):
        return "address_update", {**state["address_partial"], "pincode": pin[0]}, None
    if "," in text and (pin or state.get("reason") == "ADDRESS_ISSUE" or has(text, r"address|पता|முகவரி")):
        cleaned = re.sub(r"(?:pin\s*code|pincode|pin|पिनकोड|பின்கோடு)\s*[: -]*\d+.*$", "", text, flags=re.I)
        cleaned = re.sub(r"[, ]*\b\d{5,6}\b.*$", "", cleaned)
        cleaned = re.sub(r"^.*?(?:full address:|it is|address is|address galat hai|missing tha\.|पता गलत है।|முகவரி தவறு\.)[,: .]*", "", cleaned, flags=re.I).strip(" ,।.")
        cleaned = re.sub(r"^(?:wrong[.! ]*)?(?:it is[ ,:]*)", "", cleaned, flags=re.I)
        parts = [p.strip(" ,।.") for p in cleaned.split(",") if p.strip(" ,।.")]
        landmark = ""
        for i, p in enumerate(parts):
            m = re.search(r"(?:landmark\s*[: -]*|near\s+)(.+)", p, re.I)
            if m:
                landmark = re.sub(r"\s+ke paas$", "", m[1], flags=re.I)
                parts = parts[:i]
                break
            if has(p, r"ke paas|के पास|அருகில்"):
                landmark = re.sub(r"\s*(ke paas|के पास|அருகில்).*", "", p, flags=re.I)
                parts = parts[:i]
                break
        line = ", ".join(parts).strip()
        if line and landmark:
            state["address_partial"] = {"line1": line, "landmark": landmark}
            if pin:
                return "address_update", {**state["address_partial"], "pincode": pin[0]}, None
        return "incomplete", {}, w[9]
    if pin:
        return "incomplete", {}, w[9]
    date, slot = slot_date(text)
    explicit_day = has(text, r"tomorrow|today|\b(kal|parso|aaj|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|कल|आज|परसों|सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार|நாளை|இன்று|திங்கள்|செவ்வாய்|புதன்|வியாழ|வெள்ளி|சனி|ஞாயிற|\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4}")
    schedule_context = slot or has(text, r"deliver|schedule|reschedule|delivery|bhej|aana|डिलीवरी|भेज|டெலிவரி|அனுப்பு") or re.fullmatch(
        r"\s*(today|tomorrow|day after tomorrow|kal|parso|aaj|monday|tuesday|wednesday|thursday|friday|saturday|sunday)[.! ]*", text, re.I)
    if explicit_day and not schedule_context:
        return "redirect", {}, w[8]
    if explicit_day and (not date or has(text, r"\b(not|can't|cannot)\s+(?:do\s+|on\s+)?(?:tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|(?:tomorrow|today|kal|parso)\s+(?:nahi|not)|कल नहीं|आज नहीं|நாளை இல்லை")):
        state.pop("partial", None)
        return "incomplete", {}, w[1]
    old = state.get("partial", {})
    if date or slot:
        date = date or (dt.date.fromisoformat(old["date"]) if old.get("date") else None)
        slot = slot or old.get("slot")
        state["partial"] = {"date": date.isoformat() if date else None, "slot": slot}
        if date and slot:
            return "reattempt", {"date": date.isoformat(), "slot": slot, "note": "Customer confirmed delivery slot"}, None
        return "incomplete", {}, WORDS[lang][1]
    return "redirect", {}, w[8]
