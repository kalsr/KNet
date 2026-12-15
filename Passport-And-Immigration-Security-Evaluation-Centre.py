


# Passport and Immigration Security Evaluation Centre.

# Defensive use only. The application scores records that describe security
# settings and events. It reads them from synthetic generators, CSV uploads or
# read only connectors. It never scans, attacks or changes a monitored system.

import hashlib
import hmac
import io
import json
import os
import random
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Passport Security Evaluation Centre", layout="wide")

LEVELS = ["Critical", "High", "Medium", "Low"]
COLOURS = ["#b71c1c", "#ef6c00", "#f9a825", "#2e7d32"]
BLUE = "#0b3d91"
YES_NO = ["Yes", "No"]
# Column names that would mean personal data is being uploaded
BLOCKED_WORDS = ["passport number", "full name", "first name", "last name",
                 "birth", "fingerprint", "photo", "address", "email", "phone"]


def level(score):
    if score >= 70:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 25:
        return "Medium"
    return "Low"


def pick(rng, chance_yes):
    return "Yes" if rng.random() < chance_yes else "No"


# ---------------------------------------------------------------- synthetic data
def make_api(n, rng):
    names = ["Get Visa Application", "List Applicants", "Approve Visa", "Upload Document",
             "Search Traveller", "Update Watchlist", "Get Passport Record", "Email Log"]
    systems = ["Visa Portal", "Passport Office", "Border Control"]
    return pd.DataFrame([{
        "API ID": f"API{i:03d}", "API Name": rng.choice(names), "System": rng.choice(systems),
        "Authentication Required": pick(rng, .75), "Object Level Check": pick(rng, .6),
        "Function Level Check": pick(rng, .65), "Server Side Session Check": pick(rng, .7),
        "Rate Limit Enabled": pick(rng, .55), "Internet Facing": pick(rng, .7),
        "Sensitive Data Returned": pick(rng, .75), "Daily Requests": rng.randint(50, 20000),
    } for i in range(1, n + 1)])


def make_zero(n, rng):
    roles = ["Visa Officer", "Border Officer", "Contractor", "Administrator"]
    return pd.DataFrame([{
        "Request ID": f"REQ{i:03d}", "User Role": rng.choice(roles),
        "Multi Factor Verified": pick(rng, .7), "Device Compliant": pick(rng, .7),
        "Network Segment Verified": pick(rng, .65), "Least Privilege Applied": pick(rng, .6),
        "Continuous Monitoring": pick(rng, .65), "Data Encrypted": pick(rng, .85),
        "Access Decision": "Allowed" if rng.random() < .8 else "Denied",
    } for i in range(1, n + 1)])


def make_db(n, rng):
    rows = []
    for i in range(1, n + 1):
        normal = rng.randint(20, 120)
        ratio = rng.choice([0.8, 1.0, 1.1, 1.3, 2.0, 3.5, 6.0])
        rows.append({
            "Account ID": f"ACC{i:03d}",
            "Account Type": rng.choice(["Employee", "Service", "Contractor", "Administrator"]),
            "Records Accessed Today": int(normal * ratio), "Normal Daily Records": normal,
            "Privileged Access": pick(rng, .35), "Multi Factor Enabled": pick(rng, .7),
            "Encryption At Rest": pick(rng, .8), "Audit Logging": pick(rng, .75),
            "Days Since Access Review": rng.randint(5, 300),
        })
    return pd.DataFrame(rows)


ROLE_RULES = {
    "Visa Clerk": ["View Application", "Submit Visa"],
    "Visa Supervisor": ["View Application", "Approve Visa"],
    "Border Officer": ["View Application", "View Watchlist"],
    "Contractor": ["View System Health"],
    "Administrator": ["Manage Users", "View System Health"],
}
PERMISSIONS = ["View Application", "Submit Visa", "Approve Visa", "View Watchlist",
               "Edit Watchlist", "Export Records", "Manage Users", "View System Health"]


def make_rbac(n, rng):
    rows, people = [], {}
    for i in range(1, n + 1):
        uid = f"USR{rng.randint(1, max(3, n // 3)):03d}"
        if uid not in people:
            people[uid] = (rng.choice(list(ROLE_RULES)),
                           "Active" if rng.random() < .85 else "Left Organisation")
        role, status = people[uid]
        permission = rng.choice(ROLE_RULES[role]) if rng.random() < .7 else rng.choice(PERMISSIONS)
        rows.append({"Assignment ID": f"ASG{i:03d}", "User ID": uid, "Role": role,
                     "Permission": permission, "Employment Status": status,
                     "Days Since Last Use": rng.randint(0, 250)})
    return pd.DataFrame(rows)


def make_exposure(n, rng):
    stores = ["Visa Database", "Passport Scan Archive", "Biometric Store",
              "Backup Storage", "Email Log", "Test Database"]
    rows = []
    for i in range(1, n + 1):
        rows.append({
            "Store ID": f"DST{i:03d}", "Data Store": rng.choice(stores),
            "Record Count": rng.randint(1000, 500000), "Contains Biometrics": pick(rng, .3),
            "Contains Passport Data": pick(rng, .7), "Publicly Reachable": pick(rng, .25),
            "Encrypted": pick(rng, .75), "Masked": pick(rng, .5),
            "Retention Years": rng.randint(1, 15), "Required Retention Years": rng.choice([5, 7, 10]),
        })
    return pd.DataFrame(rows)


def make_siem(n, rng):
    rows = []
    for i in range(1, n + 1):
        attack = rng.random() < .25
        rows.append({
            "Event ID": f"EVT{i:03d}", "Day": rng.randint(1, 7),
            "Hour": rng.choice([0, 1, 2, 3, 23]) if attack else rng.randint(7, 19),
            "Account ID": f"ACC{rng.randint(1, 12):03d}",
            "Event Type": rng.choice(["Login", "Record View", "Record Export", "Visa Decision"]),
            "Failed Logins": rng.randint(3, 15) if attack else rng.randint(0, 2),
            "Records Requested": rng.randint(80, 900) if attack else rng.randint(1, 40),
            "Sequential Record Requests": pick(rng, .7 if attack else .03),
            "New Location": pick(rng, .6 if attack else .05),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- scoring
def finish(df, scores, findings):
    out = df.copy()
    out["Risk Score"] = [round(float(min(100, s)), 1) for s in scores]
    out["Risk Level"] = out["Risk Score"].map(level)
    out["Findings"] = [", ".join(f) if f else "No finding" for f in findings]
    return out


API_WEIGHTS = {"Authentication Required": (30, "Missing authentication"),
               "Object Level Check": (25, "Broken object level authorisation"),
               "Function Level Check": (20, "Broken function level authorisation"),
               "Server Side Session Check": (15, "Login trusted to the browser"),
               "Rate Limit Enabled": (10, "No rate limit")}


def score_api(df, _):
    scores, finds = [], []
    for _, r in df.iterrows():
        gap = sum(w for k, (w, _) in API_WEIGHTS.items() if r[k] == "No")
        exposure = 1.0 if r["Internet Facing"] == "Yes" else 0.6
        data = 1.0 if r["Sensitive Data Returned"] == "Yes" else 0.5
        scores.append(gap * exposure * data)
        finds.append([f for k, (_, f) in API_WEIGHTS.items() if r[k] == "No"])
    return finish(df, scores, finds)


ZERO_WEIGHTS = {"Multi Factor Verified": (25, "Identity not verified"),
                "Device Compliant": (20, "Device not compliant"),
                "Network Segment Verified": (15, "Network not verified"),
                "Least Privilege Applied": (20, "Excess privilege"),
                "Continuous Monitoring": (10, "Not monitored"),
                "Data Encrypted": (10, "Data not encrypted")}


def score_zero(df, _):
    scores, finds, comp = [], [], []
    for _, r in df.iterrows():
        c = sum(w for k, (w, _) in ZERO_WEIGHTS.items() if r[k] == "Yes")
        f = [t for k, (_, t) in ZERO_WEIGHTS.items() if r[k] == "No"]
        if r["Access Decision"] == "Allowed":
            risk = 100 - c
            if c < 70:
                f.append("Policy violation")
        else:
            risk = (100 - c) * 0.3
        comp.append(c)
        scores.append(risk)
        finds.append(f)
    out = finish(df, scores, finds)
    out.insert(len(df.columns), "Compliance Score", comp)
    return out


def score_db(df, _):
    scores, finds, ratios = [], [], []
    for _, r in df.iterrows():
        ratio = r["Records Accessed Today"] / max(1, r["Normal Daily Records"])
        points = min(40, max(0, (ratio - 1) * 10))
        f = ["Unusual record volume"] if ratio >= 2 else []
        for bad, weight, text in [
            (r["Privileged Access"] == "Yes" and r["Multi Factor Enabled"] == "No", 25,
             "Privileged account without multi factor"),
            (r["Encryption At Rest"] == "No", 10, "Database not encrypted"),
            (r["Audit Logging"] == "No", 15, "No audit log"),
            (r["Days Since Access Review"] > 90, 10, "Access review overdue")]:
            if bad:
                points += weight
                f.append(text)
        ratios.append(round(ratio, 2))
        scores.append(points)
        finds.append(f)
    out = finish(df, scores, finds)
    out.insert(len(df.columns), "Volume Ratio", ratios)
    return out


def score_rbac(df, _):
    held = df.groupby("User ID")["Permission"].apply(set).to_dict()
    scores, finds = [], []
    for _, r in df.iterrows():
        points, f = 0, []
        both = {"Submit Visa", "Approve Visa"}
        for bad, weight, text in [
            (r["Permission"] not in ROLE_RULES.get(r["Role"], []), 40, "Permission outside role"),
            (r["Employment Status"] != "Active", 35, "Departed user still has access"),
            (r["Permission"] in both and both <= held[r["User ID"]], 15,
             "Separation of duties conflict"),
            (r["Days Since Last Use"] > 90, 10, "Unused permission")]:
            if bad:
                points += weight
                f.append(text)
        scores.append(points)
        finds.append(f)
    return finish(df, scores, finds)


def score_exposure(df, _):
    scores, finds, likes, at_risk = [], [], [], []
    for _, r in df.iterrows():
        like, f = 0.10, []
        for bad, weight, text in [
            (r["Publicly Reachable"] == "Yes", 0.50, "Publicly reachable"),
            (r["Encrypted"] == "No", 0.20, "Not encrypted"),
            (r["Masked"] == "No", 0.10, "Not masked"),
            (r["Retention Years"] > r["Required Retention Years"], 0.10, "Kept too long")]:
            if bad:
                like += weight
                f.append(text)
        sens = 5 if r["Contains Biometrics"] == "Yes" else 4 if r["Contains Passport Data"] == "Yes" else 2
        likes.append(round(like, 2))
        at_risk.append(int(round(r["Record Count"] * like)))
        scores.append(100 * like * sens / 5)
        finds.append(f)
    out = finish(df, scores, finds)
    out.insert(len(df.columns), "Likelihood", likes)
    out.insert(len(df.columns) + 1, "Weighted Records At Risk", at_risk)
    return out


def score_siem(df, opt):
    scores, finds = [], []
    for _, r in df.iterrows():
        points, f = 0, []
        for bad, weight, text in [
            (r["Failed Logins"] >= opt["fail"], 30, "Password guessing"),
            (r["Records Requested"] >= opt["bulk"], 30, "Bulk record access"),
            (r["Sequential Record Requests"] == "Yes", 25, "Record enumeration pattern"),
            (r["Hour"] < 6 or r["Hour"] >= 22, 10, "Outside working hours"),
            (r["New Location"] == "Yes", 15, "New location")]:
            if bad:
                points += weight
                f.append(text)
        scores.append(points)
        finds.append(f)
    out = finish(df, scores, finds)
    out["Alert"] = ["Yes" if s >= opt["alert"] else "No" for s in out["Risk Score"]]
    return out


# ---------------------------------------------------------------- module catalogue
def dot(*steps):
    nodes = "".join(f'n{i} [label="{s}"];' for i, s in enumerate(steps))
    edges = "".join(f"n{i} -> n{i + 1};" for i in range(len(steps) - 1))
    return ('digraph { rankdir=TB; node [shape=box, style="rounded,filled", fillcolor="#e3edfb", '
            f'color="{BLUE}", fontname="Arial"]; {nodes} {edges} }}')


MODULES = {
    "API Security": dict(
        key="api", make=make_api, score=score_api, id="API ID", chart="System",
        how="Each record describes one application interface. The app checks five protections and "
            "adds points for every protection that is missing. The total is reduced for internal "
            "interfaces and for interfaces that return no sensitive data.",
        solution="Require login on every interface. Check on the server that the caller may see the "
                 "exact record and perform the exact action. Never trust role values sent by the "
                 "browser. Limit request rates.",
        benefits="Stops anonymous access, stops one user reading another record and slows mass copying.",
        diagram=dot("Caller sends request", "Is the caller logged in", "May the caller see this record",
                    "May the caller do this action", "Is the request rate acceptable", "Return only needed data"),
        fields=[("API ID", "Unique reference", "Track each interface"),
                ("API Name", "Purpose of the interface", "Helps owners find it"),
                ("System", "Owning system", "Groups risk by system"),
                ("Authentication Required", "Yes or No", "Detects anonymous access"),
                ("Object Level Check", "Yes or No", "Detects access to other people records"),
                ("Function Level Check", "Yes or No", "Detects staff actions open to others"),
                ("Server Side Session Check", "Yes or No", "Detects login trusted to the browser"),
                ("Rate Limit Enabled", "Yes or No", "Detects room for mass copying"),
                ("Internet Facing", "Yes or No", "Public interfaces are easier to reach"),
                ("Sensitive Data Returned", "Yes or No", "Raises the impact"),
                ("Daily Requests", "Number of calls", "Context for review order. Not scored")],
        formulas=[("Control Gap", "Add 30 for no authentication, 25 for no object check, 20 for no "
                   "function check, 15 for no server session check and 10 for no rate limit."),
                  ("Risk Score", "Control Gap multiplied by Exposure Factor multiplied by Data Factor. "
                   "Exposure Factor is 1.0 when internet facing, otherwise 0.6. Data Factor is 1.0 "
                   "when sensitive data is returned, otherwise 0.5.")],
        example="Gap 55, internet facing and sensitive gives 55 multiplied by 1.0 multiplied by 1.0, "
                "which equals 55, a High risk."),
    "Zero Trust Compliance": dict(
        key="zero", make=make_zero, score=score_zero, id="Request ID", chart="User Role",
        how="Zero Trust means no request is trusted only because of where it comes from. Each request "
            "is checked against six controls. An allowed request with weak controls is a violation.",
        solution="Use multi factor login, managed devices, network segments, least privilege, "
                 "continuous monitoring and encryption. Deny when compliance is below 70.",
        benefits="A stolen password alone is not enough and movement between systems is limited.",
        diagram=dot("Access request", "Verify identity", "Verify device and network",
                    "Apply least privilege", "Policy engine allows or denies", "Monitor continuously"),
        fields=[("Request ID", "Unique reference", "Track each decision"),
                ("User Role", "Job of the requester", "Shows which groups are weak"),
                ("Multi Factor Verified", "Yes or No", "Proves identity"),
                ("Device Compliant", "Yes or No", "Proves the device is safe"),
                ("Network Segment Verified", "Yes or No", "Limits movement"),
                ("Least Privilege Applied", "Yes or No", "Limits damage"),
                ("Continuous Monitoring", "Yes or No", "Detects change after login"),
                ("Data Encrypted", "Yes or No", "Protects data in transit"),
                ("Access Decision", "Allowed or Denied", "Shows if policy was enforced")],
        formulas=[("Compliance Score", "Add 25 for multi factor, 20 for device, 15 for network, 20 for "
                   "least privilege, 10 for monitoring and 10 for encryption. Maximum 100."),
                  ("Risk Score", "For an allowed request, 100 minus Compliance Score. For a denied "
                   "request, the same result multiplied by 0.3, because the request was stopped.")],
        example="Compliance 55 and allowed gives 100 minus 55, which equals 45. It is also a violation."),
    "Passport Database Access": dict(
        key="db", make=make_db, score=score_db, id="Account ID", chart="Account Type",
        how="Each record describes one account on the passport database. The app compares today with "
            "normal use and checks protections around the account.",
        solution="Set query limits, require multi factor for privileged accounts, encrypt data, keep "
                 "audit logs and review access every 90 days.",
        benefits="Finds bulk copying early and gives evidence for investigations.",
        diagram=dot("Account signs in", "Database gateway", "Compare volume with normal",
                    "Encrypted passport database", "Audit log", "Access review"),
        fields=[("Account ID", "Unique reference", "Accountability"),
                ("Account Type", "Employee, Service, Contractor or Administrator", "Compare groups"),
                ("Records Accessed Today", "Number", "Measures current activity"),
                ("Normal Daily Records", "Number", "Baseline for comparison"),
                ("Privileged Access", "Yes or No", "Privileged accounts do more harm"),
                ("Multi Factor Enabled", "Yes or No", "Protects the login"),
                ("Encryption At Rest", "Yes or No", "Protects stored data"),
                ("Audit Logging", "Yes or No", "Allows tracing"),
                ("Days Since Access Review", "Number", "Finds stale access")],
        formulas=[("Volume Ratio", "Records Accessed Today divided by Normal Daily Records."),
                  ("Volume Points", "Volume Ratio minus 1, multiplied by 10. Never below 0 or above 40."),
                  ("Risk Score", "Volume Points plus 25 for privileged without multi factor, 10 for no "
                   "encryption, 15 for no logging and 10 for review older than 90 days. Maximum 100.")],
        example="Today 300 and normal 100 gives ratio 3 and 20 volume points. No logging adds 15, "
                "so the score is 35."),
    "RBAC Weaknesses": dict(
        key="rbac", make=make_rbac, score=score_rbac, id="Assignment ID", chart="Role",
        how="RBAC means role based access control. Each permission held by a user is compared with "
            "the approved list for the role. The app also finds departed users, unused permissions "
            "and users who can both submit and approve a visa.",
        solution="Define a small set of roles, remove extra permissions, disable departed users on "
                 "the same day and separate submit from approve.",
        benefits="Reduces insider fraud and limits what a stolen account can do.",
        diagram=dot("User", "Assigned role", "Approved permissions for role",
                    "Compare with permissions held", "Remove excess access"),
        fields=[("Assignment ID", "Unique reference", "One row for each permission held"),
                ("User ID", "Pseudonym of the user", "Finds conflicts across rows"),
                ("Role", "Job role", "Selects the approved list"),
                ("Permission", "Action allowed", "Compared with the approved list"),
                ("Employment Status", "Active or Left Organisation", "Finds orphan access"),
                ("Days Since Last Use", "Number", "Finds unneeded access")],
        formulas=[("Risk Score", "Add 40 for permission outside role, 35 for departed user, 15 for "
                   "submit and approve conflict and 10 for no use in over 90 days. Maximum 100.")],
        example="An extra permission held by a departed user gives 40 plus 35, which equals 75, Critical."),
    "Data Exposure Risk": dict(
        key="exp", make=make_exposure, score=score_exposure, id="Store ID", chart="Data Store",
        how="Each record describes one data store. The app estimates how likely exposure is and how "
            "harmful it would be.",
        solution="Remove public access, encrypt, mask data in test systems and delete data that is "
                 "past its retention period.",
        benefits="Less data is exposed and a breach causes less harm.",
        diagram=dot("Data collected", "Classify sensitivity", "Encrypt and mask",
                    "Restrict network access", "Delete after retention period"),
        fields=[("Store ID", "Unique reference", "Track each store"),
                ("Data Store", "Kind of store", "Groups the risk"),
                ("Record Count", "Number of records", "Shows scale"),
                ("Contains Biometrics", "Yes or No", "Biometrics cannot be replaced"),
                ("Contains Passport Data", "Yes or No", "Identity fraud risk"),
                ("Publicly Reachable", "Yes or No", "Largest cause of exposure here"),
                ("Encrypted", "Yes or No", "Protects stolen copies"),
                ("Masked", "Yes or No", "Hides values from viewers"),
                ("Retention Years", "Number", "Age of the data held"),
                ("Required Retention Years", "Number", "Policy limit")],
        formulas=[("Likelihood", "Start at 0.10. Add 0.50 if public, 0.20 if not encrypted, 0.10 if "
                   "not masked and 0.10 if kept too long."),
                  ("Sensitivity", "5 for biometrics, otherwise 4 for passport data, otherwise 2."),
                  ("Risk Score", "100 multiplied by Likelihood multiplied by Sensitivity divided by 5."),
                  ("Weighted Records At Risk", "Record Count multiplied by Likelihood. This is a "
                   "ranking aid and not a prediction.")],
        example="Likelihood 0.60 and sensitivity 4 gives 100 multiplied by 0.60 multiplied by 4 divided "
                "by 5, which equals 48."),
    "SIEM Threat Detection": dict(
        key="siem", make=make_siem, score=score_siem, id="Event ID", chart="Event Type",
        how="SIEM means security information and event management. It collects logs and applies rules. "
            "The app scores each event with five rules and raises an alert at the chosen threshold.",
        solution="Send interface, login and database logs to a SIEM, tune thresholds and give every "
                 "alert an owner and a response plan.",
        benefits="Attacks are noticed in minutes or hours instead of months.",
        diagram=dot("System logs", "SIEM collects logs", "Detection rules", "Alert score",
                    "Analyst investigates", "Contain and recover"),
        fields=[("Event ID", "Unique reference", "Track each event"),
                ("Day", "Day 1 to 7", "Shows the trend"),
                ("Hour", "0 to 23", "Finds activity outside working hours"),
                ("Account ID", "Pseudonym of the account", "Links events"),
                ("Event Type", "Kind of action", "Context for the analyst"),
                ("Failed Logins", "Number", "Finds password guessing"),
                ("Records Requested", "Number", "Finds bulk copying"),
                ("Sequential Record Requests", "Yes or No", "Finds walking through record numbers"),
                ("New Location", "Yes or No", "Finds possible stolen accounts")],
        formulas=[("Risk Score", "Add 30 for failed logins at or above the limit, 30 for records at or "
                   "above the limit, 25 for sequential requests, 10 for hour before 6 or from 22 and "
                   "15 for new location. Maximum 100."),
                  ("Alert", "Yes when Risk Score is at or above the alert threshold.")],
        example="Bulk access, sequential requests and a night hour give 30 plus 25 plus 10, which equals 65."),
}

ACTIONS = {
    "Missing authentication": ("Require login on the interface", 3, 5, 90),
    "Broken object level authorisation": ("Check record ownership on the server", 8, 5, 85),
    "Broken function level authorisation": ("Enforce role checks for each action", 6, 5, 85),
    "Login trusted to the browser": ("Move session checks to the server", 6, 5, 90),
    "No rate limit": ("Add request limits", 2, 3, 60),
    "Identity not verified": ("Enforce multi factor login", 4, 5, 85),
    "Device not compliant": ("Allow managed devices only", 10, 3, 70),
    "Network not verified": ("Segment the network", 15, 4, 65),
    "Excess privilege": ("Apply least privilege", 5, 4, 80),
    "Not monitored": ("Enable continuous monitoring", 5, 4, 60),
    "Data not encrypted": ("Encrypt data in transit", 3, 4, 80),
    "Policy violation": ("Deny requests below the compliance limit", 4, 5, 80),
    "Unusual record volume": ("Set query limits and investigate", 3, 5, 70),
    "Privileged account without multi factor": ("Require multi factor for administrators", 2, 5, 90),
    "Database not encrypted": ("Encrypt the database", 7, 4, 75),
    "No audit log": ("Turn on audit logging", 2, 4, 60),
    "Access review overdue": ("Complete the access review", 2, 3, 60),
    "Permission outside role": ("Remove the extra permission", 1, 4, 95),
    "Departed user still has access": ("Disable the account", 1, 5, 95),
    "Separation of duties conflict": ("Split submit and approve", 3, 4, 90),
    "Unused permission": ("Remove unused access", 1, 2, 80),
    "Publicly reachable": ("Remove public access", 2, 5, 90),
    "Not encrypted": ("Encrypt stored data", 7, 4, 75),
    "Not masked": ("Mask sensitive values", 5, 3, 60),
    "Kept too long": ("Delete data past retention", 4, 3, 80),
    "Password guessing": ("Lock account after repeated failures", 1, 4, 85),
    "Bulk record access": ("Block bulk access and investigate", 2, 5, 75),
    "Record enumeration pattern": ("Use random record references and check ownership", 8, 5, 80),
    "Outside working hours": ("Require approval outside working hours", 3, 2, 50),
    "New location": ("Request extra login verification", 2, 3, 70),
}

DEFAULT_OPTIONS = {"fail": 5, "bulk": 100, "alert": 50}
DEFAULT_ROWS = 25
DEFAULT_SEED = 7


def synthetic(name, rows=DEFAULT_ROWS, seed=DEFAULT_SEED):
    return MODULES[name]["make"](rows, random.Random(f"{seed} {name}"))


# ---------------------------------------------------------------- settings
MODE = os.environ.get("APP_MODE", "demo").strip().lower()
PRODUCTION = MODE == "production"
DB_PATH = os.environ.get("APP_DB", "evaluation_centre.db")
MAX_ROWS = 50000
ENVIRONMENTS = ["On Premise", "Cloud"]
CLASSES = ["Public", "Internal", "Confidential", "Restricted"]
RANK = {"Viewer": 1, "Analyst": 2, "Administrator": 3}
STATUSES = ["Open", "In Progress", "Done", "Risk Accepted"]
# Values that look like an email address or a passport number
PERSONAL_VALUE = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}|\b[A-Z]{1,2}[0-9]{6,9}\b")


def secret(name, default=None):
    try:
        return st.secrets[name]
    except (KeyError, FileNotFoundError):
        return default


def can(role):
    return RANK.get(st.session_state.get("role"), 0) >= RANK[role]


def actor():
    return st.session_state.get("actor", "demo user")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- storage and audit
def database():
    con = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, time TEXT, user TEXT,
            event TEXT, detail TEXT, previous TEXT, seal TEXT);
        CREATE TABLE IF NOT EXISTS tracker (finding TEXT PRIMARY KEY, status TEXT, owner TEXT,
            due TEXT, note TEXT, updated_by TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS history (time TEXT, evaluation TEXT, fingerprint TEXT,
            records INTEGER, average REAL, serious INTEGER);
    """)
    return con


def seal(parts):
    key = os.environ.get("AUDIT_KEY", "demonstration key").encode()
    return hmac.new(key, json.dumps(parts).encode(), hashlib.sha256).hexdigest()


def audit(event, detail=""):
    with closing(database()) as con:
        con.execute("BEGIN IMMEDIATE")
        last = con.execute("SELECT seal FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        parts = [now(), actor(), event, detail, last[0] if last else ""]
        con.execute("INSERT INTO audit (time, user, event, detail, previous, seal) "
                    "VALUES (?, ?, ?, ?, ?, ?)", (*parts, seal(parts)))
        con.execute("COMMIT")


def audit_intact():
    previous = ""
    with closing(database()) as con:
        for row in con.execute("SELECT time, user, event, detail, previous, seal "
                               "FROM audit ORDER BY id"):
            if row[4] != previous or not hmac.compare_digest(row[5], seal(list(row[:5]))):
                return False
            previous = row[5]
    return True


def safe_csv(df):
    """Stop spreadsheet programs from running text as a formula."""
    out = df.copy()
    for col in out.columns:
        if not pd.api.types.is_numeric_dtype(out[col]):
            out[col] = out[col].map(
                lambda v: "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v)
    return out.to_csv(index=False)


def download(label, df, filename, key):
    if PRODUCTION and not can("Analyst"):
        return
    st.download_button(label, safe_csv(df), filename, "text/csv", key=key,
                       on_click=audit, args=("Download", filename))


# ---------------------------------------------------------------- sign in
def require_login():
    """Production only. Company sign in through OpenID Connect, then a role."""
    missing = [k for k in ("AUDIT_KEY", "MASK_KEY") if len(os.environ.get(k, "")) < 32]
    if missing or secret("auth") is None:
        st.error("Production settings are incomplete. Check the audit key, the masking key and the "
                 "sign in section described in the read me file.")
        st.stop()
    if not st.user.is_logged_in:
        st.info("Sign in with your company account to continue.")
        st.button("Sign in", on_click=st.login)
        st.stop()
    email = str(st.user.get("email", "")).lower()
    roles = secret("roles", {})
    role = next((r for r in ("Administrator", "Analyst", "Viewer")
                 if email in [e.lower() for e in roles.get(r, [])]), None)
    st.sidebar.button("Sign out", on_click=st.logout)
    st.session_state["actor"] = email
    if role is None:
        audit("Access denied", "No role assigned")
        st.error("Your account has no role for this application.")
        st.stop()
    st.session_state["role"] = role
    if not st.session_state.get("signed_in"):
        st.session_state["signed_in"] = True
        audit("Sign in", role)
    st.sidebar.caption(f"Signed in as {role}")


# ---------------------------------------------------------------- read only connectors
def pseudonym(value, key):
    return "M" + hmac.new(key.encode(), str(value).encode(), hashlib.sha256).hexdigest()[:12].upper()


def read_source(cfg):
    kind = cfg["type"]
    if kind == "rest":
        url = urlparse(cfg["url"])
        if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"):
            raise ValueError("The connector address must use https.")
        headers = {}
        if cfg.get("token_env"):
            headers["Authorization"] = "Bearer " + os.environ[cfg["token_env"]]
        reply = requests.get(cfg["url"], headers=headers, timeout=30, allow_redirects=False,
                             verify=cfg.get("ca_file", True))
        if reply.status_code != 200:
            raise ValueError(f"The source replied with status {reply.status_code}.")
        data = reply.json()
        if cfg.get("records_key"):
            data = data[cfg["records_key"]]
        return pd.DataFrame(data)
    if kind == "database":
        from sqlalchemy import create_engine, text
        query = cfg["query"].strip()
        if not query.lower().startswith("select") or ";" in query:
            raise ValueError("Only a single select statement is allowed.")
        engine = create_engine(os.environ[cfg["url_env"]])
        try:
            with engine.connect() as con:
                rows = con.execute(text(query))
                return pd.DataFrame(rows.fetchmany(MAX_ROWS + 1), columns=list(rows.keys()))
        finally:
            engine.dispose()
    if kind == "file":
        path = Path(cfg["path"])
        if path.stat().st_size > 50_000_000:
            raise ValueError("The export file is larger than 50 MB.")
        return pd.read_json(path) if path.suffix == ".json" else pd.read_csv(path)
    raise ValueError("Unknown connector type.")


def normalise_yes_no(value):
    text = str(value).strip().lower()
    if text in ("yes", "true", "1", "1.0", "enabled"):
        return "Yes"
    if text in ("no", "false", "0", "0.0", "disabled"):
        return "No"
    return str(value)  # left unchanged so that validation rejects it


def load_live(name, cfg):
    """Read one source, map its fields and return a validated table."""
    m = MODULES[name]
    template = synthetic(name, 3)
    raw = read_source(cfg)
    if len(raw) > MAX_ROWS:
        raise ValueError(f"The source returned more than {MAX_ROWS} records. Narrow the query.")
    raw = raw.rename(columns={src: field for field, src in cfg.get("mapping", {}).items()})
    if cfg.get("timestamp_field"):
        stamps = pd.to_datetime(raw[cfg["timestamp_field"]], utc=True)
        local = stamps.dt.tz_convert(ZoneInfo(cfg.get("timezone", "UTC")))
        dates = local.dt.tz_localize(None).dt.normalize()
        raw["Day"] = (dates - dates.min()).dt.days + 1
        raw["Hour"] = local.dt.hour
    missing = [c for c in template.columns if c not in raw.columns]
    if missing:
        raise ValueError("The source lacks these fields. " + ", ".join(missing))
    df = raw[list(template.columns)].copy()  # every other source column is discarded
    for col in df.columns:
        if set(template[col]) <= set(YES_NO):
            df[col] = df[col].map(normalise_yes_no)
    for col in cfg.get("pseudonymise", []):
        df[col] = df[col].map(lambda v: pseudonym(v, os.environ["MASK_KEY"]))
    return validate(df, template, m["id"])


def protect(df, id_col, env, classification):
    if env == "Cloud" and classification == "Confidential":
        salt = os.environ.get("MASK_KEY") or st.session_state.setdefault(
            "salt", str(random.SystemRandom().random()))
        for col in (id_col, "User ID", "Account ID"):
            if col in df.columns:
                df[col] = df[col].map(lambda v: v if str(v).startswith("M") and len(str(v)) == 13
                                      else pseudonym(v, salt))
    return df


def fetch(name, env, classification):
    """Load a configured live source into the session."""
    cfg = secret("connectors", {}).get(MODULES[name]["key"])
    if cfg is None:
        raise LookupError("No live connector is configured for this evaluation.")
    try:
        df = protect(load_live(name, cfg), MODULES[name]["id"], env, classification)
    except Exception as err:
        audit("Live load failed", f"{name} {type(err).__name__}")
        if isinstance(err, ValueError):
            raise
        # Library errors can contain addresses or passwords, so they are not shown
        raise ValueError("The source could not be read. Check the connector settings.") from None
    stamp = now()
    st.session_state.setdefault("active", {})[name] = (df, f"Live {stamp}")
    audit("Live load", f"{name} {len(df)} records")
    return df


def record_history(name, df, result):
    mark = hashlib.sha256(pd.util.hash_pandas_object(result, index=False).values.tobytes()).hexdigest()
    with closing(database()) as con:
        last = con.execute("SELECT fingerprint FROM history WHERE evaluation = ? "
                           "ORDER BY time DESC LIMIT 1", (name,)).fetchone()
        if not last or last[0] != mark:
            con.execute("INSERT INTO history VALUES (?, ?, ?, ?, ?, ?)",
                        (now(), name, mark, len(df), float(result["Risk Score"].mean()),
                         int(result["Risk Level"].isin(LEVELS[:2]).sum())))


def history_chart(name):
    with closing(database()) as con:
        past = pd.read_sql_query("SELECT time, average FROM history WHERE evaluation = ? "
                                 "ORDER BY time", con, params=(name,))
    if len(past) > 1:
        past.columns = ["Time", "Average Risk"]
        st.altair_chart(alt.Chart(past, title="Live risk trend").mark_line(point=True).encode(
            x="Time:T", y="Average Risk:Q", tooltip=["Time", "Average Risk"]))


# ---------------------------------------------------------------- data input
def validate(df, template, id_col):
    """Return a clean copy of an upload, or raise ValueError."""
    blocked = [c for c in df.columns if any(w in c.lower() for w in BLOCKED_WORDS)]
    if blocked:
        raise ValueError("Personal data columns are not allowed. Remove " + ", ".join(blocked))
    missing = [c for c in template.columns if c not in df.columns]
    if missing:
        raise ValueError("Missing columns. " + ", ".join(missing))
    out = df[list(template.columns)].copy()
    if out.empty or out.isna().any().any():
        raise ValueError("The file has no rows or has empty cells.")
    for col in template.columns:
        if pd.api.types.is_numeric_dtype(template[col]):
            values = pd.to_numeric(out[col], errors="coerce")
            if values.isna().any() or (values < 0).any():
                raise ValueError(f"{col} must contain numbers of zero or more.")
            out[col] = values
        else:
            out[col] = out[col].astype(str).str.strip()
            allowed = None
            if set(template[col]) <= set(YES_NO):
                allowed = YES_NO
            elif col == "Access Decision":
                allowed = ["Allowed", "Denied"]
            elif col == "Employment Status":
                allowed = ["Active", "Left Organisation"]
            elif col == "Role":
                allowed = list(ROLE_RULES)
            if allowed and not out[col].isin(allowed).all():
                raise ValueError(f"{col} must be one of these. " + ", ".join(allowed))
    for col in out.columns:
        if not pd.api.types.is_numeric_dtype(out[col]) and out[col].str.contains(PERSONAL_VALUE).any():
            raise ValueError(f"{col} holds values that look like personal data. Use pseudonyms.")
    if out[id_col].duplicated().any():
        raise ValueError(f"{id_col} values must be unique.")
    return out


def get_data(name, env, classification):
    m = MODULES[name]
    key = m["key"]
    st.subheader("Data input")
    sources = ["Live system"] if PRODUCTION else ["Synthetic data"]
    if not PRODUCTION or can("Analyst"):
        sources.append("Real data upload")
    source = st.radio("Data source", sources, horizontal=True, key=f"src_{key}")
    store = st.session_state.setdefault("active", {})

    if source == "Synthetic data":
        a, b = st.columns(2)
        rows = a.slider("Number of records", 5, 100,
                        st.session_state.get(f"keep_rows_{key}", DEFAULT_ROWS), key=f"rows_{key}")
        seed = b.number_input("Random seed", 1, 9999,
                              st.session_state.get(f"keep_seed_{key}", DEFAULT_SEED), key=f"seed_{key}")
        st.session_state[f"keep_rows_{key}"] = rows
        st.session_state[f"keep_seed_{key}"] = seed
        df = synthetic(name, rows, seed)
        store[name] = (df, "Synthetic")
        return df

    st.info(f"Environment is {env}. Classification is {classification}. Load security settings "
            "and event records only. Never load names or passport numbers.")
    if env == "Cloud" and classification == "Restricted":
        st.error("Restricted data must not be loaded into a cloud deployment. Run the app on premise.")
        st.stop()
    if env == "Cloud" and classification == "Confidential":
        if PRODUCTION:
            if os.environ.get("CLOUD_APPROVED") != "yes":
                st.error("Confidential data in the cloud needs the recorded cloud approval setting.")
                st.stop()
        elif not st.checkbox("I confirm that my organisation approved this cloud upload",
                             key=f"ok_{key}"):
            st.stop()
        st.caption("Identifiers are masked after loading. The data still reaches the cloud server.")

    if source == "Live system":
        refresh = st.button("Refresh from live system", key=f"live_{key}")
        current = store.get(name)
        if not refresh and current and current[1].startswith("Live"):
            st.caption(current[1])
            return current[0]
        try:
            df = fetch(name, env, classification)
        except (ValueError, LookupError) as err:
            store.pop(name, None)
            st.error(str(err))
            st.stop()
        st.caption(store[name][1])
        return df

    template = synthetic(name, 3)
    st.download_button("Download blank template", template.head(0).to_csv(index=False),
                       f"{key}_template.csv", "text/csv", key=f"tpl_{key}")
    file = st.file_uploader("Choose a CSV file", type="csv", key=f"file_{key}_{env}_{classification}")
    if file is None:
        store.pop(name, None)
        st.warning("No file loaded yet.")
        st.stop()
    try:
        content = file.getvalue()
        df = validate(pd.read_csv(io.BytesIO(content)), template, m["id"])
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as err:
        store.pop(name, None)
        st.error(str(err))
        st.stop()
    df = protect(df, m["id"], env, classification)
    store[name] = (df, f"Upload {env} {classification}")
    mark = hashlib.sha256(content).hexdigest()
    if st.session_state.get(f"logged_{key}") != mark:
        st.session_state[f"logged_{key}"] = mark
        audit("Upload", f"{name} {len(df)} records")
    return df


# ---------------------------------------------------------------- display helpers
def full_table(df):
    st.dataframe(df, hide_index=True, height=36 * (min(len(df), 100) + 1) + 3)


def bar(data, x, y, colour=None, title=""):
    chart = alt.Chart(data, title=title).mark_bar().encode(
        x=alt.X(f"{x}:N", sort=None, title=x), y=alt.Y(f"{y}:Q", title=y),
        tooltip=list(data.columns))
    if colour:
        chart = chart.encode(color=alt.Color(f"{colour}:N",
                             scale=alt.Scale(domain=LEVELS, range=COLOURS)))
    return chart.properties(height=300)


def level_counts(df):
    return pd.DataFrame({"Risk Level": LEVELS,
                         "Records": [int((df["Risk Level"] == x).sum()) for x in LEVELS]})


def explain_fields(rows):
    st.table(pd.DataFrame(rows, columns=["Field", "Meaning", "Why it is used"]).set_index("Field"))


def all_findings():
    """One row for every finding across the six evaluations."""
    opt = st.session_state.get("options", DEFAULT_OPTIONS)
    store = st.session_state.get("active", {})
    rows = []
    for name, m in MODULES.items():
        df, source = store.get(name, (None, "Synthetic"))
        if df is None:
            if PRODUCTION:
                continue
            df = synthetic(name)
        for _, r in m["score"](df, opt).iterrows():
            if r["Findings"] != "No finding":
                for f in r["Findings"].split(", "):
                    rows.append({"Evaluation": name, "Record": r[m["id"]], "Finding": f,
                                 "Risk Score": r["Risk Score"], "Source": source})
    return pd.DataFrame(rows, columns=["Evaluation", "Record", "Finding", "Risk Score", "Source"])


# ---------------------------------------------------------------- pages
def module_page(name, env, classification):
    m = MODULES[name]
    st.header(name)
    opt = st.session_state.setdefault("options", dict(DEFAULT_OPTIONS))

    st.subheader("How this evaluates the weakness")
    st.write(m["how"])
    a, b = st.columns(2)
    a.success("**Possible solution**\n\n" + m["solution"])
    b.info("**Benefits**\n\n" + m["benefits"])
    st.subheader("Solution diagram")
    st.graphviz_chart(m["diagram"])

    df = get_data(name, env, classification)

    if name == "SIEM Threat Detection":
        a, b, c = st.columns(3)
        locked = PRODUCTION and not can("Administrator")
        opt["fail"] = a.slider("Failed login limit", 1, 20, opt["fail"], disabled=locked)
        opt["bulk"] = b.slider("Bulk record limit", 10, 500, opt["bulk"], disabled=locked)
        opt["alert"] = c.slider("Alert threshold", 10, 100, opt["alert"], disabled=locked)

    st.markdown(f"**Entire input data, {len(df)} records**")
    full_table(df)
    result = m["score"](df, opt)
    live = st.session_state["active"][name][1].startswith("Live")
    if live:
        record_history(name, df, result)

    st.subheader("Results")
    a, b, c, d = st.columns(4)
    a.metric("Records", len(result))
    b.metric("Average risk score", f"{result['Risk Score'].mean():.1f}")
    c.metric("Critical or High", int(result["Risk Level"].isin(LEVELS[:2]).sum()))
    if name == "SIEM Threat Detection":
        d.metric("Alerts", int((result["Alert"] == "Yes").sum()))
    else:
        d.metric("Records with findings", int((result["Findings"] != "No finding").sum()))

    a, b = st.columns(2)
    a.altair_chart(bar(level_counts(result), "Risk Level", "Records", "Risk Level",
                       "Records by risk level"))
    group = (result.groupby(m["chart"], as_index=False)["Risk Score"].mean().round(1)
             .rename(columns={"Risk Score": "Average Risk"}))
    b.altair_chart(bar(group, m["chart"], "Average Risk", title="Average risk by group"))

    if name == "SIEM Threat Detection":
        daily = result[result["Alert"] == "Yes"].groupby("Day").size().reindex(
            sorted(result["Day"].unique()), fill_value=0).reset_index(name="Alerts")
        st.altair_chart(alt.Chart(daily, title="Alerts by day").mark_line(point=True).encode(
            x="Day:O", y="Alerts:Q", tooltip=["Day", "Alerts"]))
    if live:
        history_chart(name)
    if name == "RBAC Weaknesses":
        st.markdown("**Approved role permission matrix**")
        st.table(pd.DataFrame(
            {role: ["Allowed" if p in ok else "Blocked" for p in PERMISSIONS]
             for role, ok in ROLE_RULES.items()}, index=PERMISSIONS))

    st.markdown("**Scored records, highest risk first**")
    ranked = result.sort_values("Risk Score", ascending=False)
    front = [m["id"], "Risk Score", "Risk Level", "Findings"]
    full_table(ranked[front + [c for c in ranked.columns if c not in front]])
    download("Download results", ranked, f"{m['key']}_results.csv", f"dl_{m['key']}")

    st.subheader("Recommendations for this data")
    found = sorted({f for row in result["Findings"] if row != "No finding" for f in row.split(", ")})
    if found:
        st.table(pd.DataFrame([(f, ACTIONS[f][0]) for f in found],
                              columns=["Finding", "Recommended action"]).set_index("Finding"))
    else:
        st.success("No findings in this data.")

    st.subheader("Data fields explained")
    explain_fields(m["fields"])
    st.subheader("Formulas explained")
    for title, text in m["formulas"]:
        st.markdown(f"**{title}.** {text}")
    st.markdown(f"**Worked example.** {m['example']}")
    st.markdown("**Risk level bands.** Critical from 70. High from 50. Medium from 25. Low under 25. "
                "All weights are demonstration values that you should agree with your risk team.")


def remediation_page(env, classification):
    st.header("Automated Remediation")
    st.subheader("How this evaluates the weakness")
    st.write("Findings from all six evaluations are matched to an action catalogue. Actions that "
             "remove more risk with less effort are placed first. Recommendations are rule based "
             "and no system is changed by this application.")
    a, b = st.columns(2)
    a.success("**Possible solution**\n\nAssign each action an owner and a date, fix, then evaluate "
              "again to prove the risk is lower.")
    b.info("**Benefits**\n\nLimited staff time goes to the most valuable fixes and progress is measurable.")
    st.subheader("Solution diagram")
    st.graphviz_chart(dot("Collect findings", "Match to action", "Calculate priority",
                          "Assign owner", "Apply fix", "Evaluate again"))

    if PRODUCTION:
        if env == "Cloud" and (classification == "Restricted" or (
                classification == "Confidential" and os.environ.get("CLOUD_APPROVED") != "yes")):
            st.error("This data classification is not permitted in this cloud deployment.")
            return
        if st.button("Load every live system"):
            for name in MODULES:
                try:
                    fetch(name, env, classification)
                except (ValueError, LookupError) as err:
                    st.warning(f"{name}. {err}")
        missing = [n for n in MODULES if n not in st.session_state.get("active", {})]
        if missing:
            st.warning("Not yet evaluated. " + ", ".join(missing))

    st.subheader("Action catalogue")
    st.caption("Starting estimates. Analysts may edit Effort Days, Criticality and Effectiveness.")
    catalogue = pd.DataFrame([(k, *v) for k, v in ACTIONS.items()], columns=[
        "Finding", "Action", "Effort Days", "Criticality", "Effectiveness Percent"])
    catalogue = st.data_editor(
        catalogue, hide_index=True, height=36 * (len(catalogue) + 1) + 3,
        disabled=True if PRODUCTION and not can("Analyst") else ["Finding", "Action"], key="catalogue",
        column_config={
            "Effort Days": st.column_config.NumberColumn(min_value=1, max_value=365, required=True),
            "Criticality": st.column_config.NumberColumn(min_value=1, max_value=5, required=True),
            "Effectiveness Percent": st.column_config.NumberColumn(min_value=0, max_value=100, required=True)})

    findings = all_findings()
    st.subheader(f"Entire finding data, {len(findings)} records")
    st.caption("Uses only the live or uploaded data loaded in this session." if PRODUCTION else
               "Uses the data last shown on each page. Pages not yet opened use default synthetic data.")
    full_table(findings)
    if findings.empty:
        st.success("No findings.")
        return

    plan = (findings.groupby("Finding", as_index=False)
            .agg(Occurrences=("Record", "size"), Average=("Risk Score", "mean"))
            .rename(columns={"Average": "Average Risk"}).merge(catalogue, on="Finding"))
    plan["Priority Index"] = (plan["Average Risk"] * plan["Criticality"] / plan["Effort Days"]).round(1)
    plan["Remaining Risk"] = (plan["Average Risk"] * (1 - plan["Effectiveness Percent"] / 100)).round(1)
    plan["Average Risk"] = plan["Average Risk"].round(1)
    plan = plan.sort_values("Priority Index", ascending=False)

    st.subheader("Prioritised action plan")
    plan = plan[["Finding", "Priority Index", "Average Risk", "Remaining Risk", "Action",
                 "Occurrences", "Effort Days", "Criticality", "Effectiveness Percent"]]
    full_table(plan)
    download("Download action plan", plan, "action_plan.csv", "dl_plan")
    st.altair_chart(bar(plan.head(10)[["Finding", "Priority Index"]], "Finding", "Priority Index",
                        title="Top ten actions"))
    compare = plan.head(10).melt("Finding", ["Average Risk", "Remaining Risk"],
                                 var_name="Stage", value_name="Score")
    st.altair_chart(alt.Chart(compare, title="Risk before and after, top ten").mark_bar().encode(
        x=alt.X("Finding:N", sort=None), xOffset="Stage:N", y="Score:Q", color="Stage:N",
        tooltip=["Finding", "Stage", "Score"]).properties(height=350))

    tracker_section(list(plan["Finding"]))

    st.subheader("Data fields explained")
    explain_fields([
        ("Finding", "Weakness detected", "Links evidence to an action"),
        ("Action", "Recommended fix", "Tells the owner what to do"),
        ("Evaluation", "Page that found it", "Traceability"),
        ("Record", "Reference of the affected item", "Shows where to fix"),
        ("Source", "Synthetic or real", "Prevents confusing demo and real results"),
        ("Occurrences", "Times the finding appears", "Shows spread"),
        ("Average Risk", "Mean score of affected records", "Shows seriousness"),
        ("Effort Days", "Estimated work", "Needed for priority"),
        ("Criticality", "1 low to 5 high", "Business importance"),
        ("Effectiveness Percent", "Share of risk the fix removes", "Estimates the gain"),
        ("Priority Index", "Ranking number", "Orders the work"),
        ("Remaining Risk", "Estimate after the fix", "Shows what is still left"),
        ("Status", "Open, In Progress, Done or Risk Accepted", "Tracks progress"),
        ("Action Owner", "Team or role responsible", "Creates accountability"),
        ("Due Date", "Year, month and day", "Sets the deadline"),
        ("Note", "Short comment", "Records the reason for a decision")])
    st.subheader("Formulas explained")
    st.markdown("**Average Risk.** Sum of risk scores for a finding divided by its occurrences.")
    st.markdown("**Priority Index.** Average Risk multiplied by Criticality divided by Effort Days. "
                "Example, 60 multiplied by 5 divided by 2 equals 150.")
    st.markdown("**Remaining Risk.** Average Risk multiplied by the result of 1 minus Effectiveness "
                "divided by 100. Example, 60 with effectiveness 90 leaves 6.")
    st.markdown("Occurrences is shown for information and does not change the Priority Index.")


def tracker_section(findings):
    st.subheader("Remediation tracker")
    with closing(database()) as con:
        saved = {r[0]: r[1:5] for r in con.execute(
            "SELECT finding, status, owner, due, note FROM tracker")}
    table = pd.DataFrame(
        [(f, *saved.get(f, ("Open", "", "", ""))) for f in findings],
        columns=["Finding", "Status", "Action Owner", "Due Date", "Note"])
    editable = can("Analyst")
    edited = st.data_editor(
        table, hide_index=True, key="tracker",
        disabled=["Finding"] if editable else True,
        column_config={"Status": st.column_config.SelectboxColumn(options=STATUSES, required=True)})
    if editable and st.button("Save tracker"):
        changed = []
        for old, new in zip(table.to_dict("records"), edited.to_dict("records")):
            if old == new:
                continue
            values = [str(new[c] or "").strip()[:200] for c in
                      ("Finding", "Status", "Action Owner", "Due Date", "Note")]
            if values[1] == "Risk Accepted" and not (can("Administrator") and values[4]):
                st.error("Risk acceptance needs an Administrator and a note.")
                return
            if values[3] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", values[3]):
                st.error("Due Date must be year, month and day.")
                return
            changed.append(values)
        with closing(database()) as con:
            for v in changed:
                con.execute("INSERT OR REPLACE INTO tracker VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (*v, actor(), now()))
        for v in changed:
            audit("Tracker change", " ".join(v[:2]))
        st.success(f"Saved {len(changed)} changes.")


def production_page():
    st.header("Production Setup")
    st.write("Demonstration and production use the same application. The application mode "
             "setting selects the behaviour. Live connectors only read. Fixes are made by your own change process.")
    st.subheader("Architecture")
    st.graphviz_chart(dot("Users sign in with company account", "Encrypted web gateway",
                          "Evaluation Centre", "Read only connectors",
                          "API gateway, identity, database and SIEM records"))
    st.subheader("Demonstration compared with production")
    st.table(pd.DataFrame([
        ("Sign in", "Not required", "Company account"),
        ("Data", "Synthetic or upload", "Live connector or upload"),
        ("Deployment and classification", "Chosen on screen", "Fixed by server settings"),
        ("Roles", "Everyone can do everything", "Viewer, Analyst, Administrator"),
        ("Audit key", "Built in sample", "Secret held by the server")],
        columns=["Topic", "Demonstration", "Production"]).set_index("Topic"))
    st.subheader("Live connector status")
    configured = secret("connectors", {}) if PRODUCTION else {}
    st.table(pd.DataFrame(
        [(n, configured.get(m["key"], {}).get("type", "Not configured")) for n, m in MODULES.items()],
        columns=["Evaluation", "Connector"]).set_index("Evaluation"))
    st.subheader("Checklist before go live")
    st.table(pd.DataFrame([
        "Written approval from each system owner", "Privacy impact assessment",
        "Read only account for every connector", "Encrypted connections and encrypted disk",
        "Company sign in with multi factor", "Independent security test of this application",
        "Backup and restore test of the application database",
        "Audit records copied to a protected store", "Scoring weights approved by the risk team",
    ], columns=["Task"]).set_index("Task"))


def audit_page():
    st.header("Audit Log")
    if PRODUCTION and not can("Administrator"):
        st.error("Only an Administrator may view the audit log.")
        return
    st.write("Every sign in, data load, download and tracker change is sealed with a keyed hash "
             "that includes the previous seal, so editing an earlier record is detected.")
    if audit_intact():
        st.success("Audit chain check passed.")
    else:
        st.error("Audit chain check failed. Investigate immediately.")
    st.markdown("**Seal formula.** Keyed hash of time, user, event, detail and previous seal.")
    with closing(database()) as con:
        log = pd.read_sql_query("SELECT time, user, event, detail FROM audit "
                                "ORDER BY id DESC LIMIT 500", con)
    log.columns = ["Time", "User", "Event", "Detail"]
    full_table(log)


# ---------------------------------------------------------------- main
st.markdown(
    f"<div style='color:{BLUE};font-weight:800;font-size:2.4rem;line-height:1.2'>"
    "Passport and Immigration Security Evaluation Centre</div>"
    f"<div style='color:{BLUE};font-weight:700;font-size:1.2rem;margin-bottom:1rem'>"
    "Developed by Randy Singh from Kalsnet (KNet) Consulting</div>",
    unsafe_allow_html=True)

if MODE not in ("demo", "production"):
    st.error("The application mode must be demo or production.")
    st.stop()
if PRODUCTION:
    require_login()
else:
    st.session_state["role"] = "Administrator"

st.sidebar.header("Evaluations")
pages = list(MODULES) + ["Automated Remediation", "Production Setup"]
if can("Administrator"):
    pages.append("Audit Log")
page = st.sidebar.radio("Choose a tab", pages)

st.sidebar.header("Real data settings")
if PRODUCTION:
    env = os.environ.get("DEPLOY_ENV", "")
    classification = os.environ.get("DATA_CLASSIFICATION", "")
    if env not in ENVIRONMENTS or classification not in CLASSES:
        st.error("Set the deployment type and data classification on the server.")
        st.stop()
    st.sidebar.write(f"Deployment {env}")
    st.sidebar.write(f"Classification {classification}")
    st.sidebar.caption("Production mode. These settings are fixed by the server.")
else:
    env = st.sidebar.selectbox("Where this app is running", ENVIRONMENTS)
    classification = st.sidebar.selectbox("Data classification", CLASSES, index=1)
    st.sidebar.caption("Demonstration mode with synthetic data or uploads.")

if page == "Automated Remediation":
    remediation_page(env, classification)
elif page == "Production Setup":
    production_page()
elif page == "Audit Log":
    audit_page()
else:
    module_page(page, env, classification)
