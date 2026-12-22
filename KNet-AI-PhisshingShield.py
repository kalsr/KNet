# KNet AI PhishingShield
# Developed by Randy Singh from Kalsnet (KNet) Consulting


# All built in records are synthetic. Domains use the reserved .example ending and
# addresses use documentation ranges, so nothing points to a real organization.
# The application never opens a link and never changes an outside system.


import hashlib
import html
import io
import json
import math
import os
import re
import textwrap
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from urllib.parse import urlsplit

import matplotlib

matplotlib.use("Agg")
import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

try:
    import cv2
except Exception:
    cv2 = None

APP_NAME = "KNet AI PhishingShield"
APP_BYLINE = "Developed by Randy Singh from Kalsnet (KNet) Consulting"
BLUE = "#1557D6"
SERIES_BLUE = "#257de0"
SERIES_ORANGE = "#f47230"
GREY = "#8a8f98"
SEVERITIES = ["Low", "Medium", "High", "Critical"]
SEV_COLOR = {"Low": "#0aac23", "Medium": "#fbb315", "High": "#f18a59", "Critical": "#dc3c3d"}
SEV_INK = {"Low": "#ffffff", "Medium": "#0b0b0b", "High": "#0b0b0b", "Critical": "#ffffff"}
MAX_UPLOAD_ROWS = 5000
MAX_UPLOAD_MB = 10
DEFAULT_PROTECTED = ["knet-agency.example", "fed-portal.example", "knet-bank.example", "acme-parts.example"]
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "cutt.ly", "rebrand.ly", "go-short.example"}
RISKY_ENDINGS = {"zip", "mov", "top", "xyz", "click", "country", "gq", "tk", "ml", "cf", "work", "rest"}
SECOND_LEVEL = {"co", "com", "org", "net", "gov", "ac", "edu"}
URL_WORDS = ["login", "signin", "verify", "secure", "account", "update", "payroll", "credential", "password", "reset", "invoice"]
CREDENTIAL_PHRASES = ["password", "sign in", "log in", "login", "verify your account", "confirm your identity", "credentials", "one time code", "user name", "security code"]
URGENCY_PHRASES = ["urgent", "immediately", "today", "within 24 hours", "final notice", "suspended", "act now", "before noon", "expires", "last chance", "right away", "will be delayed"]
MONEY_PHRASES = ["direct deposit", "bank details", "bank account", "wire", "payment", "gift card", "routing number", "remittance", "invoice"]


def clean_text(value):
    """Remove control characters that break Word, PDF and CSV output."""
    text = "" if value is None else str(value)
    if text.lower() in ("nan", "nat", "<na>"):
        return ""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff\ufffe\uffff]", "", text)


def defang(value):
    """Make links and mail addresses safe to display so nobody can click them."""
    text = clean_text(value)
    text = re.sub(r"(?i)http(s?)://", r"hxxp\1://", text)
    text = re.sub(r"@", "[at]", text)
    return re.sub(r"(?<=[A-Za-z0-9])\.(?=[A-Za-z]{2,})", "[.]", text)


def num(value, default=0.0):
    try:
        result = float(value)
        return default if math.isnan(result) or math.isinf(result) else result
    except (TypeError, ValueError):
        return default


def missing(value):
    try:
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return True


def yes(value):
    return str(value).strip().lower() in ("yes", "true", "1", "1.0", "y")


def clip(value):
    return float(max(0.0, min(1.0, value)))


def host_of(url):
    text = clean_text(url).strip()
    if not text:
        return ""
    if "://" not in text:
        text = "http://" + text
    try:
        return (urlsplit(text).hostname or "").lower()
    except ValueError:
        return ""


def base_domain(host):
    """Return the registered part of a host name using a simple rule."""
    host = clean_text(host).lower().strip(".")
    if re.fullmatch(r"[\d.]+", host):
        return host
    labels = [part for part in host.split(".") if part]
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def mail_domain(address):
    address = parseaddr(clean_text(address))[1] or clean_text(address)
    return base_domain(address.rsplit("@", 1)[-1]) if "@" in address else ""


def found_phrases(text, phrases):
    lowered = clean_text(text).lower()
    return [p for p in phrases if re.search(r"\b" + re.escape(p) + r"\b", lowered)]


def url_points(url):
    """Score the structure of a link without opening it. Returns points and reasons."""
    text = clean_text(url).strip()
    if not text:
        return 0, []
    full = text if "://" in text else "http://" + text
    try:
        parts = urlsplit(full)
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return 60, ["malformed address"]
    points, reasons = 0, []

    def add(value, reason):
        nonlocal points
        points += value
        reasons.append(reason)

    if re.fullmatch(r"\d+(\.\d+){3}", host):
        add(35, "numeric address instead of a name")
    if parts.scheme.lower() != "https":
        add(15, "no encryption")
    if "@" in parts.netloc:
        add(25, "hidden real host after an at sign")
    if "xn--" in host:
        add(25, "encoded lookalike characters")
    if host.count("-") >= 2:
        add(10, "several hyphens")
    if re.search(r"[a-z]\d+[a-z]|[a-z]{3,}\d{2,}", host):
        add(10, "digits mixed into words")
    if len(host) > 30:
        add(10, "very long host name")
    if host.count(".") >= 3 and not re.fullmatch(r"[\d.]+", host):
        add(10, "deep subdomain chain")
    words = [w for w in URL_WORDS if w in full.lower()]
    if words:
        add(min(24, 8 * len(words)), "bait words " + ", ".join(words[:3]))
    if base_domain(host) in SHORTENERS:
        add(20, "link shortener")
    if host.rsplit(".", 1)[-1] in RISKY_ENDINGS:
        add(15, "ending often abused")
    if port not in (None, 80, 443):
        add(10, "unusual port")
    if full.count("%") > 3:
        add(10, "heavy character encoding")
    return min(points, 100), reasons


def lookalike(host, protected):
    """Compare a host with protected names after undoing common digit swaps."""
    base = base_domain(host)
    if not base or base in protected or base in SHORTENERS:
        return 0.0, ""
    swaps = str.maketrans({"0": "o", "1": "l", "3": "e", "5": "s"})
    label = base.split(".")[0].translate(swaps)
    best, target = 0.0, ""
    for name in protected:
        real = name.split(".")[0]
        ratio = 0.97 if len(real) >= 4 and real in host.translate(swaps) else SequenceMatcher(None, label, real).ratio()
        if ratio > best:
            best, target = ratio, name
    return best, target


def lookalike_signal(ratio):
    return clip((ratio - 0.65) / 0.25)


def age_signal(age):
    return 0.5 if missing(age) else clip(1 - num(age) / 365)


def distance_km(lat1, lon1, lat2, lon2):
    a, b, c, d = map(math.radians, (num(lat1), num(lon1), num(lat2), num(lon2)))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 6371 * 2 * math.asin(min(1.0, math.sqrt(h)))


def email_sender(r, ctx):
    s, why = 0.0, []
    a, b = mail_domain(r["sender_address"]), mail_domain(r["reply_to"])
    if b and a != b:
        s += 0.4
        why.append("replies go to a different domain")
    for f in ("spf", "dkim", "dmarc"):
        if str(r[f]).strip().lower() != "pass":
            s += 0.2
            why.append(f.upper() + " did not pass")
    return clip(s), "; ".join(why) or "sender checks passed"


def email_url(r, ctx):
    p, why = url_points(r["url"])
    return clip(p / 60), "; ".join(why) or "no link structure concern"


def email_credential(r, ctx):
    hits = found_phrases(f"{r['subject']} {r['body']}", CREDENTIAL_PHRASES)
    return clip(len(hits) / 2), "phrases: " + ", ".join(hits) if hits else "no credential request"


def email_urgency(r, ctx):
    hits = found_phrases(f"{r['subject']} {r['body']}", URGENCY_PHRASES)
    return clip(len(hits) / 3), "phrases: " + ", ".join(hits) if hits else "no pressure language"


def reputation(r, ctx):
    v = num(r["domain_reputation"], 50)
    return clip((100 - v) / 100), f"reputation {v:.0f} out of 100"


ATTACH = {"none": 0.0, "pdf": 0.2, "docx": 0.3, "xlsx": 0.3, "zip": 0.8, "html": 1.0, "docm": 1.0, "iso": 1.0, "exe": 1.0}


def email_attachment(r, ctx):
    kind = clean_text(r["attachment_type"]).lower().strip(". ") or "none"
    return ATTACH.get(kind, 0.5), f"attachment type {kind}"


def email_context(r, ctx):
    hits = found_phrases(f"{r['subject']} {r['body']}", MONEY_PHRASES)
    first = yes(r["first_contact"])
    s = (0.5 if hits else 0) + (0.5 if first else 0)
    why = (["money or banking request"] if hits else []) + (["first contact from this sender"] if first else [])
    return s, "; ".join(why) or "fits normal communication"


def web_structure(r, ctx):
    p, why = url_points(r["url"])
    return clip(p / 60), "; ".join(why) or "clean structure"


def web_age(r, ctx):
    a = r["domain_age_days"]
    return age_signal(a), "age not available, neutral value used" if missing(a) else f"domain is {num(a):.0f} days old"


def web_lookalike(r, ctx):
    ratio, target = lookalike(host_of(r["url"]), ctx["protected"])
    return lookalike_signal(ratio), f"{ratio:.0%} similar to {target}" if target else "not close to a protected name"


def web_redirect(r, ctx):
    n = num(r["redirect_count"])
    off = base_domain(host_of(r["final_url"])) != base_domain(host_of(r["url"])) and bool(clean_text(r["final_url"]))
    return clip(n / 4 * 0.6 + (0.4 if off else 0)), f"{n:.0f} redirects" + (", ends on a different domain" if off else "")


CERTS = {"organization validated": 0.0, "domain validated": 0.4, "expired": 0.9, "self signed": 1.0, "none": 1.0}


def web_cert(r, ctx):
    k = clean_text(r["certificate_type"]).lower()
    young = num(r["certificate_age_days"], 30) < 14
    return clip(CERTS.get(k, 0.5) + (0.3 if young else 0)), "no certificate" if k == "none" else f"{k or 'unknown'} certificate" + (", issued under 14 days ago" if young else "")


def web_behavior(r, ctx):
    a, b, c = yes(r["has_login_form"]), yes(r["form_posts_offsite"]), yes(r["asks_for_government_id"])
    names = [n for n, f in (("login form", a), ("form sends data to another site", b), ("asks for government credentials", c)) if f]
    s = 0.2 * a + 0.4 * b + 0.4 * c
    return clip(s), "; ".join(names) or "no data collection seen"


def voice_auth(r, ctx):
    sim, art = num(r["voice_similarity"], 0.5), num(r["synthetic_artifact_score"], 0.5)
    return clip(0.5 * clip((0.85 - sim) / 0.35) + 0.5 * art), f"voice match {sim:.2f}, artifact score {art:.2f}"


def voice_live(r, ctx):
    k = clean_text(r["liveness_check"]).lower()
    return {"passed": 0.0, "not run": 0.5, "failed": 1.0}.get(k, 0.5), f"liveness check {k or 'unknown'}"


REQUESTS = {"meeting change": 0.0, "general question": 0.1, "data export": 0.8, "credential reset": 0.8, "vendor payment": 0.9, "wire transfer": 1.0}


def voice_request(r, ctx):
    k = clean_text(r["request_type"]).lower()
    return REQUESTS.get(k, 0.5), f"request type {k or 'unknown'}"


def voice_behavior(r, ctx):
    late = yes(r["out_of_hours"])
    usual, amt = max(num(r["usual_amount_usd"]), 1.0), num(r["amount_usd"])
    ratio = amt / usual
    return clip(0.4 * late + 0.6 * clip((ratio - 1) / 4)), f"amount is {ratio:.1f} times usual" + (", outside working hours" if late else "")


def voice_pressure(r, ctx):
    u, s = num(r["urgency_level"]), yes(r["secrecy_requested"])
    return clip(0.6 * u / 10 + 0.4 * s), f"urgency {u:.0f} out of 10" + (", caller asked for secrecy" if s else "")


def voice_channel(r, ctx):
    ok = yes(r["caller_number_matches"])
    return 0.0 if ok else 1.0, "number matches directory, which can still be spoofed" if ok else "number does not match the directory"


SENSITIVE = {"wire transfer", "vendor payment", "credential reset", "data export"}


def voice_gate(r):
    need = clean_text(r["request_type"]).lower() in SENSITIVE and not yes(r["callback_verified"])
    return need, "Hold: a sensitive request needs independent verification whatever the score."


def sms_destination(r, ctx):
    p, why = url_points(r["expanded_url"] or r["link"])
    return clip(p / 60), "; ".join(why) or "clean destination"


def sms_hidden(r, ctx):
    a, b = base_domain(host_of(r["link"])), base_domain(host_of(r["expanded_url"]))
    short, moved = a in SHORTENERS, bool(b) and a != b
    return clip(0.5 * short + 0.5 * moved), "; ".join((["shortened link"] if short else []) + (["real destination differs from what is shown"] if moved else [])) or "destination is visible"


def sms_login(r, ctx):
    a, b = yes(r["opens_login_page"]), yes(r["asks_app_install"])
    return clip(0.7 * a + 0.5 * b), "; ".join((["opens a login page"] if a else []) + (["asks for an app install"] if b else [])) or "no login or install"


def sms_pressure(r, ctx):
    hits = found_phrases(r["message"], URGENCY_PHRASES + ["fee", "undelivered", "missed delivery", "locked", "unpaid"])
    return clip(len(hits) / 2), "phrases: " + ", ".join(hits) if hits else "no pressure language"


def sms_sender(r, ctx):
    k = yes(r["known_sender"])
    return 0.0 if k else 1.0, "known sender" if k else "sender not in the contact directory"


def id_travel(r, ctx):
    d, v = num(r["distance_km"]), num(r["speed_kmh"])
    return (0.0 if d < 100 else clip((v - 500) / 400)), f"{d:,.0f} km needs {v:,.0f} km per hour"


def id_device(r, ctx):
    k = yes(r["device_known"])
    return 0.0 if k else 1.0, "registered device" if k else "device never seen before"


MFA = {"fido2 key": 0.0, "passkey": 0.0, "authenticator app": 0.3, "push prompt": 0.5, "sms code": 0.7, "none": 1.0}


def id_mfa(r, ctx):
    k = clean_text(r["mfa_method"]).lower() or "none"
    return MFA.get(k, 0.6), f"sign in method {k}"


def id_failed(r, ctx):
    n = num(r["failed_attempts"])
    return clip(n / 8), f"{n:.0f} failed attempts before success"


def id_access(r, ctx):
    ratio = num(r["download_mb"]) / max(num(r["usual_download_mb"]), 1)
    return clip((ratio - 1) / 9), f"downloads are {ratio:.1f} times usual"


def id_sending(r, ctx):
    ratio = num(r["messages_sent"]) / max(num(r["usual_messages_sent"]), 1)
    return clip((ratio - 1) / 9), f"sending is {ratio:.1f} times usual"


def id_rule(r, ctx):
    k = yes(r["new_forwarding_rule"])
    return 1.0 if k else 0.0, "new mailbox forwarding rule" if k else "no new mailbox rule"


def share(column, label):
    def inner(r, ctx):
        n = num(r[column])
        return clip((n - 1) / 4), f"{label} seen in {n:.0f} untrusted messages" if n else f"no shared {label}"
    return inner


def graph_size(r, ctx):
    n = num(r["campaign_size"])
    return clip((n - 1) / 9), f"campaign holds {n:.0f} messages"


def graph_spread(r, ctx):
    n = num(r["campaign_recipients"])
    return clip((n - 1) / 9), f"{n:.0f} different recipients"


def ir_conf(r, ctx):
    v = num(r["detection_confidence"])
    return clip(v / 100), f"confidence {v:.0f} out of 100"


def ir_spread(r, ctx):
    v = num(r["messages_delivered"])
    return clip(math.log10(max(v, 1)) / 3), f"{v:.0f} messages delivered"


def ir_click(r, ctx):
    a, b = num(r["users_clicked"]), max(num(r["messages_delivered"]), 1)
    return clip(a / b / 0.2), f"{a:.0f} users clicked, {a / b:.0%} of deliveries"


def ir_creds(r, ctx):
    v = num(r["credentials_submitted"])
    return clip(v / 3), f"{v:.0f} users gave credentials"


def ir_priv(r, ctx):
    k = yes(r["privileged_account_involved"])
    return 1.0 if k else 0.0, "privileged account involved" if k else "standard accounts only"


def ir_crit(r, ctx):
    v = num(r["asset_criticality"], 3)
    return clip((v - 1) / 4), f"asset criticality {v:.0f} out of 5"


def aw_click(r, ctx):
    v = num(r["click_rate"])
    return clip(v / 0.5), f"clicked {v:.0%} of simulations"


def aw_submit(r, ctx):
    v = num(r["submission_rate"])
    return clip(v / 0.3), f"entered data in {v:.0%} of simulations"


def aw_report(r, ctx):
    v = num(r["report_rate"])
    return clip(1 - v), f"reported {v:.0%} of simulations"


def aw_repeat(r, ctx):
    v = max(num(r[c]) for c in LURES)
    return clip((v - 1) / 3), f"{v:.0f} clicks on the weakest lure, {r['weakest_lure']}"


def aw_age(r, ctx):
    v = num(r["days_since_training"], 365)
    return clip(v / 365), f"{v:.0f} days since training"


def aw_access(r, ctx):
    k = clean_text(r["access_level"]).lower()
    return {"standard": 0.2, "sensitive": 0.6, "privileged": 1.0}.get(k, 0.5), f"{k or 'unknown'} access"


LURES = ["clicks_document_share", "clicks_payroll", "clicks_delivery", "clicks_sign_in_prompt"]
TRAINING = {
    "document share": "Checking shared document notices before signing in",
    "payroll": "Spotting false payroll and benefits messages",
    "delivery": "Handling delivery texts and QR codes safely",
    "sign in prompt": "Refusing sign in prompts you did not start",
    "none": "Annual refresher only",
}


def bec_bank(r, ctx):
    a, b = clean_text(r["bank_last4_on_file"]), clean_text(r["bank_last4_requested"])
    changed, abroad = a != b, yes(r["bank_country_changed"])
    return clip(0.7 * changed + 0.3 * abroad), "; ".join((["bank account differs from the vendor file"] if changed else []) + (["bank country changed"] if abroad else [])) or "bank account matches the vendor file"


def bec_domain(r, ctx):
    a, b = mail_domain(r["sender_address"]), base_domain(r["vendor_domain"])
    return (0.0 if a == b else 1.0), "sender domain matches vendor" if a == b else f"sender uses {a or 'no domain'}, vendor file says {b}"


def bec_amount(r, ctx):
    z = num(r["amount_z_score"])
    return clip(z / 3), f"amount is {z:.1f} standard deviations above normal"


def bec_urgency(r, ctx):
    hits = found_phrases(r["message"], URGENCY_PHRASES + ["confidential", "do not call"])
    return clip(len(hits) / 2), "phrases: " + ", ".join(hits) if hits else "no pressure language"


def bec_exec(r, ctx):
    k = yes(r["claims_executive"])
    return 1.0 if k else 0.0, "claims executive authority" if k else "no executive claim"


def bec_auth(r, ctx):
    k = clean_text(r["dmarc"]).lower() == "pass"
    return 0.0 if k else 1.0, "DMARC passed" if k else "DMARC did not pass"


def bec_verify(r, ctx):
    k = yes(r["callback_verified"])
    return 0.0 if k else 1.0, "confirmed by call back" if k else "no call back on file"


def bec_gate(r):
    changed = clean_text(r["bank_last4_on_file"]) != clean_text(r["bank_last4_requested"])
    return changed and not yes(r["callback_verified"]), "Hold: a bank detail change needs a call back to the number already on file."


def pr_growth(r, ctx):
    v = num(r["growth_rate"])
    return clip(v), f"last four weeks changed {v:+.0%} against the prior four"


def pr_volume(r, ctx):
    v = num(r["forecast_next_week"])
    return clip(v / 20), f"{v:.1f} attempts forecast next week"


def pr_exposure(r, ctx):
    v = num(r["exposure_score"], 50)
    return clip(v / 100), f"exposure {v:.0f} out of 100"


def pr_ioc(r, ctx):
    v = num(r["matched_indicators"])
    return clip(v / 10), f"{v:.0f} current indicators matched"


def pr_gap(r, ctx):
    v = num(r["control_coverage"], 50)
    return clip(1 - v / 100), f"controls cover {v:.0f} percent"


WEEKS = [f"week_{i:02d}" for i in range(1, 13)]


def trend_forecast(values, ahead=1, window=8):
    """Fit a straight line to the latest weeks and extend it."""
    y = np.array([num(v) for v in values][-window:], dtype=float)
    if len(y) < 2:
        return max(0.0, float(y[-1])) if len(y) else 0.0
    x = np.arange(len(y))
    slope, start = np.polyfit(x, y, 1)
    return max(0.0, float(start + slope * (len(y) - 1 + ahead)))


def prep_email(df, ctx):
    df["url_points"] = [url_points(u)[0] for u in df["url"]]
    df["failed_checks"] = [sum(str(r[c]).strip().lower() != "pass" for c in ("spf", "dkim", "dmarc")) for _, r in df.iterrows()]
    return df


def prep_web(df, ctx):
    df["url_points"] = [url_points(u)[0] for u in df["url"]]
    df["lookalike_similarity"] = [round(lookalike(host_of(u), ctx["protected"])[0], 2) for u in df["url"]]
    return df


def prep_sms(df, ctx):
    df["url_points"] = [url_points(b or a)[0] for a, b in zip(df["link"], df["expanded_url"])]
    return df


def prep_identity(df, ctx):
    dist = [distance_km(r["previous_lat"], r["previous_lon"], r["current_lat"], r["current_lon"]) for _, r in df.iterrows()]
    df["distance_km"] = np.round(dist, 0)
    df["speed_kmh"] = np.round([d / max(num(h, 24), 0.05) for d, h in zip(dist, df["hours_since_previous"])], 0)
    return df


GRAPH_KEYS = {"source_ip": "IP address", "sender_domain": "Domain", "url_host": "URL host", "attachment_hash": "Attachment"}


def build_graph(df):
    g = nx.Graph()
    for i, r in df.iterrows():
        if yes(r["trusted_sender"]):
            continue
        g.add_node(("Message", str(i)), kind="Message", label=clean_text(r["record_id"]))
        for col, kind in GRAPH_KEYS.items():
            value = clean_text(r[col]).lower().strip()
            if value and value != "none":
                g.add_node((kind, value), kind=kind, label=value)
                g.add_edge(("Message", str(i)), (kind, value))
    return g


def prep_graph(df, ctx):
    g = build_graph(df)
    for col, kind in GRAPH_KEYS.items():
        df["shared_" + col] = [0 if yes(r["trusted_sender"]) else (g.degree((kind, clean_text(r[col]).lower().strip())) if (kind, clean_text(r[col]).lower().strip()) in g else 0) for _, r in df.iterrows()]
    df["campaign"], df["campaign_size"], df["campaign_recipients"] = "None", 0, 0
    groups = [[int(n[1]) for n in c if n[0] == "Message"] for c in nx.connected_components(g)]
    groups = sorted(groups, key=lambda c: (-len(c), min(c)))
    k = 0
    for members in groups:
        name = "None"
        if len(members) >= 3:
            k += 1
            name = f"Campaign {k}"
        df.loc[members, "campaign"] = name
        df.loc[members, "campaign_size"] = len(members)
        df.loc[members, "campaign_recipients"] = df.loc[members, "recipient"].nunique()
    return df


def prep_aware(df, ctx):
    total = df[LURES].sum(axis=1)
    sent = df["simulations_sent"].clip(lower=1)
    df["click_rate"] = (total / sent).round(3)
    df["submission_rate"] = (df["credentials_submitted"] / sent).round(3)
    df["report_rate"] = (df["reported"] / sent).clip(upper=1).round(3)
    df["weakest_lure"] = ["none" if t <= 0 else LURES[int(np.argmax(v))].replace("clicks_", "").replace("_", " ") for t, v in zip(total, df[LURES].to_numpy(dtype=float))]
    df["recommended_training"] = df["weakest_lure"].map(TRAINING)
    return df


def prep_bec(df, ctx):
    df["amount_z_score"] = ((df["amount_usd"] - df["usual_amount_usd"]) / df["amount_std_usd"].clip(lower=1)).round(2)
    return df


def prep_predict(df, ctx):
    recent, prior = df[WEEKS[8:]].mean(axis=1), df[WEEKS[4:8]].mean(axis=1)
    df["growth_rate"] = ((recent - prior) / prior.clip(lower=1)).round(3)
    df["forecast_next_week"] = [round(trend_forecast(r), 1) for r in df[WEEKS].to_numpy(dtype=float)]
    return df


def rid(prefix, n):
    return [f"{prefix}-{i + 1:03d}" for i in range(n)]


DEPTS = ["Finance", "Human Resources", "Operations", "Legal", "Benefits", "Field Services"]
BASE_TIME = datetime(2026, 9, 1, 8, 0)


def gen_email(n, seed):
    rng = np.random.default_rng(seed)
    bad = [
        ("Benefits Center", "benefits@knet-agency-benefits.example", "help@quick-mailbox.example", "Final notice: benefits election expires today", "Your election window closes today. Sign in immediately and confirm your identity to keep coverage.", "https://benefits-login.knet-agency-benefits.example/verify", 18, "none"),
        ("Document Service", "share@doc-share-alerts.example", "share@doc-share-alerts.example", "A colleague shared a document with you", "A file is waiting for you. Log in with your work password to view it before it expires.", "https://doc-share-alerts.example/login/verify", 35, "html"),
        ("Director Office", "director.office@quick-mailbox.example", "director.office@quick-mailbox.example", "Quick favor", "I am in meetings all day and need this handled right away. Please arrange the wire payment and keep it between us.", "", 40, "none"),
        ("Service Desk", "support@kn3t-agency.example", "support@kn3t-agency.example", "Mailbox will be suspended within 24 hours", "Your mailbox is full. Verify your account and password today to avoid losing messages.", "http://203.0.113.45/account/verify", 8, "none"),
        ("Regional Contractor", "billing@acme-parts-billing.example", "accounts@quick-mailbox.example", "Updated remittance information", "Please use the new bank details for the attached invoice. Payment is expected today.", "", 30, "zip"),
        ("Priya Nolan", "priya.nolan@knet-agency.example", "priya.nolan@knet-agency.example", "Revised project notes", "Hello, I moved the project notes to a new workspace. Please log in there when you have a moment.", "https://project-notes-space.example/open", 55, "none"),
    ]
    good = [
        ("Payroll Office", "payroll@knet-agency.example", "payroll@knet-agency.example", "Pay calendar for next quarter", "The pay calendar is now on the intranet. No action is needed.", "https://intranet.knet-agency.example/calendar", 98, "none"),
        ("Omar Reyes", "omar.reyes@knet-agency.example", "omar.reyes@knet-agency.example", "Agenda for Thursday", "Here is the agenda for Thursday. Let me know if you would like to add a topic.", "", 97, "docx"),
        ("Acme Parts", "accounts@acme-parts.example", "accounts@acme-parts.example", "Invoice for September order", "Please find the invoice for the September order. Terms are unchanged.", "", 92, "pdf"),
        ("Service Desk", "support@knet-agency.example", "support@knet-agency.example", "Urgent maintenance today", "Urgent network maintenance starts today at six. Please save your work and log in again afterwards.", "https://status.knet-agency.example/notice", 98, "none"),
        ("Training Team", "training@knet-agency.example", "training@knet-agency.example", "Course reminder", "Your annual course is due at the end of the month. Open the learning site from the intranet.", "https://learn.knet-agency.example/course", 97, "none"),
        ("City Library", "news@city-library.example", "news@city-library.example", "Autumn reading events", "Join us for a series of reading events this autumn.", "https://city-library.example/events", 84, "none"),
    ]
    rows = [dict(sender_name="Payroll Services", sender_address="payroll@knet-agency-payro11.example", reply_to="hr-desk@quick-mailbox.example", spf="Fail", dkim="Fail", dmarc="Fail", subject="Urgent: payroll update required today", body="We could not process your direct deposit. Sign in immediately and confirm your identity with your password and new bank details, or your pay will be delayed.", url="http://secure-login.verify.knet-agency-payro11.example:8080/account", domain_reputation=0, attachment_type="pdf", first_contact="Yes", ai_text_likelihood=91, department="Finance", synthetic_truth="Attack")]
    for _ in range(n - 1):
        attack = rng.random() < 0.5
        k = int(rng.integers(6))
        t = (bad if attack else good)[k]
        inside = attack and k == 5
        fail = lambda p: "Fail" if rng.random() < p else "Pass"
        p = 0.0 if inside else (0.6 if attack else 0.05)
        rows.append(dict(sender_name=t[0], sender_address=t[1], reply_to=t[2], spf=fail(p), dkim=fail(p), dmarc=fail(p), subject=t[3], body=t[4], url=t[5], domain_reputation=int(np.clip(t[6] + rng.integers(-8, 9), 0, 100)), attachment_type=t[7], first_contact="Yes" if rng.random() < (0.1 if inside else 0.8 if attack else 0.12) else "No", ai_text_likelihood=int(rng.integers(20, 98)), department=str(rng.choice(DEPTS)), synthetic_truth="Attack" if attack else "Legitimate"))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("EML", n))
    df.insert(1, "received", [(BASE_TIME + timedelta(hours=5 * i)).strftime("%Y-%m-%d %H:%M") for i in range(n)])
    return df


def gen_web(n, seed):
    rng = np.random.default_rng(seed + 2)
    bad = ["http://fed-porta1-signin.example/verify/account", "https://fed-portal.secure-access-check.example/login", "http://198.51.100.77/fed-portal/login", "https://knet-agency-update.example/password/reset", "https://go-short.example/x7Qa", "https://knetagency.example/signin", "https://quiet-garden-notes.example/form"]
    good = ["https://www.fed-portal.example/home", "https://intranet.knet-agency.example/news", "https://knet-bank.example/login", "https://weather-service.example/today", "https://acme-parts.example/catalog", "https://new-cafe-menu.example/"]
    rows = [dict(url="http://fed-porta1-signin.secure-verify.example/account/login", domain_age_days=3, domain_reputation=5, redirect_count=3, final_url="http://203.0.113.90/collect", certificate_type="None", certificate_age_days=0, has_login_form="Yes", form_posts_offsite="Yes", asks_for_government_id="Yes", synthetic_truth="Attack")]
    for _ in range(n - 1):
        a = rng.random() < 0.5
        u = str(rng.choice(bad if a else good))
        fresh = "new-cafe" in u
        rows.append(dict(url=u, domain_age_days=int(rng.integers(1, 90)) if a or fresh else int(rng.integers(700, 5000)), domain_reputation=int(rng.integers(5, 50)) if a else int(rng.integers(55, 70)) if fresh else int(rng.integers(80, 100)), redirect_count=int(rng.integers(0, 5)) if a else int(rng.integers(0, 2)), final_url=("https://login-collect.example/post" if a and rng.random() < 0.6 else u), certificate_type=str(rng.choice(["Domain validated", "Self signed", "Expired", "None"], p=[0.6, 0.15, 0.1, 0.15])) if a else str(rng.choice(["Organization validated", "Domain validated"])), certificate_age_days=int(rng.integers(0, 25)) if a else int(rng.integers(20, 300)), has_login_form="Yes" if (rng.random() < 0.9 if a else "login" in u) else "No", form_posts_offsite="Yes" if a and rng.random() < 0.6 else "No", asks_for_government_id="Yes" if a and rng.random() < 0.55 else "No", synthetic_truth="Attack" if a else "Legitimate"))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("WEB", n))
    return df


def gen_voice(n, seed):
    rng = np.random.default_rng(seed + 3)
    rows = [dict(claimed_role="Agency Director", voice_similarity=0.71, synthetic_artifact_score=0.88, liveness_check="Failed", request_type="Wire transfer", amount_usd=248000, usual_amount_usd=20000, urgency_level=10, secrecy_requested="Yes", out_of_hours="Yes", caller_number_matches="No", callback_verified="No", synthetic_truth="Attack")]
    for _ in range(n - 1):
        a = rng.random() < 0.45
        usual = int(rng.choice([5000, 10000, 20000, 40000]))
        req = str(rng.choice(["Wire transfer", "Vendor payment", "Credential reset", "Data export"] if a else ["Meeting change", "General question", "Vendor payment", "Data export"], p=None if a else [0.35, 0.35, 0.2, 0.1]))
        money = req in ("Wire transfer", "Vendor payment")
        rows.append(dict(claimed_role=str(rng.choice(["Agency Director", "Chief Financial Officer", "Program Manager", "Regional Administrator"])), voice_similarity=round(float(np.clip(rng.normal(0.68 if a else 0.9, 0.09), 0.3, 0.99)), 2), synthetic_artifact_score=round(float(np.clip(rng.normal(0.68 if a else 0.18, 0.17), 0.01, 0.99)), 2), liveness_check=str(rng.choice(["Failed", "Not run", "Passed"], p=[0.5, 0.35, 0.15] if a else [0.03, 0.2, 0.77])), request_type=req, amount_usd=int(usual * (rng.uniform(1.5, 9) if a else rng.uniform(0.3, 1.4))) if money else 0, usual_amount_usd=usual, urgency_level=int(rng.integers(5, 11) if a else rng.integers(0, 6)), secrecy_requested="Yes" if rng.random() < (0.6 if a else 0.03) else "No", out_of_hours="Yes" if rng.random() < (0.5 if a else 0.12) else "No", caller_number_matches="Yes" if rng.random() < (0.3 if a else 0.93) else "No", callback_verified="Yes" if not a and rng.random() < 0.6 else "No", synthetic_truth="Attack" if a else "Legitimate"))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("VOC", n))
    return df


def gen_sms(n, seed):
    rng = np.random.default_rng(seed + 4)
    bad = [
        ("SMS", "Missed delivery. A small fee is unpaid. Confirm today or your parcel is returned.", "https://go-short.example/p9", "http://parcel-redelivery-login.example/account/verify", "None"),
        ("QR code", "Scan to pay for parking. Unpaid vehicles will be towed today.", "https://go-short.example/prk", "https://city-parking-pay-secure.example/login", "Parking meter"),
        ("QR code", "Scan to keep your mailbox active. Access expires today.", "https://knet-agency-qr.example/signin", "https://knet-agency-qr.example/signin", "Office poster"),
        ("SMS", "Your bank card is locked. Log in right away to restore access.", "https://knet-bank-alerts.example/login", "https://knet-bank-alerts.example/login", "None"),
        ("Chat app", "Hi, it is the help desk. Please install the new sign in app from this link.", "https://go-short.example/app", "https://signin-app-update.example/install", "None"),
    ]
    good = [
        ("SMS", "Your appointment is confirmed for Tuesday at ten.", "", "", "None"),
        ("SMS", "Your parcel arrives tomorrow. Track it in the carrier app.", "https://parcel-carrier.example/track", "https://parcel-carrier.example/track", "None"),
        ("QR code", "Scan for the cafeteria menu.", "https://intranet.knet-agency.example/menu", "https://intranet.knet-agency.example/menu", "Office poster"),
        ("Chat app", "The meeting room moved to the second floor.", "", "", "None"),
        ("SMS", "Survey: how was your visit today?", "https://go-short.example/sv", "https://city-clinic.example/survey", "None"),
    ]
    rows = []
    for i in range(n):
        a = i == 0 or rng.random() < 0.5
        t = bad[0] if i == 0 else (bad if a else good)[int(rng.integers(5))]
        rows.append(dict(channel=t[0], sender_id=f"202-555-01{int(rng.integers(10, 99))}" if a else str(rng.choice(["KNET-HR", "CARRIER", "CITY-CLINIC"])), known_sender="No" if a or rng.random() < 0.15 else "Yes", message=t[1], link=t[2], expanded_url=t[3], physical_location=t[4], domain_age_days=2 if i == 0 else int(rng.integers(1, 120)) if a else int(rng.integers(500, 4000)), opens_login_page="Yes" if a and "install" not in t[3] else "No", asks_app_install="Yes" if "install" in t[3] else "No", synthetic_truth="Attack" if a else "Legitimate"))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("MOB", n))
    return df


CITIES = {"Baltimore": (39.29, -76.61), "Washington": (38.91, -77.04), "Annapolis": (38.98, -76.49), "Denver": (39.74, -104.99), "Seattle": (47.61, -122.33), "London": (51.51, -0.13), "Singapore": (1.35, 103.82), "Sao Paulo": (-23.55, -46.63), "Nairobi": (-1.29, 36.82), "Sydney": (-33.87, 151.21)}


def gen_identity(n, seed):
    rng = np.random.default_rng(seed + 5)
    near, far = ["Baltimore", "Washington", "Annapolis"], ["London", "Singapore", "Sao Paulo", "Nairobi", "Sydney", "Seattle"]
    rows = []
    for i in range(n):
        a = i == 0 or rng.random() < 0.4
        home = "Baltimore" if i == 0 else str(rng.choice(near))
        travel = not a and rng.random() < 0.15
        there = "Singapore" if i == 0 else str(rng.choice(far)) if (a and rng.random() < 0.75) or travel else str(rng.choice(near))
        base_dl, base_ms = int(rng.integers(40, 200)), int(rng.integers(15, 60))
        rows.append(dict(user=f"user{int(rng.integers(100, 180))}", login_time=(BASE_TIME + timedelta(hours=7 * i)).strftime("%Y-%m-%d %H:%M"), previous_city=home, previous_lat=CITIES[home][0], previous_lon=CITIES[home][1], current_city=there, current_lat=CITIES[there][0], current_lon=CITIES[there][1], hours_since_previous=1.5 if i == 0 else round(float(rng.uniform(0.5, 6) if a else rng.uniform(26, 60) if travel else rng.uniform(4, 30)), 1), device_known="No" if i == 0 or rng.random() < (0.85 if a else 0.08) else "Yes", mfa_method="None" if i == 0 else str(rng.choice(["None", "SMS code", "Push prompt"] if a else ["FIDO2 key", "Passkey", "Authenticator app", "Push prompt"])), failed_attempts=9 if i == 0 else int(rng.integers(0, 10) if a else rng.integers(0, 3)), download_mb=int(base_dl * (12 if i == 0 else rng.uniform(1, 13) if a else rng.uniform(0.4, 1.8))), usual_download_mb=base_dl, messages_sent=int(base_ms * (14 if i == 0 else rng.uniform(1, 12) if a else rng.uniform(0.4, 1.7))), usual_messages_sent=base_ms, new_forwarding_rule="Yes" if i == 0 or (a and rng.random() < 0.55) else "No", synthetic_truth="Attack" if a else "Legitimate"))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("IDN", n))
    return df


def gen_graph(n, seed):
    rng = np.random.default_rng(seed + 6)
    rows = []
    for i in range(20):
        rows.append(dict(sender_address=f"{['billing', 'notice', 'helpdesk', 'payroll', 'share'][i % 5]}{i}@{['parcel-note', 'payro11-help', 'doc-view', 'bill-center', 'mail-notice'][i % 5]}.example", sender_domain=f"{['parcel-note', 'payro11-help', 'doc-view', 'bill-center', 'mail-notice'][i % 5]}.example", source_ip=f"203.0.113.{10 + i % 3}", url_host="" if i % 7 == 3 else f"{['login-gate', 'verify-gate', 'open-gate'][(i // 2) % 3]}.example", attachment_hash="" if i % 3 else f"hash-a{i % 2}f3", recipient=f"employee{i + 1:02d}@knet-agency.example", trusted_sender="No", synthetic_truth="Attack"))
    for i in range(8):
        rows.append(dict(sender_address=f"claims{i}@{['refund-desk', 'tax-claims'][i % 2]}.example", sender_domain=f"{['refund-desk', 'tax-claims'][i % 2]}.example", source_ip=f"198.51.100.{20 + i // 4}", url_host="claim-form.example" if i % 3 else "", attachment_hash="hash-b77c" if i % 2 else "", recipient=f"employee{40 + i % 5}@knet-agency.example", trusted_sender="No", synthetic_truth="Attack"))
    for i in range(max(0, n - 28)):
        t = i % 3 != 0
        rows.append(dict(sender_address=f"staff{i}@knet-agency.example" if t else f"info{i}@vendor{i}.example", sender_domain="knet-agency.example" if t else f"vendor{i}.example", source_ip="192.0.2.10" if t else f"192.0.2.{50 + i}", url_host="intranet.knet-agency.example" if t else f"vendor{i}.example", attachment_hash="", recipient=f"employee{int(rng.integers(1, 60)):02d}@knet-agency.example", trusted_sender="Yes" if t else "No", synthetic_truth="Legitimate"))
    df = pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)
    df.insert(0, "record_id", rid("LNK", len(df)))
    df.insert(1, "received", [(BASE_TIME + timedelta(hours=2 * i)).strftime("%Y-%m-%d %H:%M") for i in range(len(df))])
    return df


def gen_incident(n, seed):
    rng = np.random.default_rng(seed + 7)
    rows = [dict(incident_type="Payroll credential theft", related_campaign="Campaign 1", detection_confidence=97, messages_delivered=640, users_clicked=88, credentials_submitted=9, privileged_account_involved="Yes", asset_criticality=5, minutes_to_detect=22, status="Open")]
    kinds = ["False document share", "Payroll credential theft", "Invoice change request", "QR code sign in", "Delivery text"]
    for i in range(n - 1):
        m = int(10 ** rng.uniform(0.3, 2.9))
        c = int(rng.binomial(m, rng.uniform(0, 0.18)))
        rows.append(dict(incident_type=str(rng.choice(kinds)), related_campaign="Campaign 2" if i == 0 else "None", detection_confidence=int(rng.integers(25, 100)), messages_delivered=m, users_clicked=c, credentials_submitted=int(rng.binomial(c, 0.15)), privileged_account_involved="Yes" if rng.random() < 0.2 else "No", asset_criticality=int(rng.integers(1, 6)), minutes_to_detect=int(rng.integers(5, 240)), status=str(rng.choice(["Open", "Investigating"]))))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("INC", n))
    return df


def gen_aware(n, seed):
    rng = np.random.default_rng(seed + 8)
    rows = [dict(department="Benefits", simulations_sent=10, clicks_document_share=5, clicks_payroll=1, clicks_delivery=1, clicks_sign_in_prompt=0, credentials_submitted=4, reported=0, days_since_training=410, access_level="Sensitive")]
    for _ in range(n - 1):
        d = str(rng.choice(DEPTS))
        w = float(np.clip(rng.beta(1.6, 5) + (0.1 if d in ("Benefits", "Finance") else 0), 0, 0.8))
        clicks = [int(rng.binomial(3, min(1, w * m))) for m in (1.4, 1.0, 0.9, 0.7)]
        t = sum(clicks)
        rows.append(dict(department=d, simulations_sent=12, clicks_document_share=clicks[0], clicks_payroll=clicks[1], clicks_delivery=clicks[2], clicks_sign_in_prompt=clicks[3], credentials_submitted=int(rng.binomial(t, 0.4)), reported=int(rng.binomial(12 - t, float(np.clip(0.75 - w, 0.1, 0.9)))), days_since_training=int(rng.integers(10, 480)), access_level=str(rng.choice(["Standard", "Sensitive", "Privileged"], p=[0.6, 0.28, 0.12]))))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("EMP", n))
    return df


def gen_bec(n, seed):
    rng = np.random.default_rng(seed + 9)
    vendors = [("Acme Parts", "acme-parts.example", 18000, 3500, "4471"), ("Harbor Fuel", "harbor-fuel.example", 42000, 6000, "9026"), ("Bright Janitorial", "bright-janitorial.example", 6500, 900, "3318"), ("Delta Staffing", "delta-staffing.example", 27000, 5000, "7750")]
    rows = [dict(vendor="Acme Parts", vendor_domain="acme-parts.example", sender_address="accounts@acme-parts-billing.example", message="Our bank account changed. Send the payment today to the new account. This is confidential, please do not call.", amount_usd=46800, usual_amount_usd=18000, amount_std_usd=3500, bank_last4_on_file="4471", bank_last4_requested="8093", bank_country_changed="Yes", claims_executive="Yes", dmarc="Fail", callback_verified="No", synthetic_truth="Attack")]
    for _ in range(n - 1):
        a = rng.random() < 0.42
        v = vendors[int(rng.integers(4))]
        inside = a and rng.random() < 0.25
        change = a or rng.random() < 0.1
        rows.append(dict(vendor=v[0], vendor_domain=v[1], sender_address="accounts@" + (v[1] if not a or inside else v[1].split(".")[0] + str(rng.choice(["-billing", "-accounts", "s"])) + ".example"), message=str(rng.choice(["Please update our bank details before the next payment. This is urgent.", "New remittance account attached. Pay immediately to avoid late charges.", "The director approved this transfer. Keep it confidential and act now."])) if a else ("We changed banks this month. Please call your usual contact to confirm." if change else "Monthly invoice attached. Terms are unchanged."), amount_usd=int(max(500, rng.normal(v[2] * (1.5 if a else 1), v[3]))), usual_amount_usd=v[2], amount_std_usd=v[3], bank_last4_on_file=v[4], bank_last4_requested=str(rng.integers(1000, 9999)) if change else v[4], bank_country_changed="Yes" if a and rng.random() < 0.4 else "No", claims_executive="Yes" if a and rng.random() < 0.35 else "No", dmarc="Fail" if a and not inside and rng.random() < 0.7 else "Pass", callback_verified="No" if a or rng.random() < 0.15 else "Yes", synthetic_truth="Attack" if a else "Legitimate"))
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("PAY", n))
    return df


ATTACKS = ["Executive impersonation", "Credential theft", "Invoice fraud", "QR code phishing"]


def gen_predict(n, seed):
    rng = np.random.default_rng(seed + 10)
    pairs = [(d, a) for a in ATTACKS for d in DEPTS]
    rows = []
    for i in range(min(n, len(pairs))):
        d, a = pairs[i]
        level, slope = (3, 1.6) if i == 0 else (rng.uniform(1, 10), rng.normal(0.15, 0.4))
        vals = rng.poisson(np.clip(level + slope * np.arange(12), 0.3, None))
        row = dict(department=d, attack_type=a)
        row.update({w: int(v) for w, v in zip(WEEKS, vals)})
        row.update(exposure_score=88 if i == 0 else int(rng.integers(20, 90)), matched_indicators=9 if i == 0 else int(rng.integers(0, 9)), control_coverage=35 if i == 0 else int(rng.integers(35, 95)))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.insert(0, "record_id", rid("TRD", len(df)))
    return df


YN = ["Yes", "No"]
TRUTH = ("synthetic_truth", "choice", "", "The known answer in the synthetic data. It is used only to measure accuracy and never feeds the score.", ["Attack", "Legitimate", ""])
ID = ("record_id", "id", "", "Unique reference for the record, used in reports and the audit trail.")

USECASES = {
    "email": dict(
        nav="AI Phishing Email Analyzer", tab="1 Email", title="AI-generated phishing email detection", gen=gen_email, n=40, prep=prep_email,
        what="This use case reads each email as a set of independent signals: who sent it, where its link goes, what it asks for, how hard it pushes, what it attaches and whether the request fits normal business. The signals are added into one score that an analyst can check line by line.",
        why="AI tools let criminals write fluent, personal and error free messages in any language at almost no cost. The spelling mistakes that staff were trained to look for are gone, so one believable payroll or document message can hand over a working account.",
        example="An employee receives a convincing payroll update request. The system flags the unusual payment instruction and the sender inconsistencies, then recommends quarantine.",
        protect=["Publish SPF, DKIM and an enforced DMARC policy so forged copies of your domain are rejected.", "Use phishing-resistant sign in such as FIDO2 security keys or passkeys, so a stolen password is not enough.", "Open links and attachments in an isolated browser or sandbox.", "Confirm pay and bank changes in the official portal, never by replying to a message.", "Give staff a one step report button and act on reports quickly."],
        attack=["Criminal collects names and roles", "AI writes a polished payroll message", "Employee trusts the message", "Password is typed into a fake page", "Pay is diverted and the account is used again"],
        defend=["SPF, DKIM and DMARC checked", "Seven signals scored together", "High score goes to quarantine", "Analyst reviews the evidence", "Sender and link blocked for everyone"],
        controls=[("Email authentication enforced", 0.35), ("Phishing-resistant MFA", 0.5), ("Link and attachment isolation", 0.35), ("Staff reporting and training", 0.2)],
        fields=[ID, ("received", "text", "", "Date and time the message arrived."), ("sender_name", "text", "", "Name shown to the reader. Anyone can type any name here."), ("sender_address", "text", "", "Actual sending address. Its domain is compared with the reply address."), ("reply_to", "text", "", "Where a reply would go. A different domain is a warning sign."), ("spf", "choice", "Fail", "Whether the sending server is allowed to send for that domain.", ["Pass", "Fail"]), ("dkim", "choice", "Fail", "Whether the message carries a valid signature from the domain.", ["Pass", "Fail"]), ("dmarc", "choice", "Fail", "Whether SPF or DKIM lines up with the visible sender domain.", ["Pass", "Fail"]), ("subject", "text", "", "Subject line. It is searched for credential, urgency and money phrases."), ("body", "long", "", "Message text. It is searched for the same phrases."), ("url", "text", "", "Main link in the message. Only its structure is read; it is never opened."), ("domain_reputation", "num", 50, "Trust rating from a threat feed, 0 is worst and 100 is best."), ("attachment_type", "text", "none", "File ending of the attachment, such as pdf, zip or html."), ("first_contact", "choice", "No", "Whether this sender has never written to the organization before.", YN), ("ai_text_likelihood", "num", 0, "An estimate that AI wrote the text. Shown for information only, with zero weight, because honest messages can also be written by AI."), ("department", "text", "", "Department of the person who received the message."), TRUTH],
        derived=[("url_points", "Structure points for the link, from 0 to 100. See use case 2 for the checks."), ("failed_checks", "Count of SPF, DKIM and DMARC checks that did not pass.")],
        factors=[
            ("Sender identity anomaly", 20, email_sender, "0.4 if the reply domain differs + 0.2 for each of SPF, DKIM and DMARC that did not pass", "The reader sees a friendly name, not the real sender", "Enforce DMARC and show an external sender banner"),
            ("Suspicious URL", 20, email_url, "url_points / 60, limited to 1", "The link hides a hostile destination", "Rewrite and check links at the time of click"),
            ("Credential harvesting indicators", 20, email_credential, "number of credential phrases found / 2, limited to 1", "Staff can be talked into typing a password", "Use passkeys so there is no password to give"),
            ("Urgency and social engineering", 15, email_urgency, "number of urgency phrases found / 3, limited to 1", "Pressure stops people from checking", "Teach staff that pressure is a reason to pause"),
            ("Domain reputation", 10, reputation, "(100 - domain_reputation) / 100", "New or abused domains pass simple filters", "Use threat feeds and delay mail from new domains"),
            ("Suspicious attachment", 10, email_attachment, "fixed value by type: none 0, pdf 0.2, docx and xlsx 0.3, zip 0.8, html, docm, iso and exe 1, other 0.5", "A file can carry code or a fake sign in page", "Open attachments in a sandbox and block risky types"),
            ("Contextual inconsistencies", 5, email_context, "0.5 if money or banking is mentioned + 0.5 if this is the first contact", "Unusual requests are not compared with normal practice", "Require a second channel for money requests"),
        ],
        actions=["Deliver and log", "Deliver with a warning banner and queue for review", "Quarantine and investigate", "Quarantine and investigate at once, then block the sender and link"],
        cols=["sender_address", "subject", "url", "attachment_type"], text=["subject", "body"],
    ),
    "web": dict(
        nav="URL and Fake Website Detection", tab="2 URL", title="Malicious URL and fake website detection", gen=gen_web, n=40, prep=prep_web,
        what="This use case judges a web address before anyone visits it. It reads the structure of the link, compares the name with sites you protect, and adds domain age, reputation, redirects, certificate and page behavior where you can supply them.",
        why="A copied sign in page takes minutes to build and can look identical to the real one. A padlock only shows that traffic is encrypted, not that the owner is honest. Stolen government credentials can open benefits, personnel and mission systems.",
        example="A fake federal employee portal tries to collect government credentials. The system identifies the lookalike name and the off site form, then shows a block page.",
        protect=["Send web traffic through a secure gateway or protective DNS that blocks new and known bad domains.", "Use passkeys or security keys, which refuse to work on the wrong domain.", "Watch certificate and domain registrations for names close to yours.", "Isolate uncategorized sites in a remote browser.", "Reach important portals from a bookmark, not from a message."],
        attack=["Lookalike domain is registered", "Real portal page is copied", "Victim follows a link", "Form sends the password elsewhere", "Criminal signs in to the real portal"],
        defend=["Link structure is read", "Name compared with protected sites", "Age, reputation and certificate added", "Gateway shows a block page", "Domain added to the blocklist"],
        controls=[("Protective DNS or web gateway", 0.45), ("Phishing-resistant MFA", 0.5), ("Browser isolation", 0.3), ("Lookalike domain monitoring", 0.2)],
        fields=[ID, ("url", "text", "", "The address to check. It is never opened."), ("domain_age_days", "num", float("nan"), "Days since the domain was registered. Leave blank when unknown and a neutral value is used."), ("domain_reputation", "num", 50, "Trust rating from a threat feed, 0 is worst and 100 is best."), ("redirect_count", "num", 0, "How many times the browser is passed to another address."), ("final_url", "text", "", "Address where the visitor ends up."), ("certificate_type", "choice", "Domain validated", "How the site certificate was issued.", ["Organization validated", "Domain validated", "Expired", "Self signed", "None"]), ("certificate_age_days", "num", 30, "Days since the certificate was issued. Under 14 days adds risk."), ("has_login_form", "choice", "No", "Whether the page asks for a sign in.", YN), ("form_posts_offsite", "choice", "No", "Whether the form sends data to a different domain.", YN), ("asks_for_government_id", "choice", "No", "Whether the page asks for government credentials.", YN), TRUTH],
        derived=[("url_points", "Sum of structure checks, limited to 100: numeric address 35, hidden host 25, encoded characters 25, shortener 20, no encryption 15, abused ending 15, and 10 each for hyphens, mixed digits, long name, deep subdomains, unusual port and heavy encoding, plus 8 per bait word up to 24."), ("lookalike_similarity", "Closeness to the nearest protected name, 0 to 1, after changing 0 to o, 1 to l, 3 to e and 5 to s.")],
        factors=[
            ("URL structure", 20, web_structure, "url_points / 60, limited to 1", "People do not read long addresses", "Check links by machine before the click"),
            ("Domain age", 15, web_age, "1 - domain_age_days / 365, not below 0; 0.5 if unknown", "Criminals use fresh domains", "Block or isolate domains under 30 days old"),
            ("Lookalike name", 20, web_lookalike, "(lookalike_similarity - 0.65) / 0.25, limited to 0 to 1; exact protected names score 0", "One changed character fools the eye", "Monitor and take down lookalike names"),
            ("Redirect behavior", 10, web_redirect, "0.6 x redirect_count / 4 + 0.4 if it ends on another domain", "Redirects hide the real destination", "Follow redirects in a sandbox and judge the final site"),
            ("Domain reputation", 10, reputation, "(100 - domain_reputation) / 100", "Allow lists go out of date", "Refresh threat feeds often"),
            ("Certificate information", 10, web_cert, "organization 0, domain 0.4, expired 0.9, self signed or none 1, plus 0.3 if issued under 14 days ago", "The padlock is mistaken for proof of honesty", "Teach that a padlock is not identity"),
            ("Page behavior", 15, web_behavior, "0.2 login form + 0.4 data sent off site + 0.4 asks for government credentials", "A copied form captures credentials", "Passkeys will not respond to the wrong site"),
        ],
        actions=["Allow and log", "Open in an isolated browser", "Block access and investigate", "Block access for everyone and reset any exposed credentials"],
        cols=["url", "domain_age_days", "lookalike_similarity", "final_url"], text=[],
    ),
    "voice": dict(
        nav="Deepfake and Impersonation Defense", tab="3 Voice", title="Deepfake voice and executive impersonation defense", gen=gen_voice, n=36, prep=None, gate=voice_gate,
        what="This use case combines voice authenticity readings with the behavior of the call: what is requested, how large it is, when it arrives and how hard the caller pushes. A policy gate then holds every sensitive request until someone verifies it through a separate channel.",
        why="A short public recording can be enough to imitate a leader. Voice checks alone make mistakes in both directions, so an organization that acts on a familiar voice can lose funds or data in one call.",
        example="A supposed agency director asks for an urgent wire transfer by phone. The score is critical, and the transfer is held until a call back to the directory number and a second approver confirm it.",
        protect=["Call back on the number in the directory, never the number that called.", "Require two approvers for payments, credential resets and data exports.", "Agree on a private verification phrase for leaders and change it regularly.", "Make it policy that no leader will object to being verified.", "Limit public recordings of leaders where practical."],
        attack=["Public recording is copied", "AI clones the voice", "Caller claims to be the director", "Secrecy and urgency block questions", "Funds are wired and cannot be recalled"],
        defend=["Voice and liveness checked", "Request compared with normal", "Sensitive action is held", "Call back to the directory number", "Second approver releases or rejects"],
        controls=[("Mandatory call back", 0.6), ("Two person approval", 0.5), ("Voice liveness check", 0.25), ("Executive verification phrase", 0.3)],
        fields=[ID, ("claimed_role", "text", "", "Who the caller says they are."), ("voice_similarity", "num", 0.5, "Match with the enrolled voice, 0 to 1, supplied by a voice security product."), ("synthetic_artifact_score", "num", 0.5, "Signs of generated audio, 0 to 1, supplied by a voice security product."), ("liveness_check", "choice", "Not run", "Result of a challenge that a recording or model finds hard to answer.", ["Passed", "Not run", "Failed"]), ("request_type", "choice", "General question", "What the caller wants done.", ["Meeting change", "General question", "Data export", "Credential reset", "Vendor payment", "Wire transfer"]), ("amount_usd", "num", 0, "Money requested, in US dollars."), ("usual_amount_usd", "num", 10000, "Normal request size for this role, in US dollars."), ("urgency_level", "num", 0, "How hard the caller pushed, 0 to 10, judged by the person who took the call."), ("secrecy_requested", "choice", "No", "Whether the caller asked to keep it quiet.", YN), ("out_of_hours", "choice", "No", "Whether the call came outside working hours.", YN), ("caller_number_matches", "choice", "No", "Whether the number matches the directory. A match can be faked.", YN), ("callback_verified", "choice", "No", "Whether staff confirmed the request on the directory number.", YN), TRUTH],
        derived=[],
        factors=[
            ("Voice authenticity", 25, voice_auth, "0.5 x (0.85 - voice_similarity) / 0.35, limited to 0 to 1, + 0.5 x synthetic_artifact_score", "A familiar voice is treated as proof", "Treat voice as a hint, never as identity"),
            ("Liveness", 15, voice_live, "passed 0, not run 0.5, failed 1", "Generated audio can answer simple greetings", "Ask an unexpected question or use a live challenge"),
            ("Sensitive request", 20, voice_request, "meeting 0, question 0.1, data export 0.8, credential reset 0.8, vendor payment 0.9, wire 1", "One call can trigger a costly action", "Hold sensitive actions until verified"),
            ("Behavioral anomaly", 15, voice_behavior, "0.4 if out of hours + 0.6 x (amount / usual amount - 1) / 4, limited to 0 to 1", "Unusual size or timing is not checked", "Set limits by role and time"),
            ("Urgency and secrecy", 15, voice_pressure, "0.6 x urgency_level / 10 + 0.4 if secrecy was requested", "Fear of the boss overrides process", "Back staff who stop to verify"),
            ("Channel mismatch", 10, voice_channel, "1 if the number does not match, otherwise 0", "Caller identity can be spoofed", "Call back instead of trusting the display"),
        ],
        actions=["Proceed and log", "Proceed only after a call back", "Hold and verify with two people", "Reject, preserve the recording and alert security"],
        cols=["claimed_role", "request_type", "amount_usd", "callback_verified"], text=[],
    ),
    "sms": dict(
        nav="SMS and QR Phishing Detection", tab="4 SMS and QR", title="SMS, QR code and mobile phishing", gen=gen_sms, n=40, prep=prep_sms,
        what="This use case checks text messages, chat messages and QR codes. It resolves what the link really points to, looks for mobile sign in or app install requests, and weighs message pressure and sender history.",
        why="Phones sit outside many office defenses, small screens hide the full address, and a QR code cannot be read by eye. Personal phones often hold work email, so one scan can reach the whole organization.",
        example="A fake delivery notice sends an employee through a shortened link to a fraudulent sign in page. The system exposes the real destination and recommends blocking it.",
        protect=["Use mobile threat defense and protective DNS on phones that reach work data.", "Preview the full address of every QR code before opening it.", "Inspect posters, meters and badges for stickers placed over real codes.", "Install apps only from the managed store.", "Report suspicious texts, then delete them without replying."],
        attack=["Text or QR code reaches a phone", "Short link hides the address", "Small screen hides the warning", "Fake mobile sign in opens", "Work account is taken over"],
        defend=["Link or QR code is decoded", "Real destination is revealed", "Page intent and age are scored", "Mobile gateway blocks the page", "Staff are warned of the lure"],
        controls=[("Mobile threat defense", 0.4), ("Phishing-resistant MFA", 0.5), ("Managed app store only", 0.2), ("QR code preview policy", 0.25)],
        fields=[ID, ("channel", "choice", "SMS", "How the message arrived.", ["SMS", "QR code", "Chat app"]), ("sender_id", "text", "", "Number or short name shown as the sender."), ("known_sender", "choice", "No", "Whether the sender is in the contact directory.", YN), ("message", "long", "", "Text of the message or the words beside the QR code."), ("link", "text", "", "Link as shown, or the address stored in the QR code."), ("expanded_url", "text", "", "Real destination after a sandbox follows the link. Leave blank if unknown."), ("physical_location", "text", "None", "Where a QR code was found."), ("domain_age_days", "num", float("nan"), "Days since the destination domain was registered."), ("opens_login_page", "choice", "No", "Whether the destination asks for a sign in.", YN), ("asks_app_install", "choice", "No", "Whether the message pushes an app install.", YN), TRUTH],
        derived=[("url_points", "Structure points for the real destination, using the checks from use case 2.")],
        factors=[
            ("Destination structure", 25, sms_destination, "url_points of the real destination / 60, limited to 1", "Phones hide most of the address", "Check the address by machine"),
            ("Hidden destination", 15, sms_hidden, "0.5 if a shortener is used + 0.5 if the real domain differs", "Short links and QR codes conceal the target", "Expand and preview before opening"),
            ("Domain age", 15, web_age, "1 - domain_age_days / 365, not below 0; 0.5 if unknown", "Fresh domains serve short campaigns", "Block new domains on mobile"),
            ("Mobile login or install", 20, sms_login, "0.7 if it opens a login page + 0.5 if it asks for an install, limited to 1", "A phone login can expose work accounts", "Use passkeys and a managed app store"),
            ("Message pressure", 15, sms_pressure, "number of pressure phrases / 2, limited to 1", "Small fees and deadlines feel harmless", "Check in the official app instead"),
            ("Unknown sender", 10, sms_sender, "1 if the sender is unknown, otherwise 0", "Sender names in texts are easy to fake", "Filter unknown senders"),
        ],
        actions=["Allow and log", "Warn the user and preview the address", "Block the destination and notify the user", "Block the destination, warn all staff and check for sign ins"],
        cols=["channel", "message", "link", "expanded_url"], text=["message"],
    ),
    "identity": dict(
        nav="Identity Compromise Detection", tab="5 Identity", title="Compromised account and identity detection", gen=gen_identity, n=40, prep=prep_identity,
        what="This use case looks for accounts that behave unlike their owner. It measures travel speed between sign ins and checks the device, sign in method, failed attempts, data access, sending volume and new mailbox rules.",
        why="Once a criminal holds a real account, messages come from a trusted colleague and pass every sender check. The account becomes the launch point for internal phishing, data theft and payment fraud.",
        example="An employee's legitimate email account is taken over and used to send phishing to colleagues. The system sees a new device, impossible travel and a jump in sending volume.",
        protect=["Require phishing-resistant sign in and remove weaker fallback methods.", "Use conditional access that checks device, location and sign in risk.", "End all sessions as well as resetting the password after a takeover.", "Alert on new forwarding rules and unusual consent grants.", "Give each account the least access it needs."],
        attack=["Password or session is stolen", "Criminal signs in from abroad", "Forwarding rule hides replies", "Colleagues receive phishing", "Data leaves through a trusted account"],
        defend=["Each sign in is compared with normal", "Impossible travel is measured", "Risky session is challenged", "Account suspended, sessions ended", "Sent messages are recalled"],
        controls=[("Phishing-resistant MFA", 0.55), ("Conditional access", 0.4), ("Least privilege", 0.2), ("Continuous monitoring", 0.3)],
        fields=[ID, ("user", "text", "", "Pseudonym of the account holder."), ("login_time", "text", "", "Date and time of this sign in."), ("previous_city", "text", "", "City of the last trusted sign in."), ("previous_lat", "num", 0, "Latitude of the last sign in."), ("previous_lon", "num", 0, "Longitude of the last sign in."), ("current_city", "text", "", "City of this sign in."), ("current_lat", "num", 0, "Latitude of this sign in."), ("current_lon", "num", 0, "Longitude of this sign in."), ("hours_since_previous", "num", 24, "Hours between the two sign ins."), ("device_known", "choice", "Yes", "Whether the device is registered to the user.", YN), ("mfa_method", "choice", "None", "Second step used at sign in.", ["FIDO2 key", "Passkey", "Authenticator app", "Push prompt", "SMS code", "None"]), ("failed_attempts", "num", 0, "Failed tries just before success."), ("download_mb", "num", 0, "Megabytes downloaded in the session."), ("usual_download_mb", "num", 100, "Normal megabytes for this user."), ("messages_sent", "num", 0, "Emails sent in the session."), ("usual_messages_sent", "num", 30, "Normal emails for this user."), ("new_forwarding_rule", "choice", "No", "Whether a new forwarding or hiding rule was created.", YN), TRUTH],
        derived=[("distance_km", "Great circle distance between the two sign ins, from the haversine formula with an earth radius of 6371 km."), ("speed_kmh", "distance_km / hours_since_previous. A passenger jet flies at roughly 900 km per hour.")],
        factors=[
            ("Impossible travel", 25, id_travel, "(speed_kmh - 500) / 400, limited to 0 to 1; 0 if under 100 km apart", "A valid password works from anywhere", "Block sign ins that no traveler could make"),
            ("Unfamiliar device", 15, id_device, "1 if the device is unknown, otherwise 0", "Unmanaged devices are accepted", "Require a compliant device"),
            ("Sign in strength", 10, id_mfa, "FIDO2 or passkey 0, authenticator 0.3, push 0.5, SMS 0.7, none 1", "Codes and prompts can be relayed", "Move to FIDO2 keys or passkeys"),
            ("Failed attempts", 10, id_failed, "failed_attempts / 8, limited to 1", "Guessing is not slowed down", "Throttle and alert on repeated failures"),
            ("Abnormal access", 15, id_access, "(download_mb / usual_download_mb - 1) / 9, limited to 0 to 1", "Large downloads go unnoticed", "Apply data loss limits by role"),
            ("Abnormal sending", 15, id_sending, "(messages_sent / usual_messages_sent - 1) / 9, limited to 0 to 1", "Internal mail is trusted without checks", "Scan internal mail and limit bulk sending"),
            ("New mailbox rule", 10, id_rule, "1 if a new rule was created, otherwise 0", "Rules hide the theft from the owner", "Block outside forwarding by default"),
        ],
        actions=["Allow and log", "Ask for a stronger sign in", "Suspend the session and investigate", "Suspend the account, end all sessions and reset credentials"],
        cols=["user", "previous_city", "current_city", "speed_kmh"], text=[],
    ),
    "graph": dict(
        nav="Graph-Based Campaign Intelligence", tab="6 Campaigns", title="AI phishing campaign correlation using graph analytics", gen=gen_graph, n=48, prep=prep_graph,
        what="This use case joins messages that share an IP address, domain, link host or attachment. Each shared item is a line in a graph, and messages that connect form a campaign. The items that hold a campaign together are the best ones to block.",
        why="AI lets one group send many messages that look unrelated because every text is different. Reviewed one at a time each may look minor. Seen together they reveal one organized attack and its whole target list.",
        example="Twenty apparently unrelated emails share three IP addresses, five domains and a few link hosts. The graph joins them into one campaign that can be contained in one step.",
        protect=["Store indicators from every incident and link them automatically.", "Block shared infrastructure rather than single messages.", "Exclude trusted infrastructure so that ordinary mail is not joined by mistake.", "Share indicators with partners and sector information groups.", "Search old mail each time a new indicator is confirmed."],
        attack=["One group rents servers", "AI writes many different texts", "Messages reach many departments", "Each report is handled alone", "The campaign keeps running"],
        defend=["Indicators are extracted", "Shared items link the messages", "Connected groups become campaigns", "Key infrastructure is blocked", "All related mail is contained"],
        controls=[("Automatic indicator linking", 0.35), ("Infrastructure blocking", 0.45), ("Retrospective mail search", 0.3), ("Indicator sharing", 0.15)],
        fields=[ID, ("received", "text", "", "Date and time the message arrived."), ("sender_address", "text", "", "Address that sent the message."), ("sender_domain", "text", "", "Domain used to join messages."), ("source_ip", "text", "", "Address of the sending server."), ("url_host", "text", "", "Host name of the link, blank if there is none."), ("attachment_hash", "text", "", "Fingerprint of the attachment, blank if there is none."), ("recipient", "text", "", "Person who received the message."), ("trusted_sender", "choice", "No", "Yes removes the message from linking, so shared office servers do not create false campaigns.", YN), TRUTH],
        derived=[("shared_source_ip", "Untrusted messages that use the same IP address, including this one."), ("shared_sender_domain", "Untrusted messages from the same domain."), ("shared_url_host", "Untrusted messages that link to the same host."), ("shared_attachment_hash", "Untrusted messages with the same attachment."), ("campaign", "Name of the connected group, given when it holds three or more messages."), ("campaign_size", "Messages in the connected group."), ("campaign_recipients", "Different people targeted by the group.")],
        factors=[
            ("Shared IP address", 25, share("shared_source_ip", "IP address"), "(shared_source_ip - 1) / 4, limited to 0 to 1", "Messages are judged one at a time", "Link messages by sending server"),
            ("Shared domain", 20, share("shared_sender_domain", "domain"), "(shared_sender_domain - 1) / 4, limited to 0 to 1", "Domains are reused across targets", "Block the domain everywhere"),
            ("Shared URL host", 20, share("shared_url_host", "link host"), "(shared_url_host - 1) / 4, limited to 0 to 1", "Different texts lead to one page", "Block the host at the web gateway"),
            ("Shared attachment", 15, share("shared_attachment_hash", "attachment"), "(shared_attachment_hash - 1) / 4, limited to 0 to 1", "The same file is sent under many names", "Block by fingerprint"),
            ("Campaign size", 15, graph_size, "(campaign_size - 1) / 9, limited to 0 to 1", "Scale is not visible", "Raise one incident for the whole group"),
            ("Recipient spread", 5, graph_spread, "(campaign_recipients - 1) / 9, limited to 0 to 1", "Other targets are not warned", "Warn everyone who was targeted"),
        ],
        actions=["Log the indicators", "Watch for more linked messages", "Open a campaign incident and block shared items", "Contain the whole campaign and warn all recipients"],
        cols=["sender_domain", "source_ip", "url_host", "campaign"], text=[],
    ),
    "incident": dict(
        nav="Automated Incident Response", tab="7 Response", title="Automated phishing incident response", gen=gen_incident, n=24, prep=None,
        what="This use case ranks confirmed and suspected incidents, proposes a playbook and walks through it: quarantine, link blocking, account suspension, session ending, credential reset and notification. Steps that affect people wait for approval, and every step is recorded.",
        why="Most harm happens in the first minutes, while a message sits unread in many inboxes. Working by hand across several consoles is slow and steps get missed, which leaves copies of the message and stolen sessions in place.",
        example="Once a malicious campaign is confirmed, the platform finds related messages across the organization and contains them together, with an approver releasing the account actions.",
        protect=["Agree on playbooks before an incident and rehearse them.", "Automate reversible steps such as quarantine, and require approval for account actions.", "End sessions and tokens along with the password reset.", "Keep an audit trail that cannot be quietly altered.", "Review each incident and tune the detection weights."],
        attack=["Message reaches hundreds of inboxes", "First users click within minutes", "Analyst works through many consoles", "Copies and sessions are missed", "The attacker returns"],
        defend=["Incident is ranked by risk", "Related messages are found", "Quarantine and blocking start at once", "Approver releases account actions", "Audit trail and lessons recorded"],
        controls=[("Automated quarantine", 0.45), ("Automatic URL blocking", 0.35), ("Session and credential reset", 0.4), ("Rehearsed playbooks", 0.2)],
        fields=[ID, ("incident_type", "text", "", "Short description of the attack."), ("related_campaign", "text", "None", "Campaign from use case 6 that this incident belongs to."), ("detection_confidence", "num", 50, "How sure the detection is, 0 to 100."), ("messages_delivered", "num", 1, "Copies that reached inboxes."), ("users_clicked", "num", 0, "People who opened the link."), ("credentials_submitted", "num", 0, "People who typed a password."), ("privileged_account_involved", "choice", "No", "Whether an administrator or finance approver is affected.", YN), ("asset_criticality", "num", 3, "Importance of the affected system, 1 to 5."), ("minutes_to_detect", "num", 60, "Minutes from delivery to detection."), ("status", "choice", "Open", "Current stage of the incident.", ["Open", "Investigating", "Contained"])],
        derived=[],
        factors=[
            ("Detection confidence", 25, ir_conf, "detection_confidence / 100", "Teams wait for certainty", "Act early with reversible steps"),
            ("Message spread", 20, ir_spread, "log10(messages_delivered) / 3, limited to 1", "Copies remain in other inboxes", "Search and quarantine every copy"),
            ("User clicks", 15, ir_click, "(users_clicked / messages_delivered) / 0.2, limited to 1", "Clicks are discovered late", "Block the link and list who opened it"),
            ("Credentials submitted", 20, ir_creds, "credentials_submitted / 3, limited to 1", "Stolen sessions stay active", "End sessions and reset credentials"),
            ("Privileged account", 10, ir_priv, "1 if a privileged account is involved, otherwise 0", "One account can open many systems", "Separate and protect admin accounts"),
            ("Asset criticality", 10, ir_crit, "(asset_criticality - 1) / 4", "All incidents are treated the same", "Rank by business impact"),
        ],
        actions=["Monitor and log", "Quarantine and review", "Run containment with approval", "Run full containment and notify leadership"],
        cols=["incident_type", "messages_delivered", "users_clicked", "credentials_submitted"], text=[],
    ),
    "aware": dict(
        nav="Employee Awareness Simulation", tab="8 Awareness", title="Adaptive employee phishing awareness", gen=gen_aware, n=40, prep=prep_aware,
        what="This use case turns safe simulation results into a personal training plan. It measures clicks, data entry, reporting, repeated mistakes on one lure, time since training and the access each person holds.",
        why="The same yearly course for everyone misses the people and lures that need attention. A quick report from one alert employee can protect everyone else, so reporting matters as much as not clicking.",
        example="Employees who repeatedly fall for false document-sharing notices receive a short lesson on exactly that lure, followed by a new simulation.",
        protect=["Run regular, safe simulations and give friendly feedback at once.", "Match training to the lure each person misses.", "Reward reporting and never shame people.", "Use pseudonyms in reports and limit who can see individual results.", "Give extra protection, not only extra training, to people with sensitive access."],
        attack=["Same course for everyone", "Weak spots stay unknown", "Criminal uses the lure that works", "Employee clicks and says nothing", "Attack spreads before anyone knows"],
        defend=["Safe simulations are sent", "Weakest lure is identified", "Short targeted lesson assigned", "Reporting is practiced", "Next simulation checks progress"],
        controls=[("Targeted training", 0.3), ("One step report button", 0.25), ("Phishing-resistant MFA", 0.5), ("Least privilege", 0.2)],
        fields=[ID, ("department", "text", "", "Department of the employee."), ("simulations_sent", "num", 1, "Safe test messages sent."), ("clicks_document_share", "num", 0, "Clicks on false document-sharing notices."), ("clicks_payroll", "num", 0, "Clicks on false payroll notices."), ("clicks_delivery", "num", 0, "Clicks on false delivery notices."), ("clicks_sign_in_prompt", "num", 0, "Clicks on false sign in prompts."), ("credentials_submitted", "num", 0, "Times data was typed into the safe test page. What was typed is never stored."), ("reported", "num", 0, "Simulations the employee reported."), ("days_since_training", "num", 365, "Days since the last lesson."), ("access_level", "choice", "Standard", "How sensitive the employee's access is.", ["Standard", "Sensitive", "Privileged"])],
        derived=[("click_rate", "All clicks / simulations_sent."), ("submission_rate", "credentials_submitted / simulations_sent."), ("report_rate", "reported / simulations_sent."), ("weakest_lure", "Lure with the most clicks."), ("recommended_training", "Lesson matched to the weakest lure.")],
        factors=[
            ("Click rate", 30, aw_click, "click_rate / 0.5, limited to 1", "Habitual clicking", "Give short practice with quick feedback"),
            ("Data entry rate", 25, aw_submit, "submission_rate / 0.3, limited to 1", "Passwords are typed into any page", "Replace passwords with passkeys"),
            ("Low reporting", 15, aw_report, "1 - report_rate", "Security hears about attacks late", "Add a report button and thank reporters"),
            ("Repeat mistakes on one lure", 10, aw_repeat, "(most clicks on one lure - 1) / 3, limited to 0 to 1", "Generic training misses the weak spot", "Assign the lesson for that lure"),
            ("Training age", 10, aw_age, "days_since_training / 365, limited to 1", "Skills fade", "Send short refreshers each quarter"),
            ("Access exposure", 10, aw_access, "standard 0.2, sensitive 0.6, privileged 1", "A mistake here costs more", "Add stronger controls for key roles"),
        ],
        actions=["Annual refresher", "Short lesson on the weakest lure", "Targeted lesson and a new simulation in 30 days", "Personal coaching, stronger sign in and an access review"],
        cols=["department", "click_rate", "report_rate", "recommended_training"], text=[],
    ),
    "bec": dict(
        nav="Invoice and Payment Fraud Detection", tab="9 Payments", title="Business email compromise and invoice fraud", gen=gen_bec, n=40, prep=prep_bec, gate=bec_gate,
        what="This use case compares each payment request with the vendor file: bank account, sender domain and usual amount. It also weighs pressure, executive claims, sender authentication and whether anyone called the vendor. Any bank change without a call back is held.",
        why="These messages often carry no link and no malware, so ordinary filters see nothing wrong. Funds may be moved on quickly, and recovery becomes less likely with each hour that passes.",
        example="A fraudulent message asks to change a contractor's bank account. The system finds a lookalike sender, a new account and a larger amount than usual, then holds the payment.",
        protect=["Call the vendor on the number already on file for every bank change.", "Separate the person who edits vendor records from the person who pays.", "Set a waiting period before the first payment to a new account.", "Enforce DMARC and flag lookalike vendor domains.", "If money has gone, contact the bank and law enforcement at once."],
        attack=["Vendor mailbox or name is copied", "New bank details are sent", "Clerk updates the vendor file", "Invoice is paid to the criminal", "Real vendor asks for payment"],
        defend=["Request compared with vendor file", "Bank change triggers a hold", "Vendor called on known number", "Second person approves", "Payment released or fraud reported"],
        controls=[("Call back on every bank change", 0.6), ("Separation of duties", 0.4), ("Payment waiting period", 0.3), ("Email authentication enforced", 0.25)],
        fields=[ID, ("vendor", "text", "", "Vendor name from the vendor file."), ("vendor_domain", "text", "", "Domain on record for the vendor."), ("sender_address", "text", "", "Address that sent the request."), ("message", "long", "", "Text of the request."), ("amount_usd", "num", 0, "Amount requested, in US dollars."), ("usual_amount_usd", "num", 10000, "Average past payment, in US dollars."), ("amount_std_usd", "num", 2000, "Standard deviation of past payments, in US dollars."), ("bank_last4_on_file", "text", "", "Last four digits on record. Full numbers should never be uploaded."), ("bank_last4_requested", "text", "", "Last four digits in the request."), ("bank_country_changed", "choice", "No", "Whether the new account is in another country.", YN), ("claims_executive", "choice", "No", "Whether the message cites a senior leader.", YN), ("dmarc", "choice", "Fail", "Whether the sender domain was authenticated.", ["Pass", "Fail"]), ("callback_verified", "choice", "No", "Whether the vendor confirmed by phone on the known number.", YN), TRUTH],
        derived=[("amount_z_score", "(amount_usd - usual_amount_usd) / amount_std_usd. Above 3 is rare in normal trade.")],
        factors=[
            ("Bank detail change", 25, bec_bank, "0.7 if the last four digits differ + 0.3 if the country changed", "Vendor records can be changed by email", "Verify every change by phone"),
            ("Vendor domain mismatch", 20, bec_domain, "1 if the sender domain differs from the vendor file, otherwise 0", "Lookalike names pass a quick glance", "Compare the domain by machine"),
            ("Amount anomaly", 15, bec_amount, "amount_z_score / 3, limited to 0 to 1", "Large requests are not compared with history", "Set limits for each vendor"),
            ("Urgency and secrecy", 10, bec_urgency, "number of pressure phrases / 2, limited to 1", "Pressure bypasses the process", "Make the waiting period fixed"),
            ("Executive impersonation", 10, bec_exec, "1 if a leader is cited, otherwise 0", "Staff hesitate to question leaders", "Verify leaders the same way as vendors"),
            ("Sender authentication", 10, bec_auth, "1 if DMARC did not pass, otherwise 0", "Forged mail is accepted", "Enforce DMARC"),
            ("Missing verification", 10, bec_verify, "1 if there is no call back, otherwise 0", "No independent check", "Record the call back before payment"),
        ],
        actions=["Pay under normal terms", "Review before payment", "Hold the payment and call the vendor", "Stop the payment, alert finance leadership and preserve evidence"],
        cols=["vendor", "amount_usd", "bank_last4_requested", "callback_verified"], text=["message"],
    ),
    "predict": dict(
        nav="Predictive Threat Intelligence", tab="10 Prediction", title="Predictive phishing threat intelligence", gen=gen_predict, n=24, prep=prep_predict,
        what="This use case follows weekly attempts for each department and attack type, projects the next week and combines the trend with exposure, current indicators and control coverage. The result is a ranked list of where to act first.",
        why="Security teams have limited time. Defending everything equally leaves the next target underprotected, while attackers shift quickly to the lure and department that respond best.",
        example="The platform sees a rise in executive impersonation attempts against Finance and moves verification controls and training there before losses occur.",
        protect=["Record every attempt, including blocked ones, with department and type.", "Review the ranked list each week and move resources to the top items.", "Close control gaps in the most exposed groups first.", "Add trusted threat feeds and sector alerts.", "Compare forecasts with what happened and adjust."],
        attack=["Criminals test many lures", "One department responds", "Volume rises quietly", "Defenders watch old reports", "The main wave succeeds"],
        defend=["Weekly attempts are counted", "Trend and exposure combined", "Next week is projected", "Controls move to the top risk", "Forecast checked against results"],
        controls=[("Weekly risk review", 0.25), ("Threat feed enrichment", 0.25), ("Control gap closure", 0.4), ("Targeted warnings", 0.2)],
        fields=[ID, ("department", "text", "", "Department that was targeted."), ("attack_type", "text", "", "Kind of phishing."), *[(w, "num", 0, f"Attempts counted in week {i + 1}" + (", the oldest week." if i == 0 else ", the latest week." if i == 11 else ".")) for i, w in enumerate(WEEKS)], ("exposure_score", "num", 50, "How visible and attractive the department is, 0 to 100."), ("matched_indicators", "num", 0, "Current threat feed indicators seen in this group."), ("control_coverage", "num", 50, "Share of recommended controls in place, 0 to 100.")],
        derived=[("growth_rate", "(average of weeks 9 to 12 - average of weeks 5 to 8) / average of weeks 5 to 8, using at least 1 as the divisor."), ("forecast_next_week", "Straight line fitted by least squares to weeks 5 to 12 and extended by one week, not below 0.")],
        factors=[
            ("Trend growth", 30, pr_growth, "growth_rate, limited to 0 to 1", "Rising activity goes unnoticed", "Alert on growth, not only on volume"),
            ("Forecast volume", 20, pr_volume, "forecast_next_week / 20, limited to 1", "Resources follow last month", "Staff for the projected week"),
            ("Organizational exposure", 20, pr_exposure, "exposure_score / 100", "Public roles are easy to target", "Reduce public detail for key roles"),
            ("Current indicators", 15, pr_ioc, "matched_indicators / 10, limited to 1", "Feeds are not matched to departments", "Enrich alerts with feed data"),
            ("Control gap", 15, pr_gap, "1 - control_coverage / 100", "Exposed groups lack protection", "Close gaps by rank"),
        ],
        actions=["Continue normal monitoring", "Review weekly", "Add targeted controls and a staff warning", "Act this week: controls, training and leadership notice"],
        cols=["department", "attack_type", "growth_rate", "forecast_next_week"], text=[],
    ),
}
KEYS = list(USECASES)
PAGES = {"dash": ("Executive Security Dashboard", "Dashboard"), **{k: (v["nav"], v["tab"]) for k, v in USECASES.items()}, "config": ("Security Configuration and Reports", "Configuration")}
ROLES = {
    "Viewer": set(),
    "Analyst": {"content", "records", "demo", "upload", "export"},
    "Incident Responder": {"content", "records", "demo", "upload", "export", "respond", "audit"},
    "Administrator": {"content", "records", "demo", "upload", "export", "respond", "audit", "configure"},
}
PERMISSIONS = [
    ("content", "See message text, links and evidence"),
    ("demo", "Open the live demo for a record"),
    ("records", "See every record in full"),
    ("upload", "Upload, load and edit data"),
    ("export", "Prepare and download reports"),
    ("respond", "Release held requests and run playbooks"),
    ("audit", "Open configuration, reports and the audit trail"),
    ("configure", "Change weights, thresholds, domains and seed"),
]
USECASE_TABS = [("Explanation", None), ("Live demo", "demo"), ("Charts", None), ("All records", "records"), ("Fields and formulas", None), ("Reports", "export")]


def severity(score, limits):
    return SEVERITIES[sum(score >= t for t in limits)]


def normalize(df, spec):
    """Bring any table to the columns a use case expects. Returns the table and notes."""
    df = df.copy().reset_index(drop=True)
    df.columns = [re.sub(r"[^a-z0-9]+", "_", clean_text(c).lower()).strip("_") for c in df.columns]
    df = df.loc[:, ~df.columns.duplicated()]
    notes, out = [], pd.DataFrame(index=df.index)
    absent = [f[0] for f in spec["fields"] if f[0] not in df.columns and f[0] not in ("record_id", "synthetic_truth")]
    if absent:
        notes.append("Columns not found, so default values were used: " + ", ".join(absent) + ".")
    for name, kind, default, _, *_ in spec["fields"]:
        if name not in df.columns:
            if name == "synthetic_truth":
                continue
            out[name] = [f"ROW-{i + 1:03d}" for i in range(len(df))] if name == "record_id" else default
        elif kind == "num":
            values = pd.to_numeric(df[name].astype(str).str.replace(r"[,$%\s]", "", regex=True), errors="coerce").replace([np.inf, -np.inf], np.nan).astype(float)
            blank = df[name].map(clean_text).str.strip() == ""
            bad = int((values.isna() & ~blank).sum())
            if bad:
                notes.append(f"{name}: {bad} values were not numbers and were replaced.")
            out[name] = values.fillna(default)
        else:
            text = df[name].map(clean_text)
            if name.startswith("bank_last4"):
                text = text.str.replace(r"\.0$", "", regex=True).str[-4:]
            if kind == "choice":
                table = {str(o).lower(): o for o in _options(spec, name)}
                if set(table) >= {"yes", "no"}:
                    table.update({"true": "Yes", "1": "Yes", "1.0": "Yes", "y": "Yes", "false": "No", "0": "No", "0.0": "No", "n": "No"})
                text = text.map(lambda v: table.get(v.strip().lower(), v))
                text = text.where(text.str.strip() != "", default)
            out[name] = text
    extra = [c for c in df.columns if c not in out.columns]
    if extra:
        notes.append("Columns not used by this use case: " + ", ".join(extra[:12]) + ".")
    return out, notes


def _options(spec, name):
    return next((f[4] for f in spec["fields"] if f[0] == name and len(f) > 4), [])


@st.cache_data(show_spinner=False, max_entries=60)
def score_table(key, df, weights, limits, protected):
    """Add risk score, severity, action and factor points to every record."""
    spec, ctx = USECASES[key], {"protected": list(protected)}
    df = df.copy().reset_index(drop=True)
    if spec["prep"]:
        df = spec["prep"](df, ctx)
    signals, evidence = [], []
    for _, r in df.iterrows():
        pairs = [f[2](r, ctx) for f in spec["factors"]]
        signals.append([float(p[0]) for p in pairs])
        evidence.append([p[1] for p in pairs])
    share_of = np.array(weights, dtype=float)
    share_of = share_of / share_of.sum() * 100
    signals = np.array(signals).reshape(len(df), len(share_of))
    points = signals * share_of
    df["risk_score"] = np.round(points.sum(axis=1) + 1e-9, 1)
    df["severity"] = [severity(s, limits) for s in df["risk_score"]]
    df["recommended_action"] = [spec["actions"][SEVERITIES.index(s)] for s in df["severity"]]
    if spec.get("gate"):
        df["policy_gate"] = ["Hold" if spec["gate"](r)[0] else "Clear" for _, r in df.iterrows()]
    return df, signals, points, evidence


@st.cache_data(show_spinner=False)
def synthetic(key, seed):
    return USECASES[key]["gen"](USECASES[key]["n"], seed)


@st.cache_resource(show_spinner=False)
def email_forest(seed, protected):
    """Train a random forest on separate synthetic emails and test it on held out ones."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import precision_score, recall_score
    from sklearn.model_selection import train_test_split
    raw = gen_email(700, seed + 1000)
    spec = USECASES["email"]
    _, x, _, _ = score_table("email", raw, tuple(f[1] for f in spec["factors"]), (30, 60, 85), protected)
    y = (raw["synthetic_truth"] == "Attack").astype(int)
    a, b, c, d = train_test_split(x, y, test_size=0.3, random_state=seed, stratify=y)
    model = RandomForestClassifier(n_estimators=120, max_depth=5, random_state=seed, n_jobs=1).fit(a, c)
    p = model.predict(b)
    return model, float(precision_score(d, p, zero_division=0)), float(recall_score(d, p, zero_division=0)), len(d)


def accuracy(df, limits):
    """Compare High and Critical results with the known answer when one is present."""
    if "synthetic_truth" not in df:
        return None
    known = df[df["synthetic_truth"].isin(["Attack", "Legitimate"])]
    if known.empty:
        return None
    flag, bad = known["risk_score"] >= limits[1], known["synthetic_truth"] == "Attack"
    tp, fp, fn, tn = int((flag & bad).sum()), int((flag & ~bad).sum()), int((~flag & bad).sum()), int((~flag & ~bad).sum())
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=tp / (tp + fp) if tp + fp else 0.0, recall=tp / (tp + fn) if tp + fn else 0.0)


def fig_png(fig):
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, facecolor="white")
    return buffer.getvalue()


@st.cache_data(show_spinner=False)
def concept_png(key):
    """Draw the attack path beside the protected path."""
    spec = USECASES[key]
    fig = Figure(figsize=(12, 5.0))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 42)
    ax.axis("off")
    lanes = [(24.5, "Without protection: how the attack succeeds", spec["attack"], "#fdeaea", "#dc3c3d"), (4.5, "With KNet AI PhishingShield: how the attack is stopped", spec["defend"], "#e8f1fd", "#1757ac")]
    for y, title, steps, fill, edge in lanes:
        ax.text(2, y + 13.2, title, fontsize=14, fontweight="bold", color=edge, va="center")
        for i, step in enumerate(steps):
            x = 2 + i * 19.6
            ax.add_patch(FancyBboxPatch((x, y), 15.6, 10.5, boxstyle="round,pad=0.3,rounding_size=0.8", facecolor=fill, edgecolor=edge, linewidth=1.6))
            ax.text(x + 7.8, y + 8.8, f"Step {i + 1}", fontsize=10, color=edge, ha="center", va="center", fontweight="bold")
            ax.text(x + 7.8, y + 4.2, textwrap.fill(step, 19), fontsize=11.5, color="#191919", ha="center", va="center")
            if i < len(steps) - 1:
                ax.annotate("", xy=(x + 19.0, y + 5.2), xytext=(x + 16.3, y + 5.2), arrowprops=dict(arrowstyle="-|>", color=edge, lw=2))
    return fig_png(fig)


@st.cache_data(show_spinner=False)
def flow_png(key, weights):
    """Draw how signals become a score and an action."""
    spec = USECASES[key]
    total = sum(weights)
    names = [f[0] for f in spec["factors"]]
    n = len(names)
    fig = Figure(figsize=(12, 0.62 * n + 1.2))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, n + 1.2)
    ax.axis("off")
    mid = n / 2

    def box(x, y, w, h, text, fill="#e8f1fd", edge="#1757ac", size=11.5, bold=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1,rounding_size=0.25", facecolor=fill, edgecolor=edge, linewidth=1.4))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color="#191919", fontweight="bold" if bold else "normal")

    ax.text(1, n + 0.75, "How the score is built", fontsize=14, fontweight="bold", color="#1757ac", va="center")
    box(1, mid - 0.7, 13, 1.4, "Record\nfields", bold=True)
    for i, (name, w) in enumerate(zip(names, weights)):
        y = n - 1 - i + 0.2
        box(21, y, 33, 0.62, f"{name}: weight {w / total * 100:.0f}")
        ax.annotate("", xy=(20.6, y + 0.31), xytext=(14.6, mid), arrowprops=dict(arrowstyle="-|>", color="#8a8f98", lw=1))
        ax.annotate("", xy=(61.4, mid), xytext=(54.4, y + 0.31), arrowprops=dict(arrowstyle="-|>", color="#8a8f98", lw=1))
    box(62, mid - 0.9, 15, 1.8, "Risk score\n0 to 100", bold=True)
    ax.annotate("", xy=(83.4, mid), xytext=(77.6, mid), arrowprops=dict(arrowstyle="-|>", color="#1757ac", lw=2))
    for i, s in enumerate(SEVERITIES[::-1]):
        ax.add_patch(FancyBboxPatch((84, mid + 0.95 - i * 0.85), 14, 0.6, boxstyle="round,pad=0.1,rounding_size=0.2", facecolor=SEV_COLOR[s], edgecolor="none"))
        ax.text(91, mid + 1.25 - i * 0.85, s, ha="center", va="center", fontsize=11.5, color=SEV_INK[s], fontweight="bold")
    return fig_png(fig)


def factor_png(spec, points, weights, title):
    names = [f[0] for f in spec["factors"]][::-1]
    fig = Figure(figsize=(9, 0.48 * len(names) + 1.1), layout="constrained")
    ax = fig.subplots()
    ax.barh(names, list(weights)[::-1], color="#e7e7e7", height=0.55, label="Maximum")
    ax.barh(names, list(points)[::-1], color=SERIES_BLUE, height=0.55, label="Scored")
    for i, (p, w) in enumerate(zip(list(points)[::-1], list(weights)[::-1])):
        ax.text(w + 0.4, i, f"{p:.1f} of {w:.0f}", va="center", fontsize=9.5, color="#444444")
    ax.set_xlim(0, max(weights) * 1.22)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    ax.set_xlabel("Points", color="#666666")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(left=False, colors="#444444")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    return fig_png(fig)


def severity_png(counts, title):
    fig = Figure(figsize=(9, 2.5), layout="constrained")
    ax = fig.subplots()
    names = SEVERITIES[::-1]
    values = [int(counts.get(s, 0)) for s in names]
    ax.barh(names, values, color=[SEV_COLOR[s] for s in names], height=0.6)
    for i, v in enumerate(values):
        ax.text(v + max(values + [1]) * 0.012, i, str(v), va="center", fontsize=10, color="#444444")
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    ax.set_xlabel("Records", color="#666666")
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(left=False, colors="#444444")
    return fig_png(fig)


def show_value(value, limit=None):
    if isinstance(value, (float, np.floating)):
        if math.isnan(value):
            return "Not available"
        text = f"{value:,.2f}".rstrip("0").rstrip(".")
    elif isinstance(value, (int, np.integer)):
        text = f"{value:,}"
    else:
        text = defang(value) or "None"
    return text if limit is None or len(text) <= limit else text[: limit - 3] + "..."


def pretty(name):
    fixed = {"url": "URL", "spf": "SPF", "dkim": "DKIM", "dmarc": "DMARC", "usd": "USD", "ai": "AI", "mfa": "MFA", "ip": "IP", "mb": "MB", "kmh": "km per hour", "km": "km", "id": "ID"}
    words = [fixed.get(w, w) for w in str(name).split("_")]
    text = " ".join(words)
    return text[:1].upper() + text[1:]


def usecase_blocks(key, df, points, evidence, index, weights, limits, source, everyone=True):
    """Describe a report once; every file format is made from this list."""
    spec, r = USECASES[key], df.iloc[index]
    total = sum(weights)
    share_of = [w / total * 100 for w in weights]
    counts = df["severity"].value_counts()
    urgent = int(counts.get("High", 0) + counts.get("Critical", 0))
    blocks = [
        ("h1", spec["title"]),
        ("h2", "Executive summary"),
        ("p", f"{len(df)} records were scored from {source}. {urgent} are High or Critical. The average score is {df['risk_score'].mean():.1f} out of 100 and the highest is {df['risk_score'].max():.1f}."),
        ("p", f"Record {clean_text(r['record_id'])} scored {r['risk_score']:.1f}, which is {r['severity']}. Recommended action: {r['recommended_action']}."),
        ("h2", "What this use case does"), ("p", spec["what"]),
        ("h2", "Why it is important to protect"), ("p", spec["why"]),
        ("p", "Example: " + spec["example"]),
        ("h2", "How to protect it"), ("list", spec["protect"]),
        ("h2", "Concept diagram"), ("img", concept_png(key), [f"Without protection, step {i}: {t}" for i, t in enumerate(spec["attack"], 1)] + [f"With protection, step {i}: {t}" for i, t in enumerate(spec["defend"], 1)]),
        ("h2", "How the score is calculated"),
        ("p", "Risk score = sum of (factor weight x factor signal). Every signal runs from 0 to 1 and the weights add up to 100."),
        ("p", f"Low is below {limits[0]}, Medium starts at {limits[0]}, High at {limits[1]} and Critical at {limits[2]}."),
        ("img", flow_png(key, tuple(weights))),
        ("table", ["Factor", "Weight", "Signal formula"], [[f[0], f"{w:.1f}", f[3]] for f, w in zip(spec["factors"], share_of)], [2, 0.7, 5]),
        ("h2", f"Selected record {clean_text(r['record_id'])}"),
        ("img", factor_png(spec, points[index], share_of, f"Points by factor, total {r['risk_score']:.1f}")),
        ("table", ["Factor", "Points", "Evidence", "Weakness", "Control that closes it"], [[f[0], f"{p:.1f} of {w:.0f}", defang(e), f[4], f[5]] for f, p, w, e in zip(spec["factors"], points[index], share_of, evidence[index])], [1.6, 0.9, 2.4, 2, 2]),
        ("table", ["Field", "Value"], [[pretty(c), show_value(r[c], 600)] for c in df.columns], [1.5, 4]),
    ]
    if spec.get("gate"):
        hold, text = spec["gate"](r)
        blocks.append(("p", "Policy gate: " + (text if hold else "Clear. No independent verification is outstanding.")))
    blocks += [("h2", "All records by severity"), ("img", severity_png(counts, "Records in each severity band"), [f"{s}: {int(counts.get(s, 0))} records" for s in SEVERITIES])]
    acc = accuracy(df, limits)
    if acc:
        blocks.append(("p", f"Against the known answers, High and Critical results caught {acc['tp']} attacks, missed {acc['fn']} and wrongly flagged {acc['fp']} legitimate records. Precision {acc['precision']:.0%}, recall {acc['recall']:.0%}. These figures describe this dataset only."))
    if everyone:
        view = df.sort_values("risk_score", ascending=False).head(200)
        blocks.append(("h2", "Record list, highest risk first"))
        if len(df) > len(view):
            blocks.append(("p", f"The top {len(view)} of {len(df)} records are listed. The CSV file holds all of them."))
        blocks.append(("table", ["Record", "Score", "Severity"] + [pretty(c) for c in spec["cols"]], [[clean_text(q["record_id"]), f"{q['risk_score']:.1f}", q["severity"]] + [show_value(q[c], 70) for c in spec["cols"]] for _, q in view.iterrows()], [1, 0.8, 0.9] + [1.6] * len(spec["cols"])))
    blocks += [("h2", "Field guide"), ("table", ["Field", "Meaning"], [[pretty(f[0]), f[3]] for f in spec["fields"]] + [[pretty(a), b] for a, b in spec["derived"]], [1.5, 4])]
    return blocks


NOTE = "Weights and thresholds are prototype values and are not validated probabilities. Calibrate them on your own approved data before use. AI written text alone never raises a score. Links are altered in this report so they cannot be opened by mistake."


def meta_lines(source, role):
    return [f"Data source: {source}", f"Prepared: {datetime.now().strftime('%B %d, %Y at %H:%M')}", f"Prepared under role: {role}"]


def report_fonts(blocks):
    """Use Helvetica when it can show every character, otherwise a wider font."""
    try:
        json.dumps([b[1:] for b in blocks if b[0] != "img"], ensure_ascii=False).encode("latin-1")
        return "Helvetica", "Helvetica-Bold"
    except UnicodeEncodeError:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        folder = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
        pdfmetrics.registerFont(TTFont("KNetSans", os.path.join(folder, "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("KNetSansBold", os.path.join(folder, "DejaVuSans-Bold.ttf")))
        return "KNetSans", "KNetSansBold"


def to_pdf(blocks, meta):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import CondPageBreak, HRFlowable, Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    plain, bold = report_fonts(blocks)
    blue, ink = colors.HexColor(BLUE), colors.HexColor("#191919")
    style = lambda size, lead, font=plain, color=ink, before=0, after=6, **k: ParagraphStyle(f"s{size}{font}{before}{after}{color}", fontName=font, fontSize=size, leading=lead, textColor=color, spaceBefore=before, spaceAfter=after, **k)
    big, by = style(24, 29, bold, blue, after=2), style(13, 17, bold, blue, after=8)
    h1, h2, body = style(17, 21, bold, blue, 6, 6), style(12.5, 16, bold, blue, 9, 4, keepWithNext=1), style(10, 14)
    cell, head = style(8.2, 10.5, after=0, wordWrap="LTR", splitLongWords=1), style(8.2, 10.5, bold, colors.white, after=0)
    safe = lambda t: html.escape(clean_text(t))
    width = letter[0] - 108
    story = [Paragraph(APP_NAME, big), Paragraph(APP_BYLINE, by), HRFlowable(width="100%", thickness=2, color=blue, spaceAfter=8)]
    story += [Paragraph(safe(m), style(9, 12, color=colors.HexColor("#555555"), after=1)) for m in meta]
    story += [Spacer(1, 4), Paragraph(NOTE, style(8.5, 11.5, color=colors.HexColor("#555555"), after=8))]
    first = True
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            if not first:
                story.append(PageBreak())
            first = False
            story.append(Paragraph(safe(b[1]), h1))
        elif kind == "h2":
            story += [CondPageBreak(90), Paragraph(safe(b[1]), h2)]
        elif kind == "p":
            story.append(Paragraph(safe(b[1]), body))
        elif kind == "list":
            story += [Paragraph(f"{i}. {safe(t)}", style(10, 14, after=3, leftIndent=16, firstLineIndent=-14)) for i, t in enumerate(b[1], 1)]
        elif kind == "img":
            w, h = ImageReader(io.BytesIO(b[1])).getSize()
            story += [Image(io.BytesIO(b[1]), width, width * h / w), Spacer(1, 6)]
        elif kind == "table":
            total = sum(b[3])
            t = Table([[Paragraph(safe(c), head) for c in b[1]]] + [[Paragraph(safe(c), cell) for c in row] for row in b[2]], colWidths=[width * x / total for x in b[3]], repeatRows=1, splitInRow=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), blue), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7fe")]), ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d6ea")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
            story += [t, Spacer(1, 8)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(54, 30, f"{APP_NAME}. {APP_BYLINE}")
        canvas.drawRightString(letter[0] - 54, 30, f"Page {doc.page}")
        canvas.restoreState()

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=50, bottomMargin=54, title=APP_NAME, author="Randy Singh, Kalsnet (KNet) Consulting").build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()


def to_docx(blocks, meta):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    doc = Document()
    blue = RGBColor.from_string(BLUE[1:])
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(0.8)
    sec.top_margin = sec.bottom_margin = Inches(0.8)
    doc.core_properties.title, doc.core_properties.author = APP_NAME, "Randy Singh, Kalsnet (KNet) Consulting"
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(11)
    for name, size in (("Heading 1", 18), ("Heading 2", 13)):
        s = doc.styles[name]
        s.font.name, s.font.size, s.font.bold, s.font.color.rgb = "Calibri", Pt(size), True, blue
        s.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
        for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            s.element.rPr.rFonts.attrib.pop(qn("w:" + a), None)

    def shade(cell, color):
        node = OxmlElement("w:shd")
        node.set(qn("w:val"), "clear")
        node.set(qn("w:fill"), color)
        cell._tc.get_or_add_tcPr().append(node)

    def line(text, size, bold=False, color=None):
        para = doc.add_paragraph()
        para.paragraph_format.space_after = Pt(2)
        run = para.add_run(clean_text(text))
        run.font.size, run.bold = Pt(size), bold
        if color is not None:
            run.font.color.rgb = color

    line(APP_NAME, 26, True, blue)
    line(APP_BYLINE, 14, True, blue)
    for m in meta:
        line(m, 9.5)
    line(NOTE, 9)
    first = True
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            if not first:
                doc.add_page_break()
            first = False
            doc.add_heading(clean_text(b[1]), 1)
        elif kind == "h2":
            doc.add_heading(clean_text(b[1]), 2)
        elif kind == "p":
            doc.add_paragraph(clean_text(b[1]))
        elif kind == "list":
            for i, t in enumerate(b[1], 1):
                para = doc.add_paragraph(f"{i}. {clean_text(t)}")
                para.paragraph_format.left_indent, para.paragraph_format.first_line_indent, para.paragraph_format.space_after = Inches(0.25), Inches(-0.2), Pt(3)
        elif kind == "img":
            doc.add_picture(io.BytesIO(b[1]), width=Inches(6.9))
        elif kind == "table":
            table = doc.add_table(rows=1, cols=len(b[1]))
            table.style, table.alignment, table.autofit = "Table Grid", WD_TABLE_ALIGNMENT.CENTER, False
            widths = [Inches(6.9 * x / sum(b[3])) for x in b[3]]
            mark = OxmlElement("w:tblHeader")
            mark.set(qn("w:val"), "true")
            table.rows[0]._tr.get_or_add_trPr().append(mark)
            for n, row in enumerate([b[1]] + b[2]):
                line_row = table.rows[0] if n == 0 else table.add_row()
                line_row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
                cells = line_row.cells
                for c, value, w in zip(cells, row, widths):
                    c.width = w
                    run = c.paragraphs[0].add_run(clean_text(value))
                    c.paragraphs[0].paragraph_format.space_before = c.paragraphs[0].paragraph_format.space_after = Pt(2)
                    run.font.size = Pt(8.5)
                    if n == 0:
                        run.bold, run.font.color.rgb = True, RGBColor(255, 255, 255)
                        shade(c, BLUE[1:])
                    elif n % 2 == 0:
                        shade(c, "F3F7FE")
            for column, w in zip(table.columns, widths):
                column.width = w
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
    sec.footer.paragraphs[0].text = f"{APP_NAME}. {APP_BYLINE}"
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def to_text(blocks, meta):
    lines = [APP_NAME.upper(), APP_BYLINE, "=" * 90, *meta, ""]
    wrap = lambda t, pad="": textwrap.wrap(clean_text(t), 90, initial_indent=pad, subsequent_indent=pad) or [""]
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            lines += ["", "=" * 90, clean_text(b[1]).upper(), "=" * 90]
        elif kind == "h2":
            lines += ["", clean_text(b[1]).upper(), "-" * 90]
        elif kind == "p":
            lines += wrap(b[1])
        elif kind == "list":
            for i, t in enumerate(b[1], 1):
                lines += textwrap.wrap(f"{i}. {clean_text(t)}", 90, subsequent_indent="   ")
        elif kind == "img" and len(b) > 2:
            for t in b[2]:
                lines += wrap(t)
        elif kind == "table":
            total = sum(b[3])
            room = 90 - 2 * (len(b[1]) - 1)
            sizes = [max(6, int(room * x / total)) for x in b[3]]
            for n, row in enumerate([b[1]] + b[2]):
                cells = [textwrap.wrap(clean_text(v), s) or [""] for v, s in zip(row, sizes)]
                for i in range(max(map(len, cells))):
                    lines.append("  ".join((c[i] if i < len(c) else "").ljust(s) for c, s in zip(cells, sizes)).rstrip())
                if n == 0:
                    lines.append("  ".join("-" * s for s in sizes))
            lines.append("")
    lines += ["", *wrap(NOTE)]
    return "\n".join(lines).encode("utf-8")


def to_csv(df):
    """Write a CSV whose text cells cannot run as spreadsheet formulas."""
    safe = df.copy()
    for c in safe.columns:
        if not pd.api.types.is_numeric_dtype(safe[c]):
            safe[c] = [("'" + t if t[:1] in ("=", "+", "-", "@", "\t", "\r") else t) for t in safe[c].map(clean_text)]
    return safe.to_csv(index=False).encode("utf-8-sig")


def with_points(key, df, points):
    out = df.copy()
    for i, f in enumerate(USECASES[key]["factors"]):
        out["points_" + re.sub(r"[^a-z0-9]+", "_", f[0].lower())] = np.round(points[:, i], 2)
    return out


def audit(event, detail):
    """Add an entry whose hash depends on the entry before it."""
    log = st.session_state.audit
    entry = dict(number=len(log) + 1, time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), role=st.session_state.get("role", "Administrator"), event=event, detail=clean_text(detail)[:300], previous_hash=log[-1]["hash"] if log else "start")
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:24]
    log.append(entry)


def audit_ok(log):
    previous = "start"
    for e in log:
        body = {k: v for k, v in e.items() if k != "hash"}
        if e["previous_hash"] != previous or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:24] != e["hash"]:
            return False
        previous = e["hash"]
    return True


def can(permission):
    return permission in ROLES[st.session_state.get("role", "Administrator")]


def export_panel(name, build, table, signature):
    """Offer the four report formats. Files are rebuilt when the selection changes."""
    if not can("export"):
        st.info("The Viewer role cannot export. Choose another role in the left panel.")
        return
    store = st.session_state.exports
    if st.button("Prepare report files", key=f"make_{name}", type="primary"):
        with st.spinner("Preparing PDF, Word, text and CSV files"):
            blocks, meta = build()
            store[name] = (signature, dict(pdf=to_pdf(blocks, meta), docx=to_docx(blocks, meta), txt=to_text(blocks, meta), csv=to_csv(table)))
        audit("Report prepared", name)
    ready = store.get(name)
    if not ready:
        st.caption("Press the button once, then download any of the four formats.")
        return
    if ready[0] != signature:
        st.warning("The data, record or settings changed after these files were made. Press the button again to refresh them.")
        return
    kinds = [("PDF", "pdf", "application/pdf"), ("Word", "docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"), ("Text", "txt", "text/plain"), ("CSV", "csv", "text/csv")]
    for col, (label, ext, mime) in zip(st.columns(4), kinds):
        col.download_button(f"Download {label}", ready[1][ext], file_name=f"KNet_{name}_report.{ext}", mime=mime, key=f"dl_{name}_{ext}", on_click=audit, args=("Report downloaded", f"{name} {label}"), width="stretch")


def html_table(headers, rows, widths=None):
    cols = "".join(f"<col style='width:{w}%'>" for w in widths) if widths else ""
    head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in row) + "</tr>" for row in rows)
    narrow = " style='min-width:0'" if len(headers) < 3 else ""
    st.html(f"<div class='knet-scroll'><table class='knet'{narrow}><colgroup>{cols}</colgroup><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>")


def mark_phrases(text):
    """Highlight risky phrases in untrusted text after making it harmless."""
    safe = html.escape(defang(text))
    phrases = sorted(set(CREDENTIAL_PHRASES + URGENCY_PHRASES + MONEY_PHRASES + ["confidential", "do not call", "fee", "locked", "unpaid"]), key=len, reverse=True)
    return re.sub(r"\b(" + "|".join(map(re.escape, phrases)) + r")\b", r"<mark>\1</mark>", safe, flags=re.I)


def chart(fig, title, x="", y="", height=360, key=None, note=""):
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=16)), height=height, margin=dict(l=10, r=10, t=78, b=10), legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None), bargap=0.35, hoverlabel=dict(font_size=13))
    fig.update_xaxes(title=x, automargin=True)
    fig.update_yaxes(title=y, automargin=True)
    st.plotly_chart(fig, key=key, config={"displaylogo": False})
    if note:
        st.caption(note)


def factor_chart(spec, points, shares, key):
    names = [f[0] for f in spec["factors"]][::-1]
    p, w = list(points)[::-1], list(shares)[::-1]
    fig = go.Figure()
    fig.add_bar(y=names, x=p, orientation="h", name="Points scored", marker_color=SERIES_BLUE, text=[f"{a:.1f}" for a in p], textposition="auto")
    fig.add_bar(y=names, x=[b - a for a, b in zip(p, w)], orientation="h", name="Points not triggered", marker_color="rgba(138,143,152,0.28)")
    fig.update_layout(barmode="stack")
    chart(fig, "Where the points came from", "Points", key=key, height=90 + 46 * len(names))


def severity_chart(df, key):
    counts = df["severity"].value_counts()
    fig = go.Figure(go.Bar(y=SEVERITIES, x=[int(counts.get(s, 0)) for s in SEVERITIES], orientation="h", marker_color=[SEV_COLOR[s] for s in SEVERITIES], text=[int(counts.get(s, 0)) for s in SEVERITIES], textposition="outside", cliponaxis=False))
    chart(fig, "Records in each severity band", "Records", key=key, height=300)


def split_groups(df):
    """Separate records by known answer, or by score when no answer exists."""
    if "synthetic_truth" in df and df["synthetic_truth"].isin(["Attack", "Legitimate"]).any():
        return [("Attack", df[df["synthetic_truth"] == "Attack"], SERIES_ORANGE), ("Legitimate", df[df["synthetic_truth"] == "Legitimate"], SERIES_BLUE)]
    hot = df["severity"].isin(["High", "Critical"])
    return [("High or Critical", df[hot], SERIES_ORANGE), ("Low or Medium", df[~hot], SERIES_BLUE)]


def scatter(df, x, y, title, xt, yt, key, note, log=False, line=None):
    fig = go.Figure()
    for name, part, color in split_groups(df):
        fig.add_scatter(x=part[x], y=part[y], mode="markers", name=name, marker=dict(size=11, color=color, line=dict(width=1.5, color="white")), text=part["record_id"], hovertemplate="%{text}<br>" + xt + " %{x}<br>" + yt + " %{y}<extra>" + name + "</extra>")
    if line:
        fig.add_scatter(x=line[0], y=line[1], mode="lines", name=line[2], line=dict(color=GREY, width=2, dash="dash"), hoverinfo="skip")
    if log:
        fig.update_xaxes(type="log")
    chart(fig, title, xt, yt, key=key, note=note, height=410)


def graph_figure(df, key):
    g = build_graph(df)
    keep = [n for c in nx.connected_components(g) if sum(x[0] == "Message" for x in c) >= 3 for n in c]
    g = g.subgraph(keep[:700]).copy()
    if not g:
        st.info("No group of three or more linked messages was found.")
        return g
    pos = nx.spring_layout(g, seed=7, k=1.5 / math.sqrt(len(g)), iterations=80)
    ex, ey = [], []
    for a, b in g.edges:
        ex += [pos[a][0], pos[b][0], None]
        ey += [pos[a][1], pos[b][1], None]
    fig = go.Figure(go.Scatter(x=ex, y=ey, mode="lines", line=dict(color="rgba(138,143,152,0.45)", width=1), hoverinfo="skip", showlegend=False))
    look = {"Message": (SERIES_BLUE, "circle", 11), "IP address": (SERIES_ORANGE, "square", 19), "Domain": ("#00b894", "diamond", 19), "URL host": ("#6a4ce2", "triangle-up", 19), "Attachment": ("#ec4647", "cross", 16)}
    for kind, (color, symbol, size) in look.items():
        nodes = [n for n in g if n[0] == kind]
        if nodes:
            fig.add_scatter(x=[pos[n][0] for n in nodes], y=[pos[n][1] for n in nodes], mode="markers", name=kind, marker=dict(color=color, symbol=symbol, size=size, line=dict(width=1.5, color="white")), text=[f"{defang(g.nodes[n]['label'])}, {g.degree(n)} links" for n in nodes], hovertemplate="%{text}<extra>" + kind + "</extra>")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    chart(fig, "Campaign graph", key=key, height=560, note="Each circle is a message. Lines run to the items it uses. Clusters are campaigns. Point at a mark to see its name.")
    return g


def choke_points(g):
    rows = [(kind, defang(value), g.degree((kind, value))) for kind, value in g.nodes if kind != "Message"]
    return sorted(rows, key=lambda r: -r[2])[:10]


def special_charts(key, df, points, index, limits):
    spec, k = USECASES[key], f"sp_{key}"
    r = df.iloc[index]
    if key == "email":
        fig = go.Figure()
        for name, part, color in split_groups(df):
            if len(part):
                fig.add_bar(name=name, x=[f[0] for f in spec["factors"]], y=points[part.index].mean(axis=0), marker_color=color)
        chart(fig, "Average points by factor", "", "Average points", key=k + "1", height=430, note="Factors with the widest gap between the two bars do the most to separate attacks from honest mail.")
        model, prec, rec, held = email_forest(st.session_state.seed, tuple(st.session_state.protected))
        order = np.argsort(model.feature_importances_)
        fig = go.Figure(go.Bar(y=[spec["factors"][i][0] for i in order], x=model.feature_importances_[order], orientation="h", marker_color=SERIES_BLUE))
        chart(fig, "What the random forest relies on", "Share of importance", key=k + "2", height=380, note=f"The random forest is a second opinion and does not change the risk score. On {held} held out synthetic emails it reached precision {prec:.0%} and recall {rec:.0%}. The same synthetic message patterns appear in training and testing, so real results will be lower.")
    elif key == "web":
        shown = df.assign(age_shown=df["domain_age_days"].clip(lower=1))
        scatter(shown, "age_shown", "risk_score", "Domain age and risk", "Domain age in days", "Risk score", k + "1", "The age axis uses a logarithmic scale. Attack sites cluster at young ages, but a new honest site can be young too.", log=True)
        scatter(df, "lookalike_similarity", "url_points", "Name similarity and link structure", "Similarity to a protected name", "URL points", k + "2", "Upper right is the most dangerous corner: a copied name inside a suspicious link.")
    elif key == "voice":
        scatter(df, "voice_similarity", "synthetic_artifact_score", "Voice match and signs of generated audio", "Voice match", "Artifact score", k + "1", "The two groups sit close together and can overlap. That is why a voice check must never approve a payment alone.")
        counts = df.groupby(["request_type", "policy_gate"]).size().unstack(fill_value=0)
        fig = go.Figure([go.Bar(name=g, x=counts.index, y=counts[g], marker_color=c) for g, c in (("Clear", SERIES_BLUE), ("Hold", SERIES_ORANGE)) if g in counts])
        fig.update_layout(barmode="stack")
        chart(fig, "Policy gate by request type", "", "Calls", key=k + "2")
    elif key == "sms":
        counts = df.groupby(["channel", "severity"]).size().unstack(fill_value=0)
        fig = go.Figure([go.Bar(name=s, x=counts.index, y=counts[s], marker_color=SEV_COLOR[s]) for s in SEVERITIES if s in counts])
        fig.update_layout(barmode="stack")
        chart(fig, "Severity by channel", "", "Messages", key=k + "1")
        shown = df.assign(age_shown=df["domain_age_days"].clip(lower=1))
        scatter(shown, "age_shown", "url_points", "Destination age and structure", "Domain age in days", "URL points", k + "2", "The age axis uses a logarithmic scale.", log=True)
    elif key == "identity":
        fig = go.Figure()
        names = pd.concat([df[["previous_city", "previous_lat", "previous_lon"]].set_axis(["c", "a", "o"], axis=1), df[["current_city", "current_lat", "current_lon"]].set_axis(["c", "a", "o"], axis=1)]).drop_duplicates()
        fig.add_scatter(x=names["o"], y=names["a"], mode="markers", name="Sign in locations", marker=dict(size=9, color=GREY), text=names["c"], hovertemplate="%{text}<extra></extra>")
        fig.add_scatter(x=[r["previous_lon"], r["current_lon"]], y=[r["previous_lat"], r["current_lat"]], mode="lines+markers+text", name="Selected sign in", line=dict(color=SERIES_ORANGE, width=3), marker=dict(size=13, color=SERIES_ORANGE), text=[r["previous_city"], r["current_city"]] if r["previous_city"] != r["current_city"] else [r["current_city"], ""], textposition="top center")
        fig.update_xaxes(range=[-180, 180])
        fig.update_yaxes(range=[-70, 85])
        chart(fig, f"Travel for the selected sign in: {r['distance_km']:,.0f} km in {r['hours_since_previous']:g} hours", "Longitude", "Latitude", key=k + "1", height=430)
        top = max(24.0, float(df["hours_since_previous"].max()))
        far = float(max(df["distance_km"].max(), 1000)) * 1.1
        hours = np.linspace(0, min(top, far / 900), 20)
        scatter(df, "hours_since_previous", "distance_km", "Distance against time", "Hours between sign ins", "Distance in km", k + "2", "Points above the dashed line would need travel faster than 900 km per hour.", line=(hours, hours * 900, "Jet speed"))
    elif key == "graph":
        g = graph_figure(df, k + "1")
        if g:
            st.markdown("**Items to block first**")
            html_table(["Type", "Item", "Linked messages"], choke_points(g), [25, 50, 25])
            sizes = df[df["campaign"] != "None"]["campaign"].value_counts()
            fig = go.Figure(go.Bar(x=sizes.index, y=sizes.values, marker_color=SERIES_BLUE, text=sizes.values, textposition="outside", cliponaxis=False))
            chart(fig, "Messages in each campaign", "", "Messages", key=k + "2", height=320)
    elif key == "incident":
        c1, c2 = st.columns(2)
        start = c1.slider("Manual response starts after, minutes", 5, 180, 45, key="man_start")
        half = c2.slider("Manual time to remove half the copies, minutes", 10, 240, 60, key="man_half")
        t = np.arange(0, 361, 2)
        m = num(r["messages_delivered"], 1)
        fall = lambda s, h: m * 0.5 ** (np.maximum(t - s, 0) / h)
        fig = go.Figure([go.Scatter(x=t, y=fall(start, half), name="Manual response", line=dict(color=SERIES_ORANGE, width=2)), go.Scatter(x=t, y=fall(2, 5), name="Automated response", line=dict(color=SERIES_BLUE, width=2))])
        fig.update_layout(hovermode="x unified")
        chart(fig, "Copies still in inboxes after detection", "Minutes after detection", "Messages", key=k + "1", note="Illustrative model: remaining = delivered x 0.5 to the power of ((minutes - start) / half time). Automated response assumes a 2 minute start and a 5 minute half time. Replace these with your own measurements.")
        top = df.sort_values("risk_score").tail(12)
        fig = go.Figure(go.Bar(y=top["record_id"], x=top["risk_score"], orientation="h", marker_color=[SEV_COLOR[s] for s in top["severity"]], customdata=top["incident_type"], hovertemplate="%{y} %{customdata}<br>Score %{x}<extra></extra>"))
        chart(fig, "Response queue, top incidents", "Risk score", key=k + "2", height=420)
    elif key == "aware":
        by = df.groupby("department")[["click_rate", "report_rate"]].mean().sort_values("click_rate", ascending=False)
        fig = go.Figure([go.Bar(name="Click rate", x=by.index, y=by["click_rate"], marker_color=SERIES_ORANGE), go.Bar(name="Report rate", x=by.index, y=by["report_rate"], marker_color=SERIES_BLUE)])
        fig.update_yaxes(tickformat=".0%")
        chart(fig, "Clicking and reporting by department", "", "Average rate", key=k + "1")
        heat = df.groupby("department")[LURES].mean()
        fig = go.Figure(go.Heatmap(z=heat.values, x=[pretty(c.replace("clicks_", "")) for c in LURES], y=heat.index, colorscale=[[0, "#cce3fd"], [1, "#0e3d7e"]], colorbar=dict(title="Clicks"), texttemplate="%{z:.1f}"))
        chart(fig, "Average clicks per person by lure", key=k + "2", height=390, note="Darker cells show which lesson each department needs.")
    elif key == "bec":
        top = float(df["usual_amount_usd"].max()) * 1.1
        scatter(df, "usual_amount_usd", "amount_usd", "Requested amount against usual amount", "Usual amount in USD", "Requested amount in USD", k + "1", "Points well above the dashed line ask for more than the vendor normally bills.", line=([0, top], [0, top], "Same as usual"))
        by = df.groupby(["vendor", "policy_gate"])["amount_usd"].sum().unstack(fill_value=0)
        fig = go.Figure([go.Bar(name=g, x=by.index, y=by[g], marker_color=c) for g, c in (("Clear", SERIES_BLUE), ("Hold", SERIES_ORANGE)) if g in by])
        fig.update_layout(barmode="stack")
        chart(fig, "Payment value held by the policy gate", "", "USD", key=k + "2")
    elif key == "predict":
        y = [num(r[w]) for w in WEEKS]
        fig = go.Figure([go.Scatter(x=list(range(1, 13)), y=y, mode="lines+markers", name="Observed", line=dict(color=SERIES_BLUE, width=2), marker=dict(size=8)), go.Scatter(x=[12, 13], y=[y[-1], r["forecast_next_week"]], mode="lines+markers", name="Forecast", line=dict(color=SERIES_ORANGE, width=2, dash="dash"), marker=dict(size=10))])
        fig.update_xaxes(dtick=1)
        chart(fig, f"{defang(r['attack_type'])} against {defang(r['department'])}", "Week", "Attempts", key=k + "1")
        test = df[WEEKS].to_numpy(dtype=float)
        line = np.mean([abs(trend_forecast(v[:-1]) - v[-1]) for v in test])
        last = np.mean([abs(v[-2] - v[-1]) for v in test])
        st.caption(f"Forecast check: predicting week 12 from earlier weeks, the trend line missed by {line:.1f} attempts on average. Simply repeating week 11 missed by {last:.1f}. " + ("The trend line helps on this data." if line < last else "The trend line does not beat the simple method on this data, so treat its forecasts with care."))
        heat = df.pivot_table(index="department", columns="attack_type", values="risk_score", aggfunc="max")
        fig = go.Figure(go.Heatmap(z=heat.values, x=heat.columns, y=heat.index, colorscale=[[0, "#cce3fd"], [1, "#0e3d7e"]], colorbar=dict(title="Score"), texttemplate="%{z:.0f}"))
        chart(fig, "Priority map", key=k + "2", height=390, note="Darker cells need attention first.")


TECH = [
    ("Python", "Runs the application, scoring and reports", "Working in this file"),
    ("Streamlit", "Analyst dashboard", "Working in this file"),
    ("Language analysis", "Finds pressure, credential and money phrases. An approved LLM can be added for intent and context", "Phrase rules working, LLM not connected"),
    ("Random forest or XGBoost", "Classifies risk from structured signals", "Random forest working on synthetic email"),
    ("URL analysis", "Judges structure, lookalike names and destinations", "Working, offline"),
    ("Graph database", "Stores and connects related attacks", "In memory graph working, database not connected"),
    ("Threat intelligence feeds", "Adds reputation and domain age", "Supplied as data fields, feeds not connected"),
    ("SIEM integration", "Correlates security events, for example Splunk", "Not connected"),
    ("SOAR integration", "Carries out approved response steps", "Simulated"),
    ("RBAC", "Limits what each role can do", "Role switch for demonstration, no sign in"),
    ("Audit logging", "Records decisions, evidence and actions", "Working for this session, linked by hashes"),
]
CONTROLS = [
    ("Phishing-resistant MFA", "Prefer FIDO2 security keys or passkeys", "A stolen password or code cannot be replayed on another site"),
    ("SPF, DKIM and DMARC", "Authenticate legitimate organizational email", "Forged copies of your domain are rejected"),
    ("Conditional access", "Evaluate device, location, identity and sign in risk", "Risky sessions are challenged or blocked"),
    ("Least privilege", "Limit what each account can reach", "One stolen account causes less harm"),
    ("Email and web isolation", "Open suspicious content away from sensitive systems", "Harmful code never reaches the device"),
    ("Continuous monitoring", "Watch for compromised accounts and abnormal activity", "Attacks are found sooner"),
]
CUSTOMERS = [
    ("DoD and DISA", "Military personnel, mission systems, government identities and contractor communications"),
    ("Federal agencies", "Employee accounts, citizen services, sensitive communications and financial transactions"),
    ("Maryland state government", "Unemployment benefits, tax systems, public assistance portals and citizen accounts"),
    ("Healthcare organizations", "Patient records, hospital employees, billing systems and insurance communications"),
    ("Banks and financial institutions", "Executive impersonation, account compromise, fraudulent invoices and payment diversion"),
]
QUIZ = [
    ("A shared file notice asks you to sign in with your work password before a deadline today.", True, "Deadline plus password request. Open the file from your normal workspace instead."),
    ("The training team says a course is due this month and tells you to open the learning site from the intranet.", False, "It sends you to a place you already know and asks for nothing in the message."),
    ("A vendor writes from a slightly different domain with new bank details.", True, "A changed domain and a bank change need a call to the number on file."),
    ("A sign in prompt appears on your phone when you are not signing in.", True, "Someone may have your password. Refuse the prompt and report it."),
    ("A QR code sticker on a parking meter leads to a page that asks for your work account.", True, "Parking never needs a work account. Stickers can cover the real code."),
]

CSS = f"""
<style>
.knet-title {{color:{BLUE};font-weight:800;font-size:clamp(2rem,5vw,3.1rem);line-height:1.12;margin:0}}
.knet-by {{color:{BLUE};font-weight:800;font-size:clamp(1.15rem,3vw,1.7rem);line-height:1.25;margin:.25rem 0 .7rem}}
.knet-rule {{height:4px;background:{BLUE};border-radius:2px;margin-bottom:.4rem}}
.knet-scroll {{overflow-x:auto}}
table.knet {{width:100%;border-collapse:collapse;font-size:.92rem;min-width:560px}}
table.knet th {{background:{BLUE};color:#fff;text-align:left;padding:.5rem .65rem}}
table.knet td {{padding:.5rem .65rem;border-bottom:1px solid rgba(128,128,128,.28);vertical-align:top;overflow-wrap:anywhere}}
.knet-badge {{border-radius:10px;padding:.8rem 1.1rem;font-weight:700;display:flex;gap:1.1rem;align-items:center;flex-wrap:wrap}}
.knet-badge b {{font-size:2rem;line-height:1}}
.knet-msg {{border:1px solid rgba(128,128,128,.4);border-left:5px solid {BLUE};border-radius:8px;padding:.8rem 1rem;white-space:pre-wrap;overflow-wrap:anywhere}}
.knet-msg mark {{background:#ffe08a;color:#191919;padding:0 .15rem;border-radius:3px}}
.knet-block {{background:#fdeaea;color:#5c1010;border:2px solid #dc3c3d;border-radius:10px;padding:1.2rem;text-align:center}}
</style>
"""


def allowed_pages():
    """Configuration is only listed for roles that may open it."""
    return [k for k in PAGES if k != "config" or can("audit") or can("configure")]


def role_changed():
    audit("Role changed", st.session_state.get("role", ""))


def role_panel():
    """Show in the left panel what the current role can and cannot do."""
    role = st.session_state.get("role", "Administrator")
    yes_list = [label for name, label in PERMISSIONS if name in ROLES[role]]
    no_list = [label for name, label in PERMISSIONS if name not in ROLES[role]]
    with st.expander(f"Access for the {role} role", expanded=False):
        if yes_list:
            st.markdown("**Allowed**\n" + "\n".join(f"- {t}" for t in yes_list))
        else:
            st.markdown("**Allowed**\n- Dashboard, explanations, charts and formulas only")
        if no_list:
            st.markdown("**Not allowed**\n" + "\n".join(f"- {t}" for t in no_list))


def dashboard_data_bar():
    """Pick a use case on the dashboard and see every selected record."""
    s = st.session_state
    with st.container(border=True):
        st.markdown("**Synthetic data bar**")
        a, b, c = st.columns([2, 2, 1])
        options = ["all"] + KEYS
        pick = a.selectbox("Use case", options, format_func=lambda k: "All ten use cases" if k == "all" else f"{KEYS.index(k) + 1}. {USECASES[k]['nav']}", key="dash_pick")
        sev = b.multiselect("Severity", SEVERITIES, default=SEVERITIES, key="dash_sev")
        low = c.number_input("Minimum score", 0, 100, 0, key="dash_min")
        first = ["record_id", "risk_score", "severity", "recommended_action"]
        if pick == "all":
            frames = []
            for k in KEYS:
                _, label, (df, *_) = active(k)
                frames.append(df[first].assign(use_case=USECASES[k]["nav"], data_source="Uploaded" if label.startswith("uploaded") else f"Synthetic, seed {s.seed}"))
            view = pd.concat(frames, ignore_index=True)[["use_case"] + first + ["data_source"]]
            note = "Summary columns for every use case. Choose one use case to see all of its fields."
        else:
            _, label, (df, *_) = active(pick)
            view = privacy(df, USECASES[pick])[first + [col for col in df.columns if col not in first]]
            note = f"Showing {label}."
        total = len(view)
        view = view[view["severity"].isin(sev) & (view["risk_score"] >= low)]
        if not can("records"):
            view = view[["use_case"] + first if "use_case" in view else first]
            note += f" The {s.role} role sees summary columns only."
        st.dataframe(view, hide_index=True, height=min(560, 40 + 35 * max(len(view), 1)), column_config={**{col: st.column_config.Column(pretty(col)) for col in view.columns}, "risk_score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=100, format="%.1f")})
        st.caption(f"{len(view)} of {total} records selected. {note}")
        if can("export"):
            st.download_button("Download the selected records as CSV", to_csv(view), "KNet_dashboard_selected_records.csv", "text/csv", key="dash_csv")


@st.cache_data(show_spinner=False)
def weakness_png(key):
    """Draw each signal, the weakness it targets and the control that closes it."""
    spec = USECASES[key]
    rows = spec["factors"]
    n = len(rows)
    fig = Figure(figsize=(12, 0.95 * n + 1.3))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, n + 1.3)
    ax.axis("off")
    heads = [(2, "Signal the system checks", "#1757ac"), (36, "Weakness the attacker uses", "#dc3c3d"), (70, "Control that closes it", "#0a7a2f")]
    for x, title, color in heads:
        ax.text(x + 14, n + 0.75, title, fontsize=13, fontweight="bold", color=color, ha="center", va="center")
    for i, f in enumerate(rows):
        y = n - 1 - i + 0.12
        cells = [(2, f"{f[0]} (weight {f[1]})", "#e8f1fd", "#1757ac"), (36, f[4], "#fdeaea", "#dc3c3d"), (70, f[5], "#e7f6ea", "#0a7a2f")]
        for x, text, fill, edge in cells:
            ax.add_patch(FancyBboxPatch((x, y), 28, 0.72, boxstyle="round,pad=0.08,rounding_size=0.2", facecolor=fill, edgecolor=edge, linewidth=1.3))
            ax.text(x + 14, y + 0.36, textwrap.fill(text, 40), fontsize=10, ha="center", va="center", color="#191919")
        for x in (30.2, 64.2):
            ax.annotate("", xy=(x + 5.4, y + 0.36), xytext=(x, y + 0.36), arrowprops=dict(arrowstyle="-|>", color="#8a8f98", lw=1.6))
    return fig_png(fig)


def explain_visuals(key, df, signals):
    """Diagrams and bar charts that explain the use case on its Explanation tab."""
    spec, w = USECASES[key], shares(key)
    names = [f[0] for f in spec["factors"]]
    st.subheader("How the signals become a decision")
    st.image(flow_png(key, tuple(st.session_state.weights[key])), width="stretch")
    st.subheader("Weakness and the control that closes it")
    st.image(weakness_png(key), width="stretch")
    a, b = st.columns(2)
    with a:
        fig = go.Figure(go.Bar(y=names[::-1], x=w[::-1], orientation="h", marker_color=SERIES_BLUE, text=[f"{x:.0f}" for x in w[::-1]], textposition="outside", cliponaxis=False))
        chart(fig, "Weight of each signal", "Weight out of 100", key=f"ex_w_{key}", height=110 + 44 * len(names), note="Larger weights move the score more when the signal fires.")
    with b:
        fig = go.Figure()
        for name, part, color in split_groups(df):
            if len(part):
                rate = (signals[part.index] >= 0.5).mean(axis=0) * 100
                fig.add_bar(y=names[::-1], x=rate[::-1], orientation="h", name=name, marker_color=color)
        fig.update_xaxes(range=[0, 100])
        chart(fig, "How often each signal fires", "Percent of records with signal of 0.5 or more", key=f"ex_r_{key}", height=110 + 44 * len(names), note="Signals that fire for attacks but rarely for honest records separate the two best.")
    counts = df["severity"].value_counts()
    fig = go.Figure(go.Bar(x=[spec["actions"][i] for i in range(4)], y=[int(counts.get(s, 0)) for s in SEVERITIES], marker_color=[SEV_COLOR[s] for s in SEVERITIES], text=[f"{s}: {int(counts.get(s, 0))}" for s in SEVERITIES], textposition="outside", cliponaxis=False))
    chart(fig, "What the application would do with the current records", "", "Records", key=f"ex_a_{key}", height=420, note="Each bar is the recommended action for one severity band.")


def common_charts(key, df, signals, points):
    """Charts shown for every use case on the Charts tab."""
    spec = USECASES[key]
    names = [f[0] for f in spec["factors"]]
    low, high, top = st.session_state.limits
    fig = go.Figure()
    for sev in SEVERITIES:
        part = df[df["severity"] == sev]
        if len(part):
            fig.add_histogram(x=part["risk_score"], name=sev, marker_color=SEV_COLOR[sev], xbins=dict(start=0, end=100, size=5))
    for t in (low, high, top):
        fig.add_vline(x=t, line=dict(color=GREY, dash="dash", width=1.5))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(range=[0, 100])
    chart(fig, "Spread of risk scores", "Risk score", "Records", key=f"cc_h_{key}", height=360, note=f"Dashed lines mark where Medium ({low}), High ({high}) and Critical ({top}) begin.")
    avg = points.mean(axis=0)
    fig = go.Figure(go.Bar(x=names, y=avg, marker_color=SERIES_BLUE, text=[f"{v:.1f}" for v in avg], textposition="outside", cliponaxis=False))
    chart(fig, "Average points each signal adds across all records", "", "Average points", key=f"cc_p_{key}", height=400)


def init_state():
    base = dict(page="dash", audit=[], exports={}, uploads={}, source={}, chosen={}, weights={k: [float(f[1]) for f in v["factors"]] for k, v in USECASES.items()}, limits=[30, 60, 85], protected=list(DEFAULT_PROTECTED), seed=42, whatif={}, release={}, contained={})
    for name, value in base.items():
        st.session_state.setdefault(name, value)
    if not st.session_state.audit:
        audit("Session started", APP_NAME)


def active(key):
    """Return scored data for a use case along with a label for its source."""
    s = st.session_state
    mine = s.source.get(key) == "My uploaded data" and key in s.uploads
    raw = s.uploads[key]["data"] if mine else synthetic(key, s.seed)
    label = f"uploaded data, {s.uploads[key]['name']}" if mine else f"synthetic data, seed {s.seed}"
    return raw, label, score_table(key, raw, tuple(s.weights[key]), tuple(s.limits), tuple(s.protected))


def shares(key):
    w = st.session_state.weights[key]
    return [x / sum(w) * 100 for x in w]


def privacy(df, spec):
    if can("content"):
        return df
    hidden = [c for c in spec["text"] + ["url", "link", "expanded_url", "final_url"] if c in df]
    return df.assign(**{c: "Hidden for the Viewer role" for c in hidden})


def badge(score, sev, action):
    st.html(f"<div class='knet-badge' style='background:{SEV_COLOR[sev]};color:{SEV_INK[sev]}'><b>{score:.1f} / 100</b><span>{sev} risk<br>{html.escape(action)}</span></div>")


def strip_html(text):
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", text))).strip()


def first_url(text):
    hit = re.search(r"https?://[^\s<>\"')]+", text or "", re.I)
    return hit.group(0) if hit else ""


def read_email(data):
    """Turn a saved email file into one record. Nothing inside it is run or opened."""
    msg = BytesParser(policy=policy.default).parsebytes(data)
    part = msg.get_body(preferencelist=("plain", "html"))
    raw = ""
    if part is not None:
        try:
            raw = part.get_content()
        except Exception:
            raw = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
    page = part is not None and part.get_content_type() == "text/html"
    results = " ".join(str(v) for v in msg.get_all("Authentication-Results", [])).lower()
    check = lambda n: "Pass" if re.search(rf"\b{n}=pass\b", results) else "Fail"
    name, address = parseaddr(str(msg.get("From", "")))
    names = [p.get_filename() or "" for p in msg.iter_attachments()]
    kinds = [n.rsplit(".", 1)[-1].lower() for n in names if "." in n]
    kind = max(kinds, key=lambda x: ATTACH.get(x, 0.5)) if kinds else ("other" if names else "none")
    return dict(received=str(msg.get("Date", "")), sender_name=name, sender_address=address, reply_to=parseaddr(str(msg.get("Reply-To", "")))[1] or address, spf=check("spf"), dkim=check("dkim"), dmarc=check("dmarc"), subject=str(msg.get("Subject", "")), body=(strip_html(raw) if page else raw)[:8000], url=first_url(raw), attachment_type=kind, first_contact="Yes")


def read_table(upload):
    data, name = upload.getvalue(), upload.name.lower()
    if name.endswith(".xlsx"):
        return pd.read_excel(io.BytesIO(data), dtype=object, nrows=MAX_UPLOAD_ROWS + 1, keep_default_na=False)
    if name.endswith(".json"):
        loaded = json.loads(data.decode("utf-8-sig"))
        if isinstance(loaded, dict):
            loaded = next((v for v in loaded.values() if isinstance(v, list)), [loaded])
        return pd.DataFrame(loaded)
    for code in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(data), dtype=object, encoding=code, nrows=MAX_UPLOAD_ROWS + 1, sep=None, engine="python", keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise ValueError("The text encoding was not recognized.")


def save_upload(key, frame, name):
    spec = USECASES[key]
    if frame is None or frame.empty:
        st.error("No records were found in that input.")
        return
    notes = []
    if len(frame) > MAX_UPLOAD_ROWS:
        frame = frame.head(MAX_UPLOAD_ROWS)
        notes.append(f"Only the first {MAX_UPLOAD_ROWS} rows were kept.")
    data, more = normalize(frame, spec)
    wanted = {f[0] for f in spec["fields"]} - {"record_id", "synthetic_truth"}
    if len([n for n in more if n.startswith("Columns not found")]) and all(w in more[0] for w in wanted):
        st.error("None of the expected columns were found. Download the template to see the column names.")
        return
    st.session_state.uploads[key] = dict(data=data, name=clean_text(name)[:80], notes=notes + more)
    st.session_state.chosen.pop(key, None)
    audit("Data uploaded", f"{key}: {name}, {len(data)} records")
    st.rerun()


def upload_panel(key):
    """Collect the user's own records for one use case."""
    spec = USECASES[key]
    if not can("upload"):
        st.info("The Viewer role cannot upload data. Choose another role in the left panel.")
        return
    st.caption(f"Files stay in this session's memory. Limit {MAX_UPLOAD_MB} MB and {MAX_UPLOAD_ROWS} records. Remove personal and classified details first.")
    template = synthetic(key, st.session_state.seed).head(3).drop(columns=["synthetic_truth"], errors="ignore")
    a, b = st.columns([2, 1])
    file = a.file_uploader("Upload a CSV, Excel or JSON table", type=["csv", "xlsx", "json"], key=f"file_{key}")
    b.download_button("Download the CSV template", to_csv(template), f"KNet_{key}_template.csv", "text/csv", key=f"tpl_{key}")
    if file and b.button("Load this table", key=f"load_{key}", type="primary"):
        if file.size > MAX_UPLOAD_MB * 1024 * 1024:
            st.error(f"The file is larger than {MAX_UPLOAD_MB} MB.")
        else:
            try:
                frame = read_table(file)
            except Exception as error:
                st.error(f"The file could not be read: {clean_text(error)[:200]}")
            else:
                save_upload(key, frame, file.name)
    if key == "email":
        mails = st.file_uploader("Or upload saved emails", type=["eml", "txt"], accept_multiple_files=True, key="mails")
        if mails and st.button("Analyze these emails", type="primary"):
            rows = []
            for m in mails[:200]:
                try:
                    data = m.getvalue()[: MAX_UPLOAD_MB * 1024 * 1024]
                    if m.name.lower().endswith(".eml"):
                        rows.append(read_email(data))
                    else:
                        text = data.decode("utf-8", "replace")
                        rows.append(dict(subject=text.strip().split("\n")[0][:150], body=text[:8000], url=first_url(text)))
                except Exception as error:
                    st.warning(f"{clean_text(m.name)} could not be read: {clean_text(error)[:120]}")
            save_upload(key, pd.DataFrame(rows), f"{len(rows)} saved emails")
        st.caption("Sender checks are read from the Authentication-Results header. If that header is absent, the checks count as not passed.")
    if key == "web":
        text = st.text_area("Or paste web addresses, one per line", key="paste_web", placeholder="https://portal-check.example/login")
        if st.button("Analyze these addresses", type="primary") and text.strip():
            save_upload(key, pd.DataFrame({"url": [t.strip() for t in text.splitlines() if t.strip()]}), "pasted addresses")
        st.caption("Only the structure and name are known for pasted addresses. Age, reputation, certificate and behavior use default values until you supply them.")
    if key == "sms":
        if cv2 is None:
            st.caption("Install opencv-python-headless to read QR code pictures.")
        else:
            shot = st.file_uploader("Or upload a picture of a QR code", type=["png", "jpg", "jpeg"], key="qr_file")
            if shot and st.button("Read this QR code", type="primary"):
                try:
                    image = cv2.imdecode(np.frombuffer(shot.getvalue(), np.uint8), cv2.IMREAD_COLOR)
                    found = cv2.QRCodeDetector().detectAndDecode(image)[0] if image is not None else ""
                except Exception:
                    found = ""
                if found:
                    save_upload(key, pd.DataFrame([dict(channel="QR code", sender_id="QR picture", message="Decoded QR code", link=found)]), shot.name)
                else:
                    st.error("No QR code could be read in that picture. Try a sharper, straight picture.")


def data_bar(key):
    """Choose the data source and slide to a record."""
    s, spec = st.session_state, USECASES[key]
    with st.container(border=True):
        st.markdown("**Data bar**")
        a, b = st.columns([1, 1])
        options = ["Synthetic data", "My uploaded data"] if can("upload") else ["Synthetic data"]
        if s.source.get(key) not in options:
            s.source[key] = options[0]
        pick = a.radio("Data source", options, index=options.index(s.source.get(key, options[0])), horizontal=True, key=f"src_{key}_{len(options)}")
        s.source[key] = pick
        if pick == "My uploaded data":
            upload_panel(key)
            if key not in s.uploads:
                st.info("Nothing is loaded yet, so the synthetic records are still shown below.")
            else:
                for n in s.uploads[key]["notes"]:
                    st.warning(n)
        raw, label, result = active(key)
        df = result[0]
        order = b.radio("Record order", ["As listed", "Highest risk first"], horizontal=True, key=f"ord_{key}")
        positions = list(df.index) if order == "As listed" else list(df["risk_score"].sort_values(ascending=False, kind="stable").index)
        current = s.chosen.get(key, positions[0])
        current = current if current in positions else positions[0]
        if len(positions) > 1:
            word = "synthetic" if label.startswith("synthetic") else "uploaded"
            current = st.select_slider(f"Slide to select one of {len(df)} {word} records", options=positions, value=current, format_func=lambda i: f"{clean_text(df.at[i, 'record_id'])} ({df.at[i, 'risk_score']:.0f})", key=f"sl_{key}_{order}_{len(df)}_{label}")
        s.chosen[key] = current
        st.caption(f"Showing {label}. The number in brackets is the risk score.")
    return raw, label, result, int(current)


def overview(key):
    spec = USECASES[key]
    st.subheader("What it is")
    st.write(spec["what"])
    st.subheader("Why it is important to protect")
    st.write(spec["why"])
    st.info("Example: " + spec["example"])
    st.subheader("Concept diagram")
    st.image(concept_png(key), width="stretch")
    st.subheader("How to protect it")
    for i, t in enumerate(spec["protect"], 1):
        st.markdown(f"{i}. {t}")


def verify_panel(key, r):
    """Independent verification workflow for calls and payments."""
    hold, text = USECASES[key]["gate"](r)
    st.subheader("Independent verification")
    if not hold:
        st.success("Policy gate is clear. No independent verification is outstanding for this record.")
        return
    st.error(text)
    tag = f"{key}_{r['record_id']}_{st.session_state.source.get(key)}"
    who = "person" if key == "voice" else "vendor"
    a = st.checkbox(f"The {who} was called on the number already on file", key=f"v1_{tag}")
    b = st.checkbox(f"The {who} confirmed the request and its details", key=f"v2_{tag}")
    c = st.checkbox("A second approver who did not take the request agreed", key=f"v3_{tag}")
    if not can("respond"):
        st.info("Releasing a held request needs the Incident Responder or Administrator role.")
    x, y = st.columns(2)
    if x.button("Release the request", disabled=not (a and b and c and can("respond")), key=f"rel_{tag}"):
        st.session_state.release[tag] = "Released after verification"
        audit("Request released", f"{key} {r['record_id']}")
    if y.button("Reject and report", disabled=not can("respond"), key=f"rej_{tag}"):
        st.session_state.release[tag] = "Rejected and reported"
        audit("Request rejected", f"{key} {r['record_id']}")
    st.write("Decision:", st.session_state.release.get(tag, "On hold"))
    st.caption("This is a simulation. No payment or account is touched.")


def playbook_panel(df, r):
    """Simulated response with approval for steps that affect people."""
    st.subheader("Response playbook")
    delivered, clicked, creds = int(num(r["messages_delivered"])), int(num(r["users_clicked"])), int(num(r["credentials_submitted"]))
    steps = [("Quarantine related messages", f"{delivered:,} copies", "Automatic", True), ("Block the link and sender", "Web gateway and mail gateway", "Automatic", True), ("Warn people who clicked", f"{clicked:,} people", "Automatic", clicked > 0), ("Suspend affected accounts", f"{creds:,} accounts", "Needs approval", creds > 0), ("End sessions and reset credentials", f"{creds:,} accounts", "Needs approval", creds > 0), ("Notify security leadership", "Security operations and CISO", "Automatic", r["severity"] in ("High", "Critical"))]
    tag = f"{r['record_id']}_{st.session_state.source.get('incident')}"
    done = st.session_state.contained.get(tag, {})
    approve = st.checkbox("I approve the account actions for this incident", key=f"ap_{tag}", disabled=not can("respond"))
    if st.button("Run the simulated playbook", type="primary", disabled=not can("respond"), key=f"run_{tag}"):
        done = {}
        for name, scope, mode, needed in steps:
            done[name] = "Not needed" if not needed else "Completed" if mode == "Automatic" or approve else "Waiting for approval"
            audit("Playbook step", f"{r['record_id']}: {name}, {done[name]}")
        st.session_state.contained[tag] = done
    if not can("respond"):
        st.info("Running a playbook needs the Incident Responder or Administrator role.")
    html_table(["Step", "Scope", "Control", "Status"], [[n, s, m, done.get(n, "Planned" if q else "Not needed")] for n, s, m, q in steps], [36, 26, 19, 19])
    st.caption("This is a simulation. No mailbox, account or gateway is changed.")
    name = clean_text(r["related_campaign"])
    if name.startswith("Campaign"):
        related = active("graph")[2][0]
        related = related[related["campaign"] == name]
        if len(related):
            state = "Quarantined" if done else "Found, waiting for playbook"
            st.markdown(f"**Related messages found through {name} in use case 6**")
            st.dataframe(related[["record_id", "sender_address", "source_ip", "recipient"]].assign(status=state), hide_index=True)


def quiz_panel():
    st.subheader("Safe simulation")
    st.write("Decide whether each situation is phishing. Nothing is sent and answers are not stored outside this session.")
    with st.form("quiz"):
        answers = [st.radio(f"{i}. {q[0]}", ["Phishing", "Legitimate"], index=None, horizontal=True, key=f"q{i}") for i, q in enumerate(QUIZ, 1)]
        sent = st.form_submit_button("Check my answers", type="primary")
    if sent:
        right = sum(a == ("Phishing" if q[1] else "Legitimate") for a, q in zip(answers, QUIZ))
        st.metric("Correct answers", f"{right} of {len(QUIZ)}")
        html_table(["Situation", "Your answer", "Correct answer", "Why"], [[q[0], a or "No answer", "Phishing" if q[1] else "Legitimate", q[2]] for a, q in zip(answers, QUIZ)], [36, 14, 14, 36])
        audit("Awareness quiz completed", f"{right} of {len(QUIZ)}")


def whatif_panel(key, raw, df, index):
    """Edit one record and compare its new score with the original."""
    spec = USECASES[key]
    st.subheader("Try your own values")
    st.write("Change any field and score the record again to see how the risk moves.")
    tag = f"{key}_{index}_{st.session_state.source.get(key)}_{st.session_state.seed}_{len(raw)}"
    row = raw.loc[index]
    with st.expander("Edit the selected record"):
        with st.form(f"form_{tag}"):
            cols, values = st.columns(2), {}
            for i, f in enumerate(x for x in spec["fields"] if x[0] not in ("record_id", "synthetic_truth")):
                name, kind, spot = f[0], f[1], cols[i % 2]
                if kind == "num":
                    v = row[name]
                    whole = isinstance(v, (int, np.integer))
                    values[name] = spot.number_input(pretty(name), value=None if missing(v) else (int(v) if whole else float(v)), step=1 if whole else None, help=f[3], key=f"w_{tag}_{name}")
                elif kind == "choice":
                    options = list(f[4]) + ([row[name]] if row[name] not in f[4] else [])
                    values[name] = spot.selectbox(pretty(name), options, index=options.index(row[name]), help=f[3], key=f"w_{tag}_{name}")
                else:
                    make = spot.text_area if kind == "long" else spot.text_input
                    values[name] = make(pretty(name), clean_text(row[name]), help=f[3], key=f"w_{tag}_{name}")
            go_now = st.form_submit_button("Score these values", type="primary")
        if go_now:
            keep = raw if key == "graph" else raw.loc[[index]]
            changed = keep.astype(object).copy()
            for name, v in values.items():
                changed.at[index, name] = np.nan if v is None else v
            place = list(changed.index).index(index)
            fixed, _ = normalize(changed, spec)
            new, _, pts, why = score_table(key, fixed, tuple(st.session_state.weights[key]), tuple(st.session_state.limits), tuple(st.session_state.protected))
            n = new.iloc[place]
            badge(n["risk_score"], n["severity"], n["recommended_action"])
            st.metric("Change from the original record", f"{n['risk_score']:.1f}", f"{n['risk_score'] - df.at[index, 'risk_score']:+.1f} points", delta_color="inverse")
            html_table(["Factor", "Points", "Evidence"], [[f[0], f"{p:.1f} of {w:.0f}", defang(e)] for f, p, w, e in zip(spec["factors"], pts[place], shares(key), why[place])], [30, 16, 54])


def demo(key, raw, df, points, evidence, index):
    spec, r = USECASES[key], df.loc[index]
    badge(r["risk_score"], r["severity"], r["recommended_action"])
    if spec["text"] and can("content"):
        st.subheader("Message with risky phrases highlighted")
        head = f"<b>{html.escape(defang(r['subject']))}</b>\n\n" if "subject" in r else ""
        st.html(f"<div class='knet-msg'>{head}{mark_phrases(r['body'] if 'body' in r else r['message'])}</div>")
    st.subheader("Vulnerabilities found in this record")
    order = np.argsort(-points[index])
    rows = [[spec["factors"][i][0], f"{points[index][i]:.1f} of {shares(key)[i]:.0f}", defang(evidence[index][i]) if can("content") else "Hidden for the Viewer role", spec["factors"][i][4], spec["factors"][i][5]] for i in order if points[index][i] >= 0.5]
    if rows:
        html_table(["Signal", "Points", "Evidence in this record", "Weakness it uses", "Control that closes it"], rows, [18, 11, 26, 22, 23])
    else:
        st.success("No signal of note was found in this record.")
    st.subheader("Selected record, every field")
    left = privacy(df, spec).loc[index]
    items = [[pretty(c), show_value(left[c])] for c in df.columns]
    half = (len(items) + 1) // 2
    a, b = st.columns(2)
    with a:
        html_table(["Field", "Value"], items[:half], [40, 60])
    with b:
        html_table(["Field", "Value"], items[half:], [40, 60])
    st.subheader("With and without protection")
    st.write("Switch controls on or off to see how much of the risk stays exposed.")
    cols, left_over = st.columns(len(spec["controls"])), 1.0
    for i, (col, (name, effect)) in enumerate(zip(cols, spec["controls"])):
        if col.toggle(name, value=False, key=f"ctl_{key}_{i}"):
            left_over *= 1 - effect
    residual = r["risk_score"] * left_over
    fig = go.Figure(go.Bar(y=["With selected controls", "Without protection"], x=[residual, r["risk_score"]], orientation="h", marker_color=[SERIES_BLUE, SERIES_ORANGE], text=[f"{residual:.1f}", f"{r['risk_score']:.1f}"], textposition="auto"))
    fig.update_xaxes(range=[0, 100])
    chart(fig, "Exposed risk", "Risk score", key=f"res_{key}", height=250, note="Exposed risk = risk score x (1 - effect) for each control that is on. Effects are illustrative: " + ", ".join(f"{n} {e:.0%}" for n, e in spec["controls"]) + ".")
    if key == "web":
        st.subheader("Simulated gateway decision")
        if r["risk_score"] >= st.session_state.limits[1]:
            st.html(f"<div class='knet-block'><h3>Access blocked</h3>This address was stopped by {APP_NAME}.<br><b>{html.escape(defang(r['url'])) if can('content') else 'Address hidden'}</b><br>If you typed a password on this site, report it now.</div>")
        elif r["risk_score"] >= st.session_state.limits[0]:
            st.warning("The page would open in an isolated browser with typing disabled.")
        else:
            st.success("The page would open normally.")
    if key == "sms" and cv2 is not None and str(r["channel"]) == "QR code" and clean_text(r["link"]) and st.session_state.source.get(key) != "My uploaded data":
        st.subheader("QR code for this synthetic record")
        try:
            code = cv2.QRCodeEncoder.create().encode(clean_text(r["link"]))
            code = cv2.copyMakeBorder(code, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
            code = cv2.resize(code, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
            st.image(code, caption="Harmless sample. It holds a reserved address that does not exist. A person cannot tell where it leads by looking.", width=230)
        except Exception:
            st.caption("The QR picture could not be drawn with this version of OpenCV.")
    if spec.get("gate"):
        verify_panel(key, r)
    if key == "incident":
        playbook_panel(df, r)
    if key == "aware":
        quiz_panel()
    if key == "email":
        model, *_ = email_forest(st.session_state.seed, tuple(st.session_state.protected))
        sig = points[index] / np.array(shares(key)).clip(1e-9)
        st.subheader("Second opinion from the random forest")
        st.write(f"The model gives this email a {model.predict_proba(sig.reshape(1, -1))[0, 1]:.0%} chance of being phishing, based on synthetic training only. It does not change the risk score.")
    if can("upload"):
        whatif_panel(key, raw, df, index)


def formulas(key, df, points, index):
    spec, w = USECASES[key], shares(key)
    st.subheader("Main formula")
    st.code("Risk score = sum of (factor weight x factor signal)\nEach signal runs from 0 (no concern) to 1 (full concern). Weights add up to 100.", language=None)
    st.image(flow_png(key, tuple(st.session_state.weights[key])), width="stretch")
    st.subheader("Formula for each factor")
    html_table(["Factor", "Weight", "Signal formula"], [[f[0], f"{x:.1f}", f[3]] for f, x in zip(spec["factors"], w)], [25, 10, 65])
    r = df.loc[index]
    st.subheader(f"Worked example for {defang(r['record_id'])}")
    parts = [f"{x:.1f} x {p / x if x else 0:.2f} = {p:5.1f}   {f[0]}" for f, x, p in zip(spec["factors"], w, points[index])]
    st.code("\n".join(parts) + f"\nTotal = {r['risk_score']:.1f}, which is {r['severity']}", language=None)
    low, high, top = st.session_state.limits
    st.write(f"Severity bands: Low is below {low}, Medium starts at {low}, High at {high} and Critical at {top}.")
    st.subheader("What each field means")
    html_table(["Field", "Column name", "Meaning"], [[pretty(f[0]), f[0], f[3]] for f in spec["fields"]], [22, 24, 54])
    if spec["derived"]:
        st.subheader("Fields the application calculates")
        html_table(["Field", "Column name", "Formula or meaning"], [[pretty(a), a, b] for a, b in spec["derived"]], [22, 24, 54])
    st.caption(NOTE)


def data_signature(key, df, index):
    s = st.session_state
    base = str((key, index, s.weights[key], s.limits, s.protected, len(df)))
    return hashlib.sha256(base.encode() + pd.util.hash_pandas_object(df.astype(str)).values.tobytes()).hexdigest()


def usecase_page(key):
    spec, s = USECASES[key], st.session_state
    st.header(f"Use case {KEYS.index(key) + 1}. {spec['title']}")
    raw, label, (df, signals, points, evidence), index = data_bar(key)
    counts = df["severity"].value_counts()
    a, b, c, d = st.columns(4)
    a.metric("Records", f"{len(df):,}")
    b.metric("High or Critical", int(counts.get("High", 0) + counts.get("Critical", 0)))
    c.metric("Average score", f"{df['risk_score'].mean():.1f}")
    d.metric("Selected score", f"{df.at[index, 'risk_score']:.1f}")
    names = [n for n, need in USECASE_TABS if need is None or can(need)]
    hidden = [n for n, need in USECASE_TABS if need is not None and not can(need)]
    if hidden:
        st.caption(f"The {s.role} role cannot open: " + ", ".join(hidden) + ". Choose another role in the left panel to see them.")
    tabs = dict(zip(names, st.tabs(names)))
    with tabs["Explanation"]:
        overview(key)
        explain_visuals(key, df, signals)
    if "Live demo" in tabs:
        with tabs["Live demo"]:
            demo(key, raw, df, points, evidence, index)
    with tabs["Charts"]:
        factor_chart(spec, points[index], shares(key), f"fac_{key}")
        severity_chart(df, f"sev_{key}")
        common_charts(key, df, signals, points)
        special_charts(key, df, points, index, s.limits)
        acc = accuracy(df, s.limits)
        if acc:
            st.subheader("How well the score matches the known answers")
            html_table(["Known answer", "Scored High or Critical", "Scored Low or Medium"], [["Attack", f"{acc['tp']} caught", f"{acc['fn']} missed"], ["Legitimate", f"{acc['fp']} wrongly flagged", f"{acc['tn']} correctly passed"]], [30, 35, 35])
            st.caption(f"Precision = caught / all flagged = {acc['precision']:.0%}. Recall = caught / all attacks = {acc['recall']:.0%}. Missed attacks scored Medium still go to review. Lowering the High threshold in Configuration catches more attacks and flags more honest records.")
    if "All records" in tabs:
      with tabs["All records"]:
        word = "synthetic" if label.startswith("synthetic") else "uploaded"
        st.subheader(f"All {len(df)} {word} records")
        pick = st.multiselect("Show severity", SEVERITIES, default=SEVERITIES, key=f"flt_{key}")
        first = ["record_id", "risk_score", "severity", "recommended_action"]
        view = privacy(df, spec)[first + [c for c in df.columns if c not in first]]
        view = view[view["severity"].isin(pick)]
        st.dataframe(view, hide_index=True, height=560, column_config={**{c: st.column_config.Column(pretty(c)) for c in view.columns}, "risk_score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=100, format="%.1f")})
        st.caption(f"{len(view)} of {len(df)} records shown. Scroll sideways for every field.")
    with tabs["Fields and formulas"]:
        formulas(key, df, points, index)
    if "Reports" in tabs:
      with tabs["Reports"]:
        st.subheader("Professional report")
        st.write(f"The PDF, Word and text reports hold the full explanation, concept diagram, charts, formulas, selected record {defang(df.at[index, 'record_id'])}, record list and field guide. The CSV holds every record with its score and the points for each factor.")
        everyone = st.checkbox("Include the record list in the PDF, Word and text files", value=True, key=f"all_{key}")
        export_panel(spec["tab"].split(" ", 1)[1].replace(" ", "_"), lambda: (usecase_blocks(key, df, points, evidence, index, s.weights[key], s.limits, label, everyone), meta_lines(label, s.role)), with_points(key, df, points), data_signature(key, df, index) + str(everyone))


@st.cache_data(show_spinner=False)
def architecture_png():
    fig = Figure(figsize=(12, 5.2))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 44)
    ax.axis("off")
    groups = [("Sources", ["Email gateway", "Web proxy and DNS", "Phone and voice", "Identity platform", "Payment requests"]), ("Analysis", ["Language signals", "URL analysis", "Random forest", "Graph analytics", "Trend forecast"]), ("Decision", ["Risk score", "Severity band", "Policy gate", "Analyst review", "Role control"]), ("Response", ["Quarantine", "Block link", "Suspend account", "Reset credentials", "Train and notify"])]
    for g, (title, items) in enumerate(groups):
        x = 2 + g * 25
        ax.add_patch(FancyBboxPatch((x, 6), 19, 35, boxstyle="round,pad=0.3,rounding_size=1", facecolor="#f3f7fe", edgecolor="#1757ac", linewidth=1.6))
        ax.text(x + 9.5, 37.8, title, fontsize=14, fontweight="bold", color="#1757ac", ha="center", va="center")
        for i, item in enumerate(items):
            ax.add_patch(FancyBboxPatch((x + 1.2, 30 - i * 5.6), 16.6, 4, boxstyle="round,pad=0.1,rounding_size=0.6", facecolor="white", edgecolor="#9db4d8"))
            ax.text(x + 9.5, 32 - i * 5.6, item, fontsize=11.5, ha="center", va="center", color="#191919")
        if g < 3:
            ax.annotate("", xy=(x + 24.4, 23.5), xytext=(x + 19.8, 23.5), arrowprops=dict(arrowstyle="-|>", color="#1757ac", lw=2.4))
    ax.text(50, 2.8, "Audit trail records evidence, decisions and actions at every stage", fontsize=12, ha="center", va="center", color="#444444")
    return fig_png(fig)


def everything():
    """Score all ten use cases and build the summary tables."""
    rows, tops = [], []
    for i, k in enumerate(KEYS, 1):
        _, label, (df, _, _, _) = active(k)
        c = df["severity"].value_counts()
        rows.append({"number": i, "use_case": USECASES[k]["nav"], "records": len(df), **{s.lower(): int(c.get(s, 0)) for s in SEVERITIES}, "average_score": round(float(df["risk_score"].mean()), 1), "highest_score": float(df["risk_score"].max()), "source": "Uploaded" if label.startswith("uploaded") else "Synthetic"})
        tops.append(df.nlargest(3, "risk_score")[["record_id", "risk_score", "severity", "recommended_action"]].assign(use_case=USECASES[k]["nav"]))
    top = pd.concat(tops).sort_values("risk_score", ascending=False, kind="stable").head(12)
    return pd.DataFrame(rows), top[["use_case", "record_id", "risk_score", "severity", "recommended_action"]]


def summary_text(table):
    urgent = table["high"] + table["critical"]
    rate = urgent / table["records"]
    lead = table.loc[rate.idxmax()]
    return f"{int(table['records'].sum()):,} records were scored across ten use cases. {int(urgent.sum())} are High or Critical, including {int(table['critical'].sum())} Critical. {lead['use_case']} has the largest share of urgent records at {rate.max():.0%}. Start with the Critical items, confirm that sensitive requests are held for verification, then close the control gaps listed in each use case."


def summary_blocks(table, top):
    return [
        ("h1", "Executive summary"), ("p", summary_text(table)),
        ("table", ["Use case", "Records", "Low", "Medium", "High", "Critical", "Average"], [[f"{r.number}. {r.use_case}", str(r.records), str(r.low), str(r.medium), str(r.high), str(r.critical), f"{r.average_score:.1f}"] for r in table.itertuples()], [3.4, 0.9, 0.7, 0.9, 0.7, 0.9, 0.9]),
        ("h2", "Highest risks"), ("table", ["Use case", "Record", "Score", "Severity", "Recommended action"], [[r.use_case, clean_text(r.record_id), f"{r.risk_score:.1f}", r.severity, r.recommended_action] for r in top.itertuples()], [2.3, 0.9, 0.7, 0.9, 3]),
        ("h2", "Solution architecture"), ("img", architecture_png(), ["Sources feed analysis, analysis feeds the decision, and the decision drives the response. The audit trail records every stage."]),
        ("h2", "Defensive controls"), ("table", ["Control", "What to do", "Why it helps"], CONTROLS, [1.4, 2.4, 2.4]),
        ("h2", "Technologies"), ("table", ["Technology", "Purpose", "State in this application"], TECH, [1.4, 2.6, 2.2]),
        ("h2", "Who benefits"), ("table", ["Organization", "What it protects"], CUSTOMERS, [1.4, 4]),
    ]


def dashboard_page():
    st.header("Executive Security Dashboard")
    with st.spinner("Scoring all ten use cases"):
        table, top = everything()
    a, b, c, d = st.columns(4)
    a.metric("Records scored", f"{int(table['records'].sum()):,}")
    b.metric("Critical", int(table["critical"].sum()))
    c.metric("High", int(table["high"].sum()))
    d.metric("Use cases", len(table))
    dashboard_data_bar()
    names = ["Executive view", "Architecture and controls", "Who benefits"] + (["Reports"] if can("export") else [])
    tabs = st.tabs(names)
    with tabs[0]:
        st.info(summary_text(table))
        fig = go.Figure([go.Bar(y=table["use_case"][::-1], x=table[s.lower()][::-1], name=s, orientation="h", marker=dict(color=SEV_COLOR[s], line=dict(width=1, color="white"))) for s in SEVERITIES])
        fig.update_layout(barmode="stack")
        chart(fig, "Severity by use case", "Records", key="dash1", height=500)
        st.subheader("Highest risks")
        html_table(["Use case", "Record", "Score", "Severity", "Recommended action"], [[r.use_case, defang(r.record_id), f"{r.risk_score:.1f}", r.severity, r.recommended_action] for r in top.itertuples()], [27, 11, 9, 11, 42])
        st.subheader("All use cases")
        st.dataframe(table.rename(columns=pretty), hide_index=True, height=390)
    with tabs[1]:
        st.image(architecture_png(), width="stretch")
        st.subheader("Defensive controls")
        html_table(["Control", "What to do", "Why it helps"], CONTROLS, [24, 38, 38])
        st.subheader("Technologies and their state in this application")
        html_table(["Technology", "Purpose", "State"], TECH, [22, 45, 33])
        st.subheader("Possible integrations")
        st.write("Microsoft Defender, Microsoft Entra ID, Splunk, CrowdStrike, Palo Alto Networks and similar enterprise platforms. None is connected in this version.")
        st.warning("This application is the analyst interface. Real enforcement needs secure connections to email gateways, identity platforms, web proxies, SIEM and SOAR systems, and uploads should be handled in a controlled environment.")
    with tabs[2]:
        html_table(["Organization", "What it protects"], CUSTOMERS, [32, 68])
    if can("export"):
      with tabs[3]:
        s = st.session_state
        export_panel("Executive_Summary", lambda: (summary_blocks(table, top), meta_lines("current data in every use case", s.role)), table, hashlib.sha256((table.to_csv() + top.to_csv()).encode()).hexdigest())


def config_page():
    s = st.session_state
    st.header("Security Configuration and Reports")
    tabs = st.tabs(["Combined report", "Weights and thresholds", "Protected domains and data", "Roles", "Audit trail"])
    with tabs[0]:
        chosen = st.multiselect("Use cases to include", KEYS, default=KEYS, format_func=lambda k: USECASES[k]["nav"])
        lists = st.checkbox("Include the record lists", value=False)
        table, top = everything()

        def build():
            blocks = summary_blocks(table, top)
            for k in chosen:
                _, label, (df, _, pts, why) = active(k)
                spot = int(s.chosen.get(k, 0))
                blocks += usecase_blocks(k, df, pts, why, spot if spot < len(df) else 0, s.weights[k], s.limits, label, lists)
            return blocks, meta_lines("current data in every use case", s.role)

        sig = str((chosen, lists, s.weights, s.limits, s.protected, s.seed, sorted(s.chosen.items()))) + table.to_csv() + top.to_csv()
        export_panel("Combined", build, table, hashlib.sha256(sig.encode()).hexdigest())
        st.caption("A report with all ten use cases takes longer to prepare than a single one.")
    locked = not can("configure")
    if locked:
        for t in tabs[1:3]:
            t.info("Only the Administrator role can change settings.")
    with tabs[1]:
        k = st.selectbox("Use case", KEYS, format_func=lambda x: USECASES[x]["nav"], key="cfg_key")
        with st.form(f"weights_{k}"):
            st.write("Enter any positive values. They are scaled so the total is 100.")
            new = [st.number_input(f[0], 0.0, 100.0, float(w), 1.0, key=f"wt_{k}_{i}", disabled=locked) for i, (f, w) in enumerate(zip(USECASES[k]["factors"], s.weights[k]))]
            a, b = st.columns(2)
            save, reset = a.form_submit_button("Save weights", type="primary", disabled=locked), b.form_submit_button("Restore proposed weights", disabled=locked)
        if save and sum(new) > 0:
            s.weights[k] = new
            audit("Weights changed", f"{k}: {new}")
            st.rerun()
        elif save:
            st.error("At least one weight must be above zero.")
        if reset:
            s.weights[k] = [float(f[1]) for f in USECASES[k]["factors"]]
            for i in range(len(new)):
                s.pop(f"wt_{k}_{i}", None)
            audit("Weights restored", k)
            st.rerun()
        with st.form("limits"):
            st.write("Score at which each severity band starts")
            c = st.columns(3)
            lim = [c[i].number_input(SEVERITIES[i + 1], 1, 100, int(s.limits[i]), key=f"lim_{i}", disabled=locked) for i in range(3)]
            if st.form_submit_button("Save thresholds", disabled=locked):
                if lim[0] < lim[1] < lim[2]:
                    s.limits = lim
                    audit("Thresholds changed", str(lim))
                    st.rerun()
                st.error("Medium must be lower than High, and High lower than Critical.")
    with tabs[2]:
        with st.form("domains"):
            text = st.text_area("Protected domains, one per line", "\n".join(s.protected), disabled=locked, help="Lookalike checks compare links with these names. Put your own domains here before analyzing your own data.")
            seed = st.number_input("Synthetic data seed", 1, 9999, int(s.seed), disabled=locked, help="A different number creates a different set of synthetic records.")
            if st.form_submit_button("Save", type="primary", disabled=locked):
                names = sorted({base_domain(host_of(t.strip())) for t in text.splitlines() if t.strip()} - {""})
                if names:
                    s.protected, s.seed = names, int(seed)
                    s.chosen = {}
                    audit("Domains or seed changed", f"{names}, seed {seed}")
                    st.rerun()
                st.error("Enter at least one domain.")
        st.caption("The registered domain is found with a simple rule. For unusual country endings, use a public suffix list in production.")
    with tabs[3]:
        html_table(["Permission"] + list(ROLES), [[label] + ["Yes" if name in allowed else "No" for allowed in ROLES.values()] for name, label in PERMISSIONS], [34] + [16.5] * len(ROLES))
        st.warning("The role switch in the left panel demonstrates RBAC. It is not a sign in. Connect an identity platform before real use.")
    with tabs[4]:
        if audit_ok(s.audit):
            st.success("Audit chain checked. Every entry matches the one before it.")
        else:
            st.error("The audit chain is broken. An entry was changed.")
        log = pd.DataFrame(s.audit)[::-1]
        st.dataframe(log.rename(columns=pretty), hide_index=True, height=420)
        if can("export"):
            st.download_button("Download audit trail as CSV", to_csv(log), "KNet_audit_trail.csv", "text/csv")
        st.caption("Entries last for this session. Send them to write protected storage in production.")


def move(source):
    choice = st.session_state.get(source)
    if choice:
        st.session_state.page = choice


def main():
    st.config.set_option("theme.primaryColor", BLUE)
    st.set_page_config(page_title=APP_NAME, layout="wide", initial_sidebar_state="auto")
    init_state()
    s = st.session_state
    st.html(CSS + f"<p class='knet-title'>{APP_NAME}</p><p class='knet-by'>{APP_BYLINE}</p><div class='knet-rule'></div>")
    with st.sidebar:
        st.selectbox("Role", list(ROLES), index=3, key="role", help="Demonstrates role based access", on_change=role_changed)
        pages = allowed_pages()
        if s.page not in pages:
            s.page = "dash"
        s.nav_side = s.page
        st.radio("Navigation", pages, format_func=lambda k: PAGES[k][0], key="nav_side", on_change=move, args=("nav_side",))
        role_panel()
        st.caption("Developed by Randy Singh, Kalsnet Consulting Group")
    if s.page == "dash":
        dashboard_page()
    elif s.page == "config":
        config_page()
    else:
        usecase_page(s.page)


if __name__ == "__main__":
    main()
