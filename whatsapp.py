"""Optional Twilio WhatsApp template invitations for opted-in pilot recipients."""
import base64
import json
import os
import re
import urllib.parse
import urllib.request


def configured():
    return os.environ.get("WHATSAPP_ENABLED") == "1" and all(os.environ.get(k) for k in (
        "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM",
        "TWILIO_WHATSAPP_CONTENT_SID", "WHATSAPP_OPTED_IN_NUMBERS", "PUBLIC_BASE_URL"))


def number(value):
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 10:
        digits = "91" + digits
    if not 8 <= len(digits) <= 15:
        raise ValueError("Invalid destination")
    return "+" + digits


def opted_in(phone):
    try:
        allowed = {number(n.strip()) for n in os.environ.get("WHATSAPP_OPTED_IN_NUMBERS", "").split(",") if n.strip()}
        return number(phone) in allowed
    except ValueError:
        return False


def send(phone, chat_url):
    if not configured():
        raise RuntimeError("WhatsApp is not configured")
    to = number(phone)
    if not opted_in(phone):
        raise ValueError("Recipient has not opted into this pilot")
    sid = os.environ["TWILIO_ACCOUNT_SID"]
    token = os.environ["TWILIO_AUTH_TOKEN"]
    body = urllib.parse.urlencode({
        "From": "whatsapp:" + number(os.environ["TWILIO_WHATSAPP_FROM"]),
        "To": "whatsapp:" + to,
        "ContentSid": os.environ["TWILIO_WHATSAPP_CONTENT_SID"],
        "ContentVariables": json.dumps({"1": chat_url}),
    }).encode()
    auth = base64.b64encode((sid + ":" + token).encode()).decode()
    request = urllib.request.Request(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", data=body,
        headers={"Authorization": "Basic " + auth,
                 "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["sid"]
