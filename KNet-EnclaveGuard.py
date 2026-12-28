


# KNet EnclaveGuard
# AI Driven Enclave Cybersecurity Assessment and Continuous Validation Platform
# Developed by Randy Singh from Kalsnet (KNet) Consulting


# Contents
    # Part 1  Use cases: fields, synthetic data, test rules, diagrams and charts
    # Part 2  Engine: control testing, scoring, machine learning, graph analysis, file import
    # Part 3  Charts and concept diagrams
    # Part 4  Reports: PDF, Word, text and CSV
    # Part 5  Interface: tabs on the left and all pages

import io
import json
import re
import textwrap
from collections import namedtuple
from datetime import date, datetime, timedelta
from xml.sax.saxutils import escape

import altair as alt
import networkx as nx
import numpy as np
import pandas as pd
import streamlit as st
import vl_convert as vlc
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.platypus import CondPageBreak, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sklearn.ensemble import IsolationForest
from streamlit import config as st_config


# ============================================================================
# PART 1. USE CASES
# ============================================================================
Field = namedtuple("Field", "name kind desc")          # kind: id, text, num, time, or a list of options
Rule = namedtuple("Rule", "name severity cols test plant check meaning action")
Chart = namedtuple("Chart", "kind a b title caption limit", defaults=(None,))
UseCase = namedtuple(
    "UseCase", "id name area priority objective method outcome fields base rules nodes edges charts refs sources")

S, C, T, O = "Data source", "Security control", "Threat signal", "Outcome"
YN = ["Yes", "No"]


def ints(g, n, lo, hi):
    return g.integers(lo, hi + 1, n)


def pick(g, n, options, p=None):
    return g.choice(np.array(options, dtype=object), n, p=p)


def tag(prefix, n, width=4):
    return [f"{prefix} {i + 1:0{width}d}" for i in range(n)]


def users(g, n, top=400):
    return [f"KNET User {i:03d}" for i in g.integers(1, top, n)]


def systems(g, n, kinds=("Web Server", "Application Server", "Database Server", "File Server"), top=12):
    return [f"{k} {i:02d}" for k, i in zip(pick(g, n, list(kinds)), g.integers(1, top + 1, n))]


DEPTS = ["Operations", "Engineering", "Finance", "Logistics", "Medical", "Administration"]


# ---------------------------------------------------------------- 1
def base1(g, n):
    status = pick(g, n, ["Active", "Disabled"], [.9, .1])
    active = status == "Active"
    return pd.DataFrame({
        "Account ID": tag("KNET User", n), "Department": pick(g, n, DEPTS), "Account Status": status,
        "Authorization Record": np.where(active, "Authorized", pick(g, n, ["Authorized", "Not Authorized"])),
        "Days Since Last Login": np.where(active, ints(g, n, 0, 60), ints(g, n, 95, 300)),
        "Failed Logins 24 Hours": ints(g, n, 0, 5), "Login Location": "Approved Site",
        "Device Status": "Registered", "Restricted System Attempts": pick(g, n, [0, 1, 2], [.85, .1, .05]).astype(int)})


UC1 = UseCase(
    1, "Unauthorized Access Detection", "Identity and Access", "High",
    "Determine whether unauthorized users can access enclave resources.",
    "Each account is compared with its authorization record, its recent login behavior, the location and device it used, and any attempt to reach a restricted system.",
    "Questionable accounts are identified, access attempts are investigated, and confirmed unauthorized access is disabled.",
    [Field("Account ID", "id", "Unique name of the user account being tested."),
     Field("Department", "text", "Business unit that owns the account. Used to show where problems are concentrated."),
     Field("Account Status", ["Active", "Disabled"], "Whether the account can currently log in."),
     Field("Authorization Record", ["Authorized", "Not Authorized"], "Whether a current approval exists for this person to have an account."),
     Field("Days Since Last Login", "num", "Number of days since the account was last used."),
     Field("Failed Logins 24 Hours", "num", "Number of failed login attempts in the last 24 hours."),
     Field("Login Location", ["Approved Site", "Unusual Location"], "Whether the most recent login came from a location normally used by the account."),
     Field("Device Status", ["Registered", "Unregistered"], "Whether the device used is known to the organization."),
     Field("Restricted System Attempts", "num", "Number of attempts to open systems the account is not permitted to use.")],
    base1,
    [Rule("Active accounts without authorization", "Critical", ["Account Status", "Authorization Record"],
          lambda d: (d["Account Status"] == "Active") & (d["Authorization Record"] == "Not Authorized"),
          {"Account Status": "Active", "Authorization Record": "Not Authorized", "Days Since Last Login": (0, 30)},
          "Fails when an account is Active and its authorization record is Not Authorized.",
          "Someone can log in to the enclave without a valid approval. The account may belong to a former employee, may have been created outside the approval process, or may have been created by an intruder.",
          "Disable the account now, find out who created it and when, and review everything it accessed."),
     Rule("Dormant accounts that remain active", "High", ["Account Status", "Days Since Last Login"],
          lambda d: (d["Account Status"] == "Active") & (d["Days Since Last Login"] > 90),
          {"Account Status": "Active", "Authorization Record": "Authorized", "Days Since Last Login": (91, 400)},
          "Fails when an Active account has not been used for more than 90 days.",
          "Nobody is watching these accounts, so an attacker who takes one over is unlikely to be noticed by its owner.",
          "Disable accounts unused for more than 90 days and automate the check so it runs every day."),
     Rule("Repeated failed logins", "High", ["Failed Logins 24 Hours"],
          lambda d: d["Failed Logins 24 Hours"] >= 10, {"Failed Logins 24 Hours": (10, 80)},
          "Fails when an account has 10 or more failed logins in 24 hours.",
          "This pattern is typical of password guessing. It can also come from a stored password that has expired, so the source must be checked.",
          "Lock the account, contact the owner through a known number, reset the password and trace the source address."),
     Rule("Unusual location or unregistered device", "Medium", ["Login Location", "Device Status"],
          lambda d: (d["Login Location"] == "Unusual Location") | (d["Device Status"] == "Unregistered"),
          {"Login Location": "Unusual Location", "Device Status": ["Registered", "Unregistered"]},
          "Fails when the login location is unusual or the device is not registered.",
          "The credentials may be in use by someone other than the owner. Travel or a new device can also explain it.",
          "Confirm the login with the user, require a new multifactor check, and block unregistered devices."),
     Rule("Attempts to access restricted systems", "High", ["Restricted System Attempts"],
          lambda d: d["Restricted System Attempts"] >= 3, {"Restricted System Attempts": (3, 15)},
          "Fails when an account makes 3 or more attempts to open restricted systems.",
          "The account is testing the limits of its access. Repeated attempts suggest exploration, not a mistake.",
          "Review the attempts with the account owner and supervisor, and confirm that every attempt was blocked.")],
    [("Accounts and\nlogin records", 0, 1, S), ("Authorization\ncheck", 1, 0, C), ("Login behavior\ncheck", 1, 1, C),
     ("Location and\ndevice check", 1, 2, C), ("Unauthorized\naccess signal", 2, 1, T), ("Investigate and\ndisable account", 3, 1, O)],
    [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5)],
    [Chart("scatter", "Days Since Last Login", "Failed Logins 24 Hours", "Account age of use compared with failed logins",
           "Each dot is one account. Dots far to the right are unused accounts. Dots high on the chart have many failed logins."),
     Chart("bar", "Department", None, "Accounts by department", "Shows which departments hold the flagged accounts so follow up can be assigned.")],
    "NIST SP 800-53 controls AC-2, AC-7 and IA-2. MITRE ATTACK techniques T1078 and T1110.",
    "Identity provider, directory service, Splunk or Microsoft Sentinel")


# ---------------------------------------------------------------- 2
ADMIN = ["Domain Administrator", "System Administrator", "Database Administrator"]


def base2(g, n):
    kind = pick(g, n, ["Standard User"] + ADMIN + ["Service Account"], [.5, .08, .17, .12, .13])
    std = kind == "Standard User"
    need = np.where(std, ints(g, n, 5, 15), ints(g, n, 25, 60))
    return pd.DataFrame({
        "Account ID": tag("KNET Account", n), "Account Type": kind, "Required Permissions": need,
        "Assigned Permissions": need + ints(g, n, 0, 2),
        "Administrative Operations": np.where(std, 0, ints(g, n, 1, 40)),
        "Servers Administered": np.where(std, 0, ints(g, n, 1, 6)), "Operations Outside Window": 0,
        "Interactive Login": np.where(kind == "Service Account", "No", "Yes"), "Session Recorded": "Yes"})


UC2 = UseCase(
    2, "Privileged Account Compromise", "Identity and Access", "High",
    "Determine whether administrator and privileged accounts are being misused.",
    "Permissions held are compared with permissions required, and administrative activity is compared with the account type, the approved change window and the session recording policy.",
    "Privilege escalation and unauthorized administrative activity are detected.",
    [Field("Account ID", "id", "Unique name of the account being tested."),
     Field("Account Type", ["Standard User"] + ADMIN + ["Service Account"], "The role category of the account."),
     Field("Required Permissions", "num", "Number of permissions the role needs to do its approved work."),
     Field("Assigned Permissions", "num", "Number of permissions the account actually holds."),
     Field("Administrative Operations", "num", "Number of administrator actions performed in the last 24 hours."),
     Field("Servers Administered", "num", "Number of different servers on which administrator actions were performed."),
     Field("Operations Outside Window", "num", "Administrator actions performed outside the approved change window."),
     Field("Interactive Login", YN, "Whether a person logged in with the account at a keyboard or remote desktop."),
     Field("Session Recorded", YN, "Whether the privileged session was recorded for later review.")],
    base2,
    [Rule("Standard users performing administration", "Critical", ["Account Type", "Administrative Operations"],
          lambda d: (d["Account Type"] == "Standard User") & (d["Administrative Operations"] > 0),
          {"Account Type": "Standard User", "Administrative Operations": (5, 60), "Servers Administered": (3, 12), "Interactive Login": "Yes"},
          "Fails when a Standard User account performs any administrative operation.",
          "An ordinary account has gained administrator power. This is a strong sign of privilege escalation and possible account takeover.",
          "Suspend the account, remove the elevated rights, and examine every server it administered."),
     Rule("Excessive permissions", "High", ["Assigned Permissions", "Required Permissions"],
          lambda d: d["Assigned Permissions"] > 1.5 * d["Required Permissions"],
          {"Required Permissions": (10, 30), "Assigned Permissions": (60, 120)},
          "Fails when assigned permissions are more than one and a half times the required permissions.",
          "If this account is stolen, the attacker receives far more access than the job needs.",
          "Remove unused permissions and move administrator rights to time limited approval."),
     Rule("Administration outside approved window", "High", ["Operations Outside Window"],
          lambda d: d["Operations Outside Window"] > 0,
          {"Account Type": ADMIN, "Operations Outside Window": (1, 20), "Administrative Operations": (20, 50), "Servers Administered": (1, 8), "Interactive Login": "Yes"},
          "Fails when any administrative operation occurs outside the approved window.",
          "Changes were made when they were not expected or supervised. This may be emergency work or an intruder working unseen.",
          "Match each action to a change ticket. Treat any action without a ticket as a security incident."),
     Rule("Interactive use of service accounts", "High", ["Account Type", "Interactive Login"],
          lambda d: (d["Account Type"] == "Service Account") & (d["Interactive Login"] == "Yes"),
          {"Account Type": "Service Account", "Interactive Login": "Yes", "Administrative Operations": (1, 20), "Servers Administered": (1, 5)},
          "Fails when a Service Account has an interactive login.",
          "Service accounts are meant for software. A person using one hides who performed the action.",
          "Block interactive login for service accounts, change the password and identify the person involved."),
     Rule("Privileged sessions not recorded", "Medium", ["Administrative Operations", "Session Recorded"],
          lambda d: (d["Administrative Operations"] > 0) & (d["Session Recorded"] == "No"),
          {"Account Type": ADMIN, "Administrative Operations": (1, 30), "Servers Administered": (1, 5), "Session Recorded": "No", "Interactive Login": "Yes"},
          "Fails when administrative operations were performed and the session was not recorded.",
          "There is no evidence of what the administrator did, so misuse could not be proven or ruled out.",
          "Route all privileged work through a managed gateway that records sessions.")],
    [("Privileged account\ninventory", 0, 0, S), ("Administrator\nactivity logs", 0, 2, S), ("Permission\ncomparison", 1, 0, C),
     ("Window and\nrecording check", 1, 2, C), ("Privilege\nescalation signal", 2, 1, T), ("Suspend, review\nand reduce rights", 3, 1, O)],
    [(0, 2), (1, 3), (2, 4), (3, 4), (4, 5)],
    [Chart("scatter", "Required Permissions", "Assigned Permissions", "Permissions required compared with permissions held",
           "Each dot is one account. Accounts should sit on a rising diagonal. Dots far above it hold more permissions than they need."),
     Chart("bar", "Account Type", None, "Accounts by type", "Shows which type of privileged account produced the findings.")],
    "NIST SP 800-53 controls AC-2, AC-6 and AU-12. MITRE ATTACK techniques T1068, T1078 and T1098.",
    "Privileged access manager, directory service, Splunk or Microsoft Sentinel")


# ---------------------------------------------------------------- 3
ZONES = ["User Zone", "Guest Zone", "Web Zone", "Application Zone", "Database Zone", "Management Zone"]


def zone_policy(a, b):
    if a == b or (a, b) == ("User Zone", "Web Zone"):
        return "Allowed"
    if a == "Management Zone" or (a, b) in {("Web Zone", "Application Zone"), ("Application Zone", "Database Zone")}:
        return "Restricted"
    return "Denied"


def base3(g, n):
    a, b = pick(g, n, ZONES), pick(g, n, ZONES)
    pol = np.array([zone_policy(x, y) for x, y in zip(a, b)], dtype=object)
    cross = np.where(pol == "Restricted", pick(g, n, YN, [.2, .8]), "No")
    return pd.DataFrame({
        "Connection ID": tag("Connection", n), "Source Zone": a, "Destination Zone": b,
        "Service Port": pick(g, n, [22, 443, 1433, 3306, 8443]).astype(int), "Expected Policy": pol,
        "Observed Result": np.where(pol == "Denied", "Blocked", "Permitted"), "Traffic Inspected": "Yes",
        "Cross Domain": cross, "Cross Domain Approval": np.where(cross == "Yes", "Approved", "Not Applicable"),
        "Rule Uses 90 Days": ints(g, n, 5, 500)})


UC3 = UseCase(
    3, "Network Segmentation Validation", "Network Protection", "High",
    "Ensure that compromise of one enclave segment does not automatically expose the entire enclave.",
    "Every tested connection between two security zones is compared with the approved policy for that pair of zones, then checked for inspection, cross domain approval and continued need.",
    "Unauthorized communication paths and excessive network access are identified.",
    [Field("Connection ID", "id", "Unique number of the tested connection."),
     Field("Source Zone", "text", "Network zone where the connection starts."),
     Field("Destination Zone", "text", "Network zone the connection tries to reach."),
     Field("Service Port", "num", "Network port number used by the connection."),
     Field("Expected Policy", ["Allowed", "Restricted", "Denied"], "What the approved segmentation policy says should happen."),
     Field("Observed Result", ["Permitted", "Blocked"], "What actually happened when the connection was tested."),
     Field("Traffic Inspected", YN, "Whether a firewall or gateway examined the traffic."),
     Field("Cross Domain", YN, "Whether the connection crosses between separate security domains."),
     Field("Cross Domain Approval", ["Approved", "Not Approved", "Not Applicable"], "Whether a cross domain connection has formal approval."),
     Field("Rule Uses 90 Days", "num", "How many times the firewall rule was used in the last 90 days.")],
    base3,
    [Rule("Denied connections that were permitted", "Critical", ["Expected Policy", "Observed Result", "Destination Zone"],
          lambda d: (d["Expected Policy"] == "Denied") & (d["Observed Result"] == "Permitted") & (d["Destination Zone"] != "Management Zone"),
          {"Source Zone": ["User Zone", "Guest Zone"], "Destination Zone": "Database Zone", "Expected Policy": "Denied", "Observed Result": "Permitted", "Cross Domain": "No", "Cross Domain Approval": "Not Applicable"},
          "Fails when the policy is Denied and the connection was Permitted. Connections to the Management Zone are tested by the next control.",
          "The wall between two zones has a hole. An attacker in the first zone can reach the second zone directly.",
          "Block the path at the firewall, find the rule that allows it, and retest the connection."),
     Rule("Management network exposed", "Critical", ["Source Zone", "Destination Zone", "Observed Result"],
          lambda d: (d["Destination Zone"] == "Management Zone") & (d["Source Zone"] != "Management Zone") & (d["Observed Result"] == "Permitted"),
          {"Source Zone": ["Guest Zone", "User Zone"], "Destination Zone": "Management Zone", "Expected Policy": "Denied", "Observed Result": "Permitted", "Cross Domain": "No", "Cross Domain Approval": "Not Applicable"},
          "Fails when any other zone can reach the Management Zone.",
          "The management network controls every device in the enclave. Reaching it can give an attacker control of the whole environment.",
          "Close the path immediately and allow management access only from approved administrator workstations."),
     Rule("Cross domain connections without approval", "Critical", ["Cross Domain", "Cross Domain Approval", "Observed Result"],
          lambda d: (d["Cross Domain"] == "Yes") & (d["Cross Domain Approval"] == "Not Approved") & (d["Observed Result"] == "Permitted"),
          {"Source Zone": "Application Zone", "Destination Zone": "Database Zone", "Expected Policy": "Restricted", "Observed Result": "Permitted", "Cross Domain": "Yes", "Cross Domain Approval": "Not Approved"},
          "Fails when a permitted cross domain connection is Not Approved.",
          "Data can move between security domains without the required review, which may expose protected information.",
          "Disconnect the path and submit it through the approved cross domain process before any further use."),
     Rule("Restricted traffic not inspected", "High", ["Expected Policy", "Observed Result", "Traffic Inspected"],
          lambda d: (d["Expected Policy"] == "Restricted") & (d["Observed Result"] == "Permitted") & (d["Traffic Inspected"] == "No"),
          {"Source Zone": "Web Zone", "Destination Zone": "Application Zone", "Expected Policy": "Restricted", "Observed Result": "Permitted", "Traffic Inspected": "No", "Cross Domain": "No", "Cross Domain Approval": "Not Applicable"},
          "Fails when Restricted traffic is permitted without inspection.",
          "The connection is legitimate but nobody is looking inside it, so an attack could travel through unseen.",
          "Route the connection through an inspecting firewall and turn on logging."),
     Rule("Unused firewall permissions", "Medium", ["Observed Result", "Rule Uses 90 Days"],
          lambda d: (d["Observed Result"] == "Permitted") & (d["Rule Uses 90 Days"] == 0),
          {"Source Zone": "User Zone", "Destination Zone": "Web Zone", "Expected Policy": "Allowed", "Observed Result": "Permitted", "Rule Uses 90 Days": 0, "Cross Domain": "No", "Cross Domain Approval": "Not Applicable"},
          "Fails when a permitted path has not been used for 90 days.",
          "An open path that nobody needs adds risk without adding value.",
          "Confirm with the system owner that the rule is no longer needed, then remove it.")],
    [("Compromised\nuser or guest zone", 0, 1, T), ("Zone firewall\npolicy check", 1, 1, C), ("Web and\napplication zones", 2, 0, S),
     ("Database zone", 2, 1, S), ("Management zone", 2, 2, S), ("Close paths that\npolicy denies", 3, 1, O)],
    [(0, 1), (1, 2), (1, 3), (1, 4), (2, 5), (3, 5), (4, 5)],
    [Chart("heat", "Source Zone", "Destination Zone", "Flagged connections between zones",
           "Rows are the starting zone and columns are the zone reached. A number shows how many tested connections failed for that pair."),
     Chart("bar", "Expected Policy", None, "Connections by expected policy", "Flagged connections in the Denied group are the most serious because they should never succeed.")],
    "NIST SP 800-53 controls AC-4 and SC-7. NIST SP 800-207. MITRE ATTACK techniques T1021 and T1046.",
    "Firewall policy manager, Zeek, Tenable")


# ---------------------------------------------------------------- 4
def base4(g, n):
    return pd.DataFrame({
        "Endpoint ID": tag("Endpoint", n), "Operating System": pick(g, n, ["Windows Desktop", "Windows Server", "Linux Server"], [.6, .2, .2]),
        "File Reputation": pick(g, n, ["Trusted", "Unknown"], [.9, .1]), "Unauthorized Processes": 0,
        "Files Encrypted Per Minute": ints(g, n, 0, 12), "Endpoint Protection": "Running",
        "Persistence Changes": pick(g, n, [0, 1, 2], [.8, .15, .05]).astype(int),
        "Analyst Verdict": "Not Infected", "Network State": "Connected"})


UC4 = UseCase(
    4, "Malware and Ransomware Detection", "Endpoint Protection", "High",
    "Identify indicators of malware or ransomware activity.",
    "Each endpoint is tested for malicious files, unauthorized processes, fast file encryption, disabled protection and changes that let software survive a restart.",
    "Potentially infected endpoints are identified and confirmed threats are contained.",
    [Field("Endpoint ID", "id", "Unique name of the computer being tested."),
     Field("Operating System", "text", "Operating system family installed on the endpoint."),
     Field("File Reputation", ["Trusted", "Unknown", "Malicious"], "Worst reputation of any program file found on the endpoint."),
     Field("Unauthorized Processes", "num", "Number of running programs that are not on the approved list."),
     Field("Files Encrypted Per Minute", "num", "Highest rate at which files were encrypted. A very high rate is typical of ransomware."),
     Field("Endpoint Protection", ["Running", "Stopped"], "Whether the endpoint protection agent is working."),
     Field("Persistence Changes", "num", "New startup items, scheduled jobs or services added in the last 24 hours."),
     Field("Analyst Verdict", ["Not Infected", "Suspected", "Confirmed"], "Conclusion recorded by a human analyst."),
     Field("Network State", ["Connected", "Isolated"], "Whether the endpoint can still communicate on the network.")],
    base4,
    [Rule("Rapid file encryption", "Critical", ["Files Encrypted Per Minute"], lambda d: d["Files Encrypted Per Minute"] >= 100,
          {"Files Encrypted Per Minute": (100, 900), "Analyst Verdict": "Suspected"},
          "Fails when 100 or more files are encrypted per minute.",
          "This speed is typical of ransomware locking files. Data loss may already be in progress.",
          "Isolate the endpoint now, preserve its memory and disk, and check shared folders and backups."),
     Rule("Confirmed infection still connected", "Critical", ["Analyst Verdict", "Network State"],
          lambda d: (d["Analyst Verdict"] == "Confirmed") & (d["Network State"] == "Connected"),
          {"Analyst Verdict": "Confirmed", "Network State": "Connected"},
          "Fails when an analyst has confirmed infection and the endpoint is still Connected.",
          "A known compromised computer can still reach other systems and spread the attack.",
          "Isolate the endpoint immediately, then rebuild it from a trusted image."),
     Rule("Malicious files present", "High", ["File Reputation"], lambda d: d["File Reputation"] == "Malicious",
          {"File Reputation": "Malicious", "Analyst Verdict": "Suspected"},
          "Fails when any file has a Malicious reputation.",
          "A program known to be harmful is on the endpoint, whether or not it has run.",
          "Quarantine the file, search every endpoint for the same file, and find how it arrived."),
     Rule("Unauthorized processes running", "High", ["Unauthorized Processes"], lambda d: d["Unauthorized Processes"] > 0,
          {"Unauthorized Processes": (1, 8)}, "Fails when any unapproved process is running.",
          "Software outside the approved list is active. It may be harmless, but the allowlist did not stop it.",
          "Stop the process, identify its origin and enforce application allowlisting."),
     Rule("Endpoint protection stopped", "High", ["Endpoint Protection"], lambda d: d["Endpoint Protection"] == "Stopped",
          {"Endpoint Protection": "Stopped"}, "Fails when the protection agent is Stopped.",
          "The endpoint is unprotected and invisible to the security team. Attackers often stop protection before they act.",
          "Restart the agent, turn on tamper protection and investigate who stopped it."),
     Rule("Suspicious persistence changes", "Medium", ["Persistence Changes"], lambda d: d["Persistence Changes"] >= 3,
          {"Persistence Changes": (3, 12)}, "Fails when 3 or more persistence changes occur in 24 hours.",
          "Something is arranging to start again after a restart, which is a common malware habit. Software installation can look similar.",
          "Compare the changes with approved installations and remove any that cannot be explained.")],
    [("Endpoint\nsensor data", 0, 1, S), ("File and\nprocess check", 1, 0, C), ("Encryption\nrate check", 1, 1, C), ("Protection\nhealth check", 1, 2, C),
     ("Malware or\nransomware signal", 2, 1, T), ("Isolate and\nrebuild endpoint", 3, 1, O)],
    [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5)],
    [Chart("scatter", "Unauthorized Processes", "Files Encrypted Per Minute", "Processes compared with encryption rate",
           "Each dot is one endpoint. Healthy endpoints sit in the lower left corner. Dots high on the chart may show ransomware."),
     Chart("bar", "Operating System", None, "Endpoints by operating system", "Shows whether one platform is affected more than the others.")],
    "NIST SP 800-53 controls SI-3, SI-4 and CM-7. MITRE ATTACK techniques T1486, T1059 and T1547.",
    "CrowdStrike Falcon or another endpoint detection product")


# ---------------------------------------------------------------- 5
def base5(g, n):
    src = [f"Workstation {i:02d}" for i in g.integers(1, 41, n)]
    norm = ints(g, n, 2, 4)
    return pd.DataFrame({
        "Event ID": tag("Event", n), "Account": users(g, n), "Account Type": "User", "Source System": src,
        "Destination System": systems(g, n), "Destination Criticality": pick(g, n, ["Support", "Mission Critical"], [.7, .3]),
        "Normal Servers Daily": norm, "Servers Accessed 24 Hours": np.maximum(1, norm + ints(g, n, -1, 1)),
        "Remote Method": pick(g, n, ["Application Login", "Approved Jump Host"], [.7, .3]),
        "Authentication Relationship": pick(g, n, ["Known", "New"], [.95, .05]), "Role Match": "Within Role"}
    ).assign(**{"Authentication Relationship": lambda d: np.where(d["Destination Criticality"] == "Mission Critical", "Known", d["Authentication Relationship"])})


def plant5(d, i, g):
    """A chain of hops: workstation, then server to server, ending on a mission critical system."""
    hop = [f"File Server {k:02d}" for k in g.integers(1, 5, 3)]
    src = [f"Workstation {int(g.integers(1, 41)):02d}", hop[0], f"Application Server {int(g.integers(1, 4)):02d}"]
    dst = [src[1], src[2], f"Database Server {int(g.integers(1, 4)):02d}"]
    acc = f"KNET User {int(g.integers(900, 999))}"
    for k, r in enumerate(i):
        chain, m = divmod(k, 3)
        d.loc[r, ["Account", "Source System", "Destination System"]] = [acc, src[m], dst[m]]
        d.loc[r, "Destination Criticality"] = "Mission Critical" if m == 2 else "Support"
        d.loc[r, "Authentication Relationship"] = "Known"
        d.loc[r, ["Normal Servers Daily", "Servers Accessed 24 Hours"]] = [2, int(g.integers(9, 20))]


UC5 = UseCase(
    5, "Lateral Movement Detection", "Monitoring and Response", "High",
    "Determine whether an attacker who gains access to one system can move to other systems.",
    "Login events are compared with each account's normal reach, role and approved remote access method. Flagged events are then joined into a graph to show possible attack paths.",
    "Potential internal compromise is identified and its spread is prevented.",
    [Field("Event ID", "id", "Unique number of the login event."),
     Field("Account", "text", "Account that made the connection."),
     Field("Account Type", ["User", "Service Account"], "Whether the account belongs to a person or to software."),
     Field("Source System", "text", "System the connection came from."),
     Field("Destination System", "text", "System the connection reached."),
     Field("Destination Criticality", ["Support", "Mission Critical"], "Importance of the destination to the mission."),
     Field("Normal Servers Daily", "num", "Number of servers this account usually reaches in a day."),
     Field("Servers Accessed 24 Hours", "num", "Number of servers this account reached in the last 24 hours."),
     Field("Remote Method", ["Application Login", "Approved Jump Host", "Direct Remote Desktop", "Remote Command"], "How the account connected."),
     Field("Authentication Relationship", ["Known", "New"], "Whether this account has used this destination before."),
     Field("Role Match", ["Within Role", "Outside Role"], "Whether the destination fits the duties of the account.")],
    base5,
    [Rule("Account reaching far more servers than normal", "Critical", ["Normal Servers Daily", "Servers Accessed 24 Hours"],
          lambda d: (d["Servers Accessed 24 Hours"] >= 3 * d["Normal Servers Daily"]) & (d["Servers Accessed 24 Hours"] >= 5), plant5,
          "Fails when an account reaches at least 3 times its normal number of servers and at least 5 servers.",
          "The account is spreading across the enclave. This is how an intruder searches for valuable systems.",
          "Disable the account, isolate the source system and review every server it reached."),
     Rule("Unapproved remote administration", "High", ["Remote Method"],
          lambda d: d["Remote Method"].isin(["Direct Remote Desktop", "Remote Command"]),
          {"Remote Method": ["Direct Remote Desktop", "Remote Command"]},
          "Fails when the remote method is Direct Remote Desktop or Remote Command.",
          "The connection avoided the approved jump host, so it was not controlled or recorded.",
          "Block direct remote administration and require the approved jump host."),
     Rule("New relationship to a mission critical system", "High", ["Authentication Relationship", "Destination Criticality"],
          lambda d: (d["Authentication Relationship"] == "New") & (d["Destination Criticality"] == "Mission Critical"),
          {"Authentication Relationship": "New", "Destination Criticality": "Mission Critical", "Destination System": ["Database Server 01", "Database Server 02", "Database Server 03"]},
          "Fails when an account reaches a Mission Critical system for the first time.",
          "The account has no history with an important system. New duties can explain it, but so can stolen credentials.",
          "Confirm the business reason with the system owner and remove access if there is none."),
     Rule("Service account used from a workstation", "High", ["Account Type", "Source System"],
          lambda d: (d["Account Type"] == "Service Account") & d["Source System"].astype(str).str.startswith("Workstation"),
          {"Account": "KNET Service 01", "Account Type": "Service Account", "Source System": ["Workstation 07", "Workstation 21"]},
          "Fails when a Service Account connects from a workstation.",
          "Service accounts should run only on servers. Use from a workstation suggests the password has been taken.",
          "Change the service account password and limit it to named servers."),
     Rule("Access outside normal responsibilities", "Medium", ["Role Match"], lambda d: d["Role Match"] == "Outside Role",
          {"Role Match": "Outside Role"}, "Fails when the destination is Outside Role.",
          "The account can open systems that its owner does not need for work.",
          "Review the access with the supervisor and remove what is not required.")],
    [("First system\ncompromised", 0, 1, T), ("Login event\nrecords", 1, 0, S), ("Remote access\nmethod check", 1, 2, C), ("Normal behavior\ncomparison", 2, 0, C),
     ("Attack path\ngraph", 2, 2, T), ("Contain account\nand source system", 3, 1, O)],
    [(0, 1), (0, 2), (1, 3), (2, 4), (3, 5), (4, 5)],
    [Chart("network", "Source System", "Destination System", "Attack path graph of flagged connections",
           "Each circle is a system and each line is a flagged connection. Read from left to right: workstations, then servers. Red circles are mission critical systems."),
     Chart("scatter", "Normal Servers Daily", "Servers Accessed 24 Hours", "Normal reach compared with actual reach",
           "Each dot is one login event. Dots high on the chart reached many more servers than is normal for that account.")],
    "NIST SP 800-53 controls AC-4, AC-6 and SI-4. MITRE ATTACK techniques T1021, T1078 and T1550.",
    "Zeek, Splunk or Microsoft Sentinel, Neo4j")


# ---------------------------------------------------------------- 6
def base6(g, n):
    patch = pick(g, n, ["Installed", "Missing"], [.75, .25])
    miss = patch == "Missing"
    return pd.DataFrame({
        "Finding ID": tag("Vulnerability", n), "System": systems(g, n),
        "Device Type": pick(g, n, ["Server", "Workstation", "Network Appliance"], [.5, .35, .15]),
        "Severity Score": np.round(g.uniform(2, 10, n), 1), "Patch Status": patch,
        "Days Open": np.where(miss, ints(g, n, 1, 14), ints(g, n, 1, 90)),
        "Known Exploited": np.where(miss, "No", pick(g, n, YN, [.1, .9])),
        "Exposed Outside Enclave": pick(g, n, YN, [.15, .85]), "Operating System Support": "Supported",
        "Misconfiguration": pick(g, n, ["None", "Minor"], [.85, .15]), "Mission Impact": pick(g, n, ["Low", "Moderate", "High"], [.4, .4, .2])})


UC6 = UseCase(
    6, "Vulnerability and Patch Compliance", "Endpoint Protection", "High",
    "Determine whether the enclave contains exploitable software weaknesses.",
    "Every vulnerability is ranked by severity score, known exploitation, exposure, time open and mission impact. This shows what to fix first, instead of only counting weaknesses.",
    "A prioritized remediation plan is produced from severity, exposure, exploitability and mission impact.",
    [Field("Finding ID", "id", "Unique number of the vulnerability finding."),
     Field("System", "text", "System on which the weakness was found."),
     Field("Device Type", ["Server", "Workstation", "Network Appliance"], "Kind of device affected."),
     Field("Severity Score", "num", "Technical severity from 0 to 10. A score of 9 or more is critical."),
     Field("Patch Status", ["Installed", "Missing"], "Whether the correcting update has been installed."),
     Field("Days Open", "num", "Number of days since the weakness was found."),
     Field("Known Exploited", YN, "Whether attackers are known to be using this weakness."),
     Field("Exposed Outside Enclave", YN, "Whether the system can be reached from outside the enclave."),
     Field("Operating System Support", ["Supported", "Unsupported"], "Whether the vendor still provides security updates."),
     Field("Misconfiguration", ["None", "Minor", "Critical"], "Most serious configuration mistake found on the system."),
     Field("Mission Impact", ["Low", "Moderate", "High"], "Effect on the mission if this system is lost.")],
    base6,
    [Rule("Known exploited weakness not patched", "Critical", ["Known Exploited", "Patch Status"],
          lambda d: (d["Known Exploited"] == "Yes") & (d["Patch Status"] == "Missing"),
          {"Known Exploited": "Yes", "Patch Status": "Missing", "Days Open": (1, 14), "Severity Score": [8.1, 8.8, 9.8]},
          "Fails when a weakness is Known Exploited and the patch is Missing.",
          "Attackers already have a working method for this weakness. It is the most urgent kind of patch.",
          "Patch now. If that is not possible, isolate the system until it can be patched."),
     Rule("Critical patches overdue", "Critical", ["Severity Score", "Patch Status", "Days Open"],
          lambda d: (d["Severity Score"] >= 9) & (d["Patch Status"] == "Missing") & (d["Days Open"] > 15),
          {"Severity Score": [9.1, 9.8, 10.0], "Patch Status": "Missing", "Days Open": (16, 120), "Known Exploited": "No", "Device Type": ["Server", "Workstation"]},
          "Fails when a weakness scored 9 or more is unpatched after 15 days.",
          "A very serious weakness has stayed open beyond the target time, giving attackers more opportunity.",
          "Schedule an emergency maintenance window and report progress each day until closed."),
     Rule("Unsupported operating systems", "High", ["Operating System Support"], lambda d: d["Operating System Support"] == "Unsupported",
          {"Operating System Support": "Unsupported"}, "Fails when the operating system is Unsupported.",
          "The vendor no longer issues updates, so new weaknesses will never be corrected.",
          "Replace or upgrade the system. Until then, isolate it and document the accepted risk."),
     Rule("Network appliances not patched", "High", ["Device Type", "Patch Status", "Days Open"],
          lambda d: (d["Device Type"] == "Network Appliance") & (d["Patch Status"] == "Missing") & (d["Days Open"] > 30),
          {"Device Type": "Network Appliance", "Patch Status": "Missing", "Days Open": (31, 80), "Severity Score": [6.5, 7.2, 8.0], "Known Exploited": "No"},
          "Fails when a Network Appliance patch is Missing for more than 30 days.",
          "Firewalls, routers and gateways guard the enclave. A weakness in one can bypass every control behind it.",
          "Patch the appliance and add network devices to the monthly patch cycle."),
     Rule("Critical misconfigurations", "High", ["Misconfiguration"], lambda d: d["Misconfiguration"] == "Critical",
          {"Misconfiguration": "Critical"}, "Fails when the misconfiguration level is Critical.",
          "The software may be up to date, but its settings leave it open to attack.",
          "Correct the setting, then apply the approved baseline to all similar systems."),
     Rule("Lower severity patches overdue", "Medium", ["Severity Score", "Patch Status", "Days Open"],
          lambda d: (d["Severity Score"] < 9) & (d["Patch Status"] == "Missing") & (d["Days Open"] > 90),
          {"Severity Score": [4.3, 5.5, 6.1], "Patch Status": "Missing", "Days Open": (91, 300), "Known Exploited": "No", "Device Type": ["Server", "Workstation"]},
          "Fails when a weakness scored below 9 is unpatched after 90 days.",
          "Each one is less serious alone, but attackers can combine several to gain control.",
          "Include these patches in the next regular maintenance window.")],
    [("Vulnerability\nscan results", 0, 0, S), ("Asset and\nmission records", 0, 2, S), ("Severity and\nexploit check", 1, 0, C), ("Exposure and\nimpact check", 1, 2, C),
     ("Exploitable\nweakness", 2, 1, T), ("Prioritized\nremediation plan", 3, 1, O)],
    [(0, 2), (1, 3), (2, 4), (3, 4), (4, 5)],
    [Chart("scatter", "Days Open", "Severity Score", "Time open compared with severity",
           "Each dot is one vulnerability. Red dots in the upper right are both severe and overdue, so they come first."),
     Chart("heat", "Device Type", "Mission Impact", "Flagged weaknesses by device and mission impact",
           "Rows are device types and columns are mission impact. Higher numbers under High show where failures would hurt most.")],
    "NIST SP 800-53 controls RA-5, SI-2 and CM-6. MITRE ATTACK techniques T1190 and T1068.",
    "Tenable or another vulnerability scanner")


# ---------------------------------------------------------------- 7
def base7(g, n):
    norm = ints(g, n, 10, 60)
    method = pick(g, n, ["Approved Gateway", "File Download", "Cloud Upload", "Removable Media", "Database Export"], [.5, .25, .1, .05, .1])
    return pd.DataFrame({
        "Transfer ID": tag("Transfer", n), "User": users(g, n), "Data Classification": pick(g, n, ["Public", "Internal", "Sensitive"], [.3, .5, .2]),
        "Transfer Method": method, "Normal Daily Megabytes": norm, "Transfer Megabytes": np.maximum(1, (norm * g.uniform(.2, 1.8, n)).astype(int)),
        "Destination Status": "Approved", "Transfer Approval": "Approved", "Encrypted": "Yes", "Hour of Day": ints(g, n, 7, 18)})


UC7 = UseCase(
    7, "Data Exfiltration Detection", "Data Protection", "High",
    "Determine whether sensitive information is leaving the enclave without authorization.",
    "Each transfer is compared with the user's normal daily volume, the approval on file, the destination status, the transfer method and the protection of the data.",
    "Suspicious data movement is identified and potential disclosure is investigated.",
    [Field("Transfer ID", "id", "Unique number of the data transfer."),
     Field("User", "text", "User who moved the data."),
     Field("Data Classification", ["Public", "Internal", "Sensitive"], "Sensitivity of the data."),
     Field("Transfer Method", ["Approved Gateway", "File Download", "Cloud Upload", "Removable Media", "Database Export"], "How the data was moved."),
     Field("Normal Daily Megabytes", "num", "Average amount of data this user moves in a day."),
     Field("Transfer Megabytes", "num", "Amount of data in this transfer."),
     Field("Destination Status", ["Approved", "Not Approved"], "Whether the receiving location is on the approved list."),
     Field("Transfer Approval", ["Approved", "Not Approved"], "Whether this transfer had permission."),
     Field("Encrypted", YN, "Whether the data was encrypted while it moved."),
     Field("Hour of Day", "num", "Hour at which the transfer started, from 0 to 23.")],
    base7,
    [Rule("Large transfer to an unapproved destination", "Critical", ["Transfer Megabytes", "Normal Daily Megabytes", "Destination Status"],
          lambda d: (d["Transfer Megabytes"] >= 10 * d["Normal Daily Megabytes"]) & (d["Destination Status"] == "Not Approved"),
          {"Normal Daily Megabytes": (10, 40), "Transfer Megabytes": (2000, 9000), "Destination Status": "Not Approved", "Transfer Method": "Approved Gateway", "Data Classification": "Sensitive", "Hour of Day": (0, 5)},
          "Fails when a transfer is at least 10 times the normal daily volume and the destination is Not Approved.",
          "A large amount of data has gone somewhere it should not. This is the clearest sign of data theft.",
          "Block the destination, preserve the logs, suspend the account and begin a disclosure investigation."),
     Rule("Unauthorized cloud uploads", "High", ["Transfer Method", "Transfer Approval"],
          lambda d: (d["Transfer Method"] == "Cloud Upload") & (d["Transfer Approval"] == "Not Approved"),
          {"Transfer Method": "Cloud Upload", "Transfer Approval": "Not Approved"},
          "Fails when a Cloud Upload is Not Approved.",
          "Data is being placed in a cloud service that the organization does not control.",
          "Block unapproved cloud services and ask the user to remove the uploaded data."),
     Rule("Unauthorized removable media", "High", ["Transfer Method", "Transfer Approval"],
          lambda d: (d["Transfer Method"] == "Removable Media") & (d["Transfer Approval"] == "Not Approved"),
          {"Transfer Method": "Removable Media", "Transfer Approval": "Not Approved"},
          "Fails when a Removable Media transfer is Not Approved.",
          "Data has been copied to a device that can be carried out of the building.",
          "Recover the device, review its contents and disable removable storage by policy."),
     Rule("Unauthorized database exports", "High", ["Transfer Method", "Transfer Approval"],
          lambda d: (d["Transfer Method"] == "Database Export") & (d["Transfer Approval"] == "Not Approved"),
          {"Transfer Method": "Database Export", "Transfer Approval": "Not Approved"},
          "Fails when a Database Export is Not Approved.",
          "A single export can contain thousands of records, so one event can become a major disclosure.",
          "Identify the tables exported, limit export rights and alert on future exports."),
     Rule("Sensitive data moved without encryption", "Medium", ["Data Classification", "Encrypted"],
          lambda d: (d["Data Classification"] == "Sensitive") & (d["Encrypted"] == "No"),
          {"Data Classification": "Sensitive", "Encrypted": "No"},
          "Fails when Sensitive data is not encrypted.",
          "Anyone able to watch the network could read the data as it moved.",
          "Require encrypted transfer for all sensitive data and block unencrypted methods."),
     Rule("Unusually large downloads", "Medium", ["Transfer Method", "Transfer Megabytes", "Normal Daily Megabytes"],
          lambda d: (d["Transfer Method"] == "File Download") & (d["Transfer Megabytes"] >= 10 * d["Normal Daily Megabytes"]),
          {"Transfer Method": "File Download", "Normal Daily Megabytes": (10, 40), "Transfer Megabytes": (600, 3000)},
          "Fails when a File Download is at least 10 times the normal daily volume.",
          "The user may be collecting data before removing it. A project deadline can look the same.",
          "Ask the user and supervisor for the reason and watch for later outbound transfers.")],
    [("Enclave files\nand databases", 0, 1, S), ("Volume compared\nwith normal", 1, 0, C), ("Method and\napproval check", 1, 1, C), ("Destination\ncheck", 1, 2, C),
     ("Possible data\ntheft", 2, 1, T), ("Block destination\nand investigate", 3, 1, O)],
    [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5)],
    [Chart("scatter", "Normal Daily Megabytes", "Transfer Megabytes", "Normal volume compared with this transfer",
           "Each dot is one transfer. Most sit near the bottom. Dots high on the chart moved far more data than usual."),
     Chart("bar", "Transfer Method", None, "Transfers by method", "Shows which route was used in the flagged transfers so the right control can be tightened.")],
    "NIST SP 800-53 controls AC-4, SC-7, SI-4 and MP-7. MITRE ATTACK techniques T1048, T1052 and T1567.",
    "Data loss prevention product, Zeek, Splunk or Microsoft Sentinel")


# ---------------------------------------------------------------- 8
def base8(g, n):
    ns, nd = ints(g, n, 5, 20), ints(g, n, 20, 120)
    return pd.DataFrame({
        "User ID": tag("KNET User", n), "Department": pick(g, n, DEPTS), "Files Outside Role": ints(g, n, 0, 2),
        "Unusual Hour Sessions": ints(g, n, 0, 2), "Normal Sensitive Files": ns, "Sensitive Files Opened": np.maximum(0, ns + ints(g, n, -4, 6)),
        "Normal Download Megabytes": nd, "Download Megabytes": (nd * g.uniform(.3, 2, n)).astype(int),
        "Unapproved Permission Changes": 0, "Control Bypass Attempts": pick(g, n, [0, 1], [.95, .05]).astype(int)})


UC8 = UseCase(
    8, "Insider Threat Detection", "Monitoring and Response", "High",
    "Identify unusual user behavior that may indicate malicious or compromised insider activity.",
    "Each user is compared with that user's own normal behavior and with assigned duties. Results are leads for an authorized human reviewer. They are not proof of wrongdoing.",
    "Suspicious activity is identified while privacy, authorization and human review are preserved.",
    [Field("User ID", "id", "Identifier of the user. Names are left out to protect privacy."),
     Field("Department", "text", "Business unit of the user."),
     Field("Files Outside Role", "num", "Files opened in 7 days that do not relate to the user's duties."),
     Field("Unusual Hour Sessions", "num", "Sessions in 7 days outside the user's normal working hours."),
     Field("Normal Sensitive Files", "num", "Sensitive files this user usually opens in 7 days."),
     Field("Sensitive Files Opened", "num", "Sensitive files this user opened in the last 7 days."),
     Field("Normal Download Megabytes", "num", "Data this user usually downloads in 7 days."),
     Field("Download Megabytes", "num", "Data this user downloaded in the last 7 days."),
     Field("Unapproved Permission Changes", "num", "Changes to access rights made without approval."),
     Field("Control Bypass Attempts", "num", "Attempts to turn off or avoid a security control.")],
    base8,
    [Rule("Attempts to bypass security controls", "Critical", ["Control Bypass Attempts"], lambda d: d["Control Bypass Attempts"] >= 2,
          {"Control Bypass Attempts": (2, 10)}, "Fails when there are 2 or more bypass attempts.",
          "The user tried more than once to avoid a protection. Repetition suggests intent or a compromised account.",
          "Refer to the authorized insider threat team at once and preserve the evidence."),
     Rule("Unapproved permission changes", "High", ["Unapproved Permission Changes"], lambda d: d["Unapproved Permission Changes"] > 0,
          {"Unapproved Permission Changes": (1, 6)}, "Fails when any permission change was not approved.",
          "Someone changed who can see or do what, outside the approval process.",
          "Reverse the change and confirm who requested it and why."),
     Rule("Unusual access to sensitive files", "High", ["Sensitive Files Opened", "Normal Sensitive Files"],
          lambda d: (d["Sensitive Files Opened"] >= 3 * d["Normal Sensitive Files"]) & (d["Sensitive Files Opened"] >= 10),
          {"Normal Sensitive Files": (5, 12), "Sensitive Files Opened": (45, 150)},
          "Fails when sensitive files opened are at least 3 times normal and at least 10.",
          "The user is reading far more sensitive material than usual.",
          "Ask the supervisor whether current work explains it, then review the list of files."),
     Rule("Unusual download volume", "High", ["Download Megabytes", "Normal Download Megabytes"],
          lambda d: d["Download Megabytes"] >= 5 * d["Normal Download Megabytes"],
          {"Normal Download Megabytes": (20, 80), "Download Megabytes": (500, 4000)},
          "Fails when downloads are at least 5 times normal.",
          "A large collection of data can come before removal from the enclave.",
          "Check where the data was saved and compare with the data exfiltration use case."),
     Rule("Access outside assigned responsibilities", "Medium", ["Files Outside Role"], lambda d: d["Files Outside Role"] >= 5,
          {"Files Outside Role": (5, 40)}, "Fails when 5 or more files outside the role were opened.",
          "Access rights may be too broad, or the user may be exploring.",
          "Reduce access to what the role needs and review the activity with the supervisor."),
     Rule("Unusual working hours", "Low", ["Unusual Hour Sessions"], lambda d: d["Unusual Hour Sessions"] >= 4,
          {"Unusual Hour Sessions": (4, 7)}, "Fails when 4 or more sessions in 7 days were at unusual hours.",
          "This is a weak signal alone. It matters only when combined with other findings.",
          "Record the result and review it only if another control also fails for the same user.")],
    [("User activity\nrecords", 0, 1, S), ("Personal normal\nbehavior", 1, 0, C), ("Assigned duties\ncomparison", 1, 2, C), ("Unusual\nbehavior lead", 2, 1, T), ("Authorized human\nreview", 3, 0, C), ("Protect data\nand privacy", 3, 2, O)],
    [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (4, 5)],
    [Chart("scatter", "Sensitive Files Opened", "Download Megabytes", "Sensitive access compared with downloads",
           "Each dot is one user. Dots in the upper right both opened many sensitive files and downloaded a lot of data."),
     Chart("bar", "Department", None, "Users by department", "Shows how leads are spread. A department with many leads may simply have broad access rights.")],
    "NIST SP 800-53 controls AC-6, AU-6 and PM-12. MITRE ATTACK techniques T1078, T1213 and T1098.",
    "User behavior analytics, Splunk or Microsoft Sentinel")


# ---------------------------------------------------------------- 9
def base9(g, n):
    d = pd.DataFrame({
        "Request ID": tag("Request", n), "User": users(g, n), "Application Sensitivity": pick(g, n, ["Standard", "Sensitive"], [.6, .4]),
        "Multifactor Result": pick(g, n, ["Passed", "Not Performed"], [.96, .04]), "Device Compliance": pick(g, n, ["Compliant", "Noncompliant"], [.94, .06]),
        "Role Entitlement": pick(g, n, ["Entitled", "Not Entitled"], [.95, .05]), "Risk Signal": pick(g, n, ["Low", "High"], [.95, .05]),
        "Identity Rechecked": "Yes", "Session Limit Hours": 8, "Session Age Hours": ints(g, n, 0, 7), "Application Authorization": "Enforced"})
    bad = (d["Multifactor Result"] == "Not Performed") | (d["Device Compliance"] == "Noncompliant") | (d["Role Entitlement"] == "Not Entitled")
    d["Access Decision"] = np.where(bad, "Denied", "Granted")
    return d


OK9 = {"Multifactor Result": "Passed", "Device Compliance": "Compliant", "Role Entitlement": "Entitled", "Risk Signal": "Low", "Access Decision": "Granted"}
granted = lambda d: d["Access Decision"] == "Granted"

UC9 = UseCase(
    9, "Zero Trust Policy Validation", "Identity and Access", "High",
    "Determine whether the enclave actually follows Zero Trust principles.",
    "Each access request is examined for identity, device, role, risk and session checks. A control fails only when access was granted although a check should have stopped it.",
    "Policy gaps are identified, and access is verified as denied or restricted when required.",
    [Field("Request ID", "id", "Unique number of the access request."),
     Field("User", "text", "User who made the request."),
     Field("Application Sensitivity", ["Standard", "Sensitive"], "Importance of the application requested."),
     Field("Multifactor Result", ["Passed", "Not Performed"], "Whether a second proof of identity was completed."),
     Field("Device Compliance", ["Compliant", "Noncompliant"], "Whether the device met security requirements."),
     Field("Role Entitlement", ["Entitled", "Not Entitled"], "Whether the user's role includes this application."),
     Field("Risk Signal", ["Low", "High"], "Risk level calculated during the session."),
     Field("Identity Rechecked", YN, "Whether identity was verified again when risk changed."),
     Field("Session Limit Hours", "num", "Longest permitted session."),
     Field("Session Age Hours", "num", "Actual length of the session."),
     Field("Application Authorization", ["Enforced", "Not Enforced"], "Whether the application itself checked permission."),
     Field("Access Decision", ["Granted", "Restricted", "Denied"], "What the policy engine decided.")],
    base9,
    [Rule("Access granted without multifactor check", "Critical", ["Multifactor Result", "Access Decision"],
          lambda d: (d["Multifactor Result"] == "Not Performed") & granted(d), {**OK9, "Multifactor Result": "Not Performed"},
          "Fails when access is Granted and the multifactor check was Not Performed.",
          "A stolen password alone is enough to enter. Multifactor protection is not being enforced everywhere.",
          "Require multifactor authentication for every application and remove all exceptions."),
     Rule("Noncompliant device reached a sensitive application", "High", ["Device Compliance", "Application Sensitivity", "Access Decision"],
          lambda d: (d["Device Compliance"] == "Noncompliant") & (d["Application Sensitivity"] == "Sensitive") & granted(d),
          {**OK9, "Device Compliance": "Noncompliant", "Application Sensitivity": "Sensitive"},
          "Fails when a Noncompliant device is Granted access to a Sensitive application.",
          "The user may be genuine, but the device may be infected or unpatched.",
          "Deny sensitive applications to noncompliant devices and guide the user to repair the device."),
     Rule("Access beyond role entitlement", "High", ["Role Entitlement", "Access Decision"],
          lambda d: (d["Role Entitlement"] == "Not Entitled") & granted(d), {**OK9, "Role Entitlement": "Not Entitled"},
          "Fails when a user who is Not Entitled is Granted access.",
          "Least privilege is not working. Users can open applications that their role does not include.",
          "Correct the role mapping and set the default decision to deny."),
     Rule("High risk session not rechecked", "High", ["Risk Signal", "Identity Rechecked", "Access Decision"],
          lambda d: (d["Risk Signal"] == "High") & (d["Identity Rechecked"] == "No") & granted(d), {**OK9, "Risk Signal": "High", "Identity Rechecked": "No"},
          "Fails when a High risk session continues as Granted and identity was not rechecked.",
          "Trust was given once and never reviewed. Zero Trust requires continuous verification.",
          "Connect risk signals to the policy engine so that rising risk forces a new identity check."),
     Rule("Application authorization not enforced", "High", ["Application Authorization", "Access Decision"],
          lambda d: (d["Application Authorization"] == "Not Enforced") & granted(d), {**OK9, "Application Authorization": "Not Enforced"},
          "Fails when access is Granted and the application did not check permission.",
          "Anyone who passes the front door can use every function inside the application.",
          "Add permission checks inside the application for every sensitive function."),
     Rule("Sessions longer than the limit", "Medium", ["Session Age Hours", "Session Limit Hours", "Access Decision"],
          lambda d: (d["Session Age Hours"] > d["Session Limit Hours"]) & granted(d), {**OK9, "Session Limit Hours": 8, "Session Age Hours": (10, 72)},
          "Fails when a Granted session is older than its limit.",
          "A session left open can be used by someone else at the same device or by stolen session data.",
          "Enforce automatic session expiration at the policy engine.")],
    [("Access request", 0, 1, S), ("Identity and\nmultifactor check", 1, 0, C), ("Device compliance\ncheck", 1, 1, C), ("Role and risk\ncheck", 1, 2, C), ("Policy decision\nis tested", 2, 1, C), ("Grant, restrict\nor deny", 3, 1, O)],
    [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5)],
    [Chart("heat", "Device Compliance", "Access Decision", "Flagged requests by device state and decision",
           "Flagged requests should never appear under Granted. Each number there is a request that policy should have stopped."),
     Chart("hist", "Session Age Hours", None, "Session length", "Shows how long sessions lasted. The dashed line marks the 8 hour limit used in the synthetic data.", 8)],
    "NIST SP 800-207. NIST SP 800-53 controls AC-3, AC-6, AC-12 and IA-2. MITRE ATTACK technique T1078.",
    "Identity provider, device manager, policy engine")


# ---------------------------------------------------------------- 10
def base10(g, n):
    act = pick(g, n, ["Allow", "Deny"], [.7, .3])
    return pd.DataFrame({
        "Rule ID": tag("Firewall Rule", n), "Firewall": [f"Firewall {i:02d}" for i in g.integers(1, 7, n)],
        "Direction": pick(g, n, ["Inbound", "Outbound", "Internal"]), "Rule Action": act,
        "Source Scope": np.where(act == "Deny", "Any Source", "Specific Source"), "Service Port": pick(g, n, [22, 53, 443, 8443]).astype(int),
        "Justification": "Documented", "Days Since Review": ints(g, n, 5, 300), "Rule Logging": "Enabled",
        "Intrusion Alert Coverage": "Covered", "Test Result": "As Expected"})


UC10 = UseCase(
    10, "Firewall and Intrusion Prevention Effectiveness", "Network Protection", "High",
    "Ensure network protection controls are working.",
    "Every firewall rule is reviewed for scope, risky ports, justification, review date, logging and intrusion alert coverage, and is compared with the result of authorized test traffic.",
    "Gaps in perimeter and internal network protection are identified.",
    [Field("Rule ID", "id", "Unique number of the firewall rule."),
     Field("Firewall", "text", "Firewall device that holds the rule."),
     Field("Direction", ["Inbound", "Outbound", "Internal"], "Direction of the traffic."),
     Field("Rule Action", ["Allow", "Deny"], "What the rule is written to do."),
     Field("Source Scope", ["Specific Source", "Any Source"], "Whether the rule applies to named sources or to everyone."),
     Field("Service Port", "num", "Network port controlled by the rule."),
     Field("Justification", ["Documented", "Missing"], "Whether a business reason is on file."),
     Field("Days Since Review", "num", "Days since a person last reviewed the rule."),
     Field("Rule Logging", ["Enabled", "Disabled"], "Whether use of the rule is recorded."),
     Field("Intrusion Alert Coverage", ["Covered", "Not Covered"], "Whether the intrusion prevention system raised an alert for test traffic."),
     Field("Test Result", ["As Expected", "Unexpectedly Allowed"], "Result of sending authorized test traffic.")],
    base10,
    [Rule("Inbound access open to any source", "Critical", ["Direction", "Rule Action", "Source Scope"],
          lambda d: (d["Direction"] == "Inbound") & (d["Rule Action"] == "Allow") & (d["Source Scope"] == "Any Source"),
          {"Direction": "Inbound", "Rule Action": "Allow", "Source Scope": "Any Source", "Service Port": 443},
          "Fails when an Inbound rule Allows Any Source.",
          "Anyone who can reach the firewall can pass through it. The perimeter is open at this point.",
          "Limit the rule to named sources or remove it."),
     Rule("Test traffic unexpectedly allowed", "High", ["Test Result"], lambda d: d["Test Result"] == "Unexpectedly Allowed",
          {"Test Result": "Unexpectedly Allowed"}, "Fails when test traffic was Unexpectedly Allowed.",
          "The firewall does not do what its rules say. Rule order or a hidden exception is a common cause.",
          "Trace the matching rule, correct the order and run the same test again."),
     Rule("Risky service ports open inbound", "High", ["Direction", "Rule Action", "Service Port"],
          lambda d: (d["Direction"] == "Inbound") & (d["Rule Action"] == "Allow") & d["Service Port"].isin([21, 23, 445, 3389]),
          {"Direction": "Inbound", "Rule Action": "Allow", "Source Scope": "Specific Source", "Service Port": [21, 23, 445, 3389]},
          "Fails when an Inbound Allow rule uses port 21, 23, 445 or 3389.",
          "These ports carry file transfer, remote login, file sharing and remote desktop. Attackers search for them constantly.",
          "Close the port or place the service behind a secure gateway."),
     Rule("Outbound access without justification", "High", ["Direction", "Rule Action", "Justification"],
          lambda d: (d["Direction"] == "Outbound") & (d["Rule Action"] == "Allow") & (d["Justification"] == "Missing"),
          {"Direction": "Outbound", "Rule Action": "Allow", "Source Scope": "Specific Source", "Justification": "Missing"},
          "Fails when an Outbound Allow rule has no justification.",
          "Unexplained outbound paths can be used to send data out or to contact an attacker.",
          "Find the owner, document the reason or remove the rule."),
     Rule("Intrusion alerts missing", "High", ["Intrusion Alert Coverage"], lambda d: d["Intrusion Alert Coverage"] == "Not Covered",
          {"Intrusion Alert Coverage": "Not Covered"}, "Fails when test traffic produced no intrusion alert.",
          "An attack using this path would not be noticed.",
          "Add or tune the detection signature and confirm that an alert is raised."),
     Rule("Rules overdue for review", "Medium", ["Days Since Review"], lambda d: d["Days Since Review"] > 365,
          {"Days Since Review": (366, 1200)}, "Fails when a rule has not been reviewed for more than 365 days.",
          "Old rules often outlive their purpose and quietly widen access.",
          "Review the rule with its owner and set an expiration date."),
     Rule("Rule logging disabled", "Medium", ["Rule Logging"], lambda d: d["Rule Logging"] == "Disabled",
          {"Rule Logging": "Disabled"}, "Fails when logging is Disabled.",
          "Traffic passes without leaving evidence, which weakens any later investigation.",
          "Enable logging and confirm that records reach the central monitoring system.")],
    [("Firewall rules", 0, 0, S), ("Authorized\ntest traffic", 0, 2, S), ("Rule scope and\nreview check", 1, 0, C), ("Alert and\nlogging check", 1, 2, C), ("Protection gap", 2, 1, T), ("Correct rule\nand retest", 3, 1, O)],
    [(0, 2), (1, 3), (2, 4), (3, 4), (4, 5)],
    [Chart("hist", "Days Since Review", None, "Age of firewall rule reviews", "Shows how long ago rules were reviewed. The dashed line marks the 365 day limit. Bars to the right are overdue.", 365),
     Chart("heat", "Firewall", "Direction", "Flagged rules by firewall and direction", "Shows which device and traffic direction need attention first.")],
    "NIST SP 800-53 controls SC-7, SI-4, AU-12 and CM-7. NIST SP 800-115. MITRE ATTACK techniques T1190 and T1046.",
    "Firewall manager, Suricata, Zeek")


# ---------------------------------------------------------------- 11
def base11(g, n):
    kind = pick(g, n, ["Workstation", "Server"], [.7, .3])
    rep = pick(g, n, ["Trusted", "Unknown", "Malicious"], [.88, .1, .02])
    dom = [f"{w}{i}.example.com" for w, i in zip(pick(g, n, ["portal", "updates", "mail", "files", "maps"]), g.integers(1, 60, n))]
    return pd.DataFrame({
        "Query ID": tag("Query", n), "Source System": [f"{k} {i:02d}" for k, i in zip(kind, g.integers(1, 41, n))], "System Type": kind, "Domain": dom,
        "Domain Reputation": rep, "Domain Age Days": ints(g, n, 200, 4000), "Query Length": ints(g, n, 12, 40), "Queries Per Hour": ints(g, n, 1, 60),
        "Timing Variation Percent": ints(g, n, 20, 95), "Server Traffic Approval": np.where(kind == "Server", "Approved", "Not Applicable"),
        "Response": np.where(rep == "Malicious", "Blocked", "Resolved")})


UC11 = UseCase(
    11, "Domain Name and Command Channel Detection", "Network Protection", "High",
    "Identify communications with suspicious external infrastructure.",
    "Domain name requests are compared with reputation and age information, and their length, frequency and timing are examined for hidden messages and automatic check in patterns.",
    "Potential command and control communications are identified and affected systems are investigated.",
    [Field("Query ID", "id", "Unique number of the domain name request."),
     Field("Source System", "text", "System that made the request."),
     Field("System Type", ["Workstation", "Server"], "Kind of system that made the request."),
     Field("Domain", "text", "Internet name that was requested."),
     Field("Domain Reputation", ["Trusted", "Unknown", "Malicious"], "Rating from threat intelligence."),
     Field("Domain Age Days", "num", "Days since the domain was registered."),
     Field("Query Length", "num", "Number of characters in the request. Hidden data makes requests long."),
     Field("Queries Per Hour", "num", "Number of requests to this domain in an hour."),
     Field("Timing Variation Percent", "num", "How irregular the timing is. People are irregular. Malware is often very regular, which gives a low value."),
     Field("Server Traffic Approval", ["Approved", "Not Approved", "Not Applicable"], "Whether a server is permitted to contact this destination."),
     Field("Response", ["Resolved", "Blocked"], "Whether the request was answered or stopped.")],
    base11,
    [Rule("Contact with malicious domains", "Critical", ["Domain Reputation", "Response"],
          lambda d: (d["Domain Reputation"] == "Malicious") & (d["Response"] == "Resolved"),
          {"Domain": "control.example.net", "Domain Reputation": "Malicious", "Response": "Resolved"},
          "Fails when a request to a Malicious domain was Resolved.",
          "A system inside the enclave reached a known hostile address. It may already be under outside control.",
          "Isolate the source system, block the domain and search for other systems that contacted it."),
     Rule("Possible hidden data in requests", "High", ["Query Length", "Queries Per Hour"],
          lambda d: (d["Query Length"] >= 60) & (d["Queries Per Hour"] >= 200),
          {"Domain": "longdata.example.org", "Query Length": (60, 180), "Queries Per Hour": (200, 1500)},
          "Fails when requests have 60 or more characters and occur 200 or more times per hour.",
          "Many long requests can carry data out of the enclave inside ordinary name lookups. This is called tunneling.",
          "Block the domain, capture the traffic and determine what was sent."),
     Rule("Regular automatic check in pattern", "High", ["Timing Variation Percent", "Queries Per Hour"],
          lambda d: (d["Timing Variation Percent"] <= 5) & (d["Queries Per Hour"] >= 10),
          {"Domain": "signal.example.net", "Timing Variation Percent": (0, 5), "Queries Per Hour": (10, 60)},
          "Fails when timing variation is 5 percent or less with 10 or more requests per hour.",
          "The system calls out like a clock. Malware does this to ask for instructions, and some update tools do too.",
          "Identify the program making the requests and isolate the system if it is not approved."),
     Rule("Unexpected external traffic from servers", "High", ["System Type", "Server Traffic Approval", "Response"],
          lambda d: (d["System Type"] == "Server") & (d["Server Traffic Approval"] == "Not Approved") & (d["Response"] == "Resolved"),
          {"Source System": ["Server 04", "Server 11"], "System Type": "Server", "Domain Reputation": "Unknown", "Server Traffic Approval": "Not Approved", "Response": "Resolved"},
          "Fails when a Server reaches a destination that is Not Approved.",
          "Servers should contact only a short approved list. Anything else needs an explanation.",
          "Block the traffic by default and add only documented destinations to the approved list."),
     Rule("Newly registered domains", "Medium", ["Domain Age Days", "Response"],
          lambda d: (d["Domain Age Days"] < 30) & (d["Response"] == "Resolved"),
          {"Domain": "newsite.example.org", "Domain Reputation": "Unknown", "Domain Age Days": (0, 29), "Response": "Resolved"},
          "Fails when a domain less than 30 days old was Resolved.",
          "Attackers often register a name shortly before using it. Many new names are also legitimate.",
          "Hold new domains for review and block those with no business purpose.")],
    [("Enclave system\nrequests a name", 0, 1, S), ("Reputation and\nage check", 1, 0, C), ("Length and\nvolume check", 1, 1, C), ("Timing check", 1, 2, C), ("Command channel\nsignal", 2, 1, T), ("Block domain and\nisolate system", 3, 1, O)],
    [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5)],
    [Chart("scatter", "Query Length", "Queries Per Hour", "Request length compared with request volume",
           "Each dot is one system and domain. Dots in the upper right may be carrying hidden data."),
     Chart("hist", "Timing Variation Percent", None, "Regularity of request timing", "Low values mean clocklike timing. The dashed line marks the 5 percent limit. Bars to the left deserve investigation.", 5)],
    "NIST SP 800-53 controls SC-7, SC-20 and SI-4. MITRE ATTACK techniques T1071, T1568 and T1572.",
    "Zeek, Suricata, threat intelligence feed")


# ---------------------------------------------------------------- 12
def base12(g, n):
    req = ints(g, n, 1, 6)
    return pd.DataFrame({
        "Interface ID": tag("Interface", n), "Application": pick(g, n, ["Logistics Portal", "Personnel System", "Mission Planner", "Finance System", "Records Archive"]),
        "Request Type": pick(g, n, ["Read", "Create", "Update", "Delete"], [.5, .2, .2, .1]), "Authentication": "Enforced",
        "Required Permissions": req, "Granted Permissions": req, "Unauthorized Calls Accepted": 0, "Key Exposure": "None Found",
        "Rate Limit": "Configured", "Input Validation": "Passed", "Configuration": "Secure", "Requests Per Minute": ints(g, n, 5, 300)})


UC12 = UseCase(
    12, "Application and Interface Security", "Data Protection", "High",
    "Ensure enclave applications and application programming interfaces cannot be abused.",
    "Each application interface is tested for authentication, permission scope, input validation, exposed keys, request limits and secure configuration.",
    "Application weaknesses are identified before they can be exploited.",
    [Field("Interface ID", "id", "Unique number of the application interface."),
     Field("Application", "text", "Application that owns the interface."),
     Field("Request Type", ["Read", "Create", "Update", "Delete"], "What the interface does."),
     Field("Authentication", ["Enforced", "Missing"], "Whether callers must prove who they are."),
     Field("Required Permissions", "num", "Permissions the interface needs."),
     Field("Granted Permissions", "num", "Permissions the interface has been given."),
     Field("Unauthorized Calls Accepted", "num", "Test calls without permission that were wrongly accepted."),
     Field("Key Exposure", ["None Found", "Exposed"], "Whether a secret key was found in code, logs or web pages."),
     Field("Rate Limit", ["Configured", "Missing"], "Whether the number of requests is limited."),
     Field("Input Validation", ["Passed", "Failed"], "Whether harmful test input was rejected."),
     Field("Configuration", ["Secure", "Insecure"], "Result of the configuration review."),
     Field("Requests Per Minute", "num", "Average number of requests received.")],
    base12,
    [Rule("Authentication missing", "Critical", ["Authentication"], lambda d: d["Authentication"] == "Missing", {"Authentication": "Missing"},
          "Fails when authentication is Missing.", "Anyone who finds the interface can use it without logging in.",
          "Take the interface offline or require authentication before it is used again."),
     Rule("Unauthorized calls accepted", "Critical", ["Unauthorized Calls Accepted"], lambda d: d["Unauthorized Calls Accepted"] > 0, {"Unauthorized Calls Accepted": (1, 12)},
          "Fails when any unauthorized test call was accepted.", "The interface knows who is calling but does not check what they may do. One user could read or change another user's data.",
          "Add a permission check to every request and repeat the test."),
     Rule("Exposed secret keys", "High", ["Key Exposure"], lambda d: d["Key Exposure"] == "Exposed", {"Key Exposure": "Exposed"},
          "Fails when a key is Exposed.", "A secret that works like a password can be read by others.",
          "Cancel and replace the key now, then move all keys into a secure vault."),
     Rule("Input validation failed", "High", ["Input Validation"], lambda d: d["Input Validation"] == "Failed", {"Input Validation": "Failed"},
          "Fails when harmful test input was not rejected.", "The application accepts data it should refuse, which can let an attacker run commands or read the database.",
          "Validate all input on the server and use parameterized database queries."),
     Rule("Excessive interface permissions", "High", ["Granted Permissions", "Required Permissions"], lambda d: d["Granted Permissions"] > d["Required Permissions"],
          {"Required Permissions": (1, 4), "Granted Permissions": (6, 15)},
          "Fails when granted permissions are greater than required permissions.", "If the interface is abused, the damage is larger than it needs to be.",
          "Reduce permissions to the documented requirement."),
     Rule("Rate limit missing", "Medium", ["Rate Limit"], lambda d: d["Rate Limit"] == "Missing", {"Rate Limit": "Missing"},
          "Fails when no rate limit is configured.", "An attacker can guess passwords, copy data or overload the service without being slowed.",
          "Set a request limit for each user and alert when it is reached."),
     Rule("Insecure configuration", "Medium", ["Configuration"], lambda d: d["Configuration"] == "Insecure", {"Configuration": "Insecure"},
          "Fails when the configuration is Insecure.", "Default or debugging settings can reveal information that helps an attacker.",
          "Apply the secure configuration standard and test it at every release.")],
    [("Caller sends\na request", 0, 1, S), ("Authentication\nand permission", 1, 0, C), ("Input and\nrate limit", 1, 2, C), ("Application\ninterface", 2, 0, S), ("Weakness that\ncan be abused", 2, 2, T), ("Correct code\nand retest", 3, 1, O)],
    [(0, 1), (0, 2), (1, 3), (2, 4), (3, 5), (4, 5)],
    [Chart("bar", "Application", None, "Interfaces by application", "Shows which application team needs to correct the most interfaces."),
     Chart("heat", "Application", "Request Type", "Flagged interfaces by application and request type", "Problems under Update and Delete are more dangerous because they can change or destroy data.")],
    "NIST SP 800-53 controls AC-3, IA-5, SC-5 and SI-10. MITRE ATTACK technique T1190.",
    "Application scanner, interface gateway logs, code scanner")


# ---------------------------------------------------------------- 13
def base13(g, n):
    return pd.DataFrame({
        "System ID": tag("System", n), "Operating System": pick(g, n, ["Windows Server", "Windows Desktop", "Linux Server"], [.35, .35, .3]),
        "Hardening Score": ints(g, n, 85, 100), "Baseline Version": "Current", "Unnecessary Services": 0, "Disk Encryption": "Enabled",
        "Audit Logging": "Enabled", "Endpoint Policy": "Compliant", "Drifted Settings": ints(g, n, 0, 4), "Change Approval": "Approved"})


UC13 = UseCase(
    13, "Security Configuration Compliance", "Endpoint Protection", "Medium",
    "Verify that systems follow approved security baselines.",
    "Each system is compared with the approved baseline for its operating system, and any setting that has changed since approval is counted as drift.",
    "Compliance gaps and remediation recommendations are produced.",
    [Field("System ID", "id", "Unique name of the system."),
     Field("Operating System", "text", "Operating system family."),
     Field("Hardening Score", "num", "Percent of baseline settings that are correct, from 0 to 100."),
     Field("Baseline Version", ["Current", "Outdated"], "Whether the system uses the latest approved baseline."),
     Field("Unnecessary Services", "num", "Running services that the system does not need."),
     Field("Disk Encryption", ["Enabled", "Disabled"], "Whether stored data is encrypted."),
     Field("Audit Logging", ["Enabled", "Disabled"], "Whether security events are recorded."),
     Field("Endpoint Policy", ["Compliant", "Noncompliant"], "Whether protection settings match policy."),
     Field("Drifted Settings", "num", "Settings that differ from the approved baseline."),
     Field("Change Approval", ["Approved", "Not Approved"], "Whether the drift was approved.")],
    base13,
    [Rule("Hardening score below target", "High", ["Hardening Score"], lambda d: d["Hardening Score"] < 80, {"Hardening Score": (40, 79)},
          "Fails when the hardening score is below 80 percent.", "Many protective settings are missing, so the system is easier to attack.",
          "Apply the approved hardening baseline and scan the system again."),
     Rule("Audit logging disabled", "High", ["Audit Logging"], lambda d: d["Audit Logging"] == "Disabled", {"Audit Logging": "Disabled"},
          "Fails when audit logging is Disabled.", "An attack on this system would leave no record.",
          "Enable audit logging and confirm that records reach central monitoring."),
     Rule("Disk encryption disabled", "High", ["Disk Encryption"], lambda d: d["Disk Encryption"] == "Disabled", {"Disk Encryption": "Disabled"},
          "Fails when disk encryption is Disabled.", "Anyone who removes the disk can read the data.",
          "Enable encryption and store the recovery keys securely."),
     Rule("Endpoint policy not compliant", "High", ["Endpoint Policy"], lambda d: d["Endpoint Policy"] == "Noncompliant", {"Endpoint Policy": "Noncompliant"},
          "Fails when the endpoint policy is Noncompliant.", "Protection software is present but not set correctly, which can give false confidence.",
          "Reapply the central policy and prevent local changes."),
     Rule("Outdated security baseline", "Medium", ["Baseline Version"], lambda d: d["Baseline Version"] == "Outdated", {"Baseline Version": "Outdated"},
          "Fails when the baseline is Outdated.", "The system is measured against old guidance and may lack newer protections.",
          "Update to the current baseline during the next maintenance window."),
     Rule("Unnecessary services running", "Medium", ["Unnecessary Services"], lambda d: d["Unnecessary Services"] > 0, {"Unnecessary Services": (1, 9)},
          "Fails when any unnecessary service is running.", "Every extra service is another way into the system.",
          "Turn off services that have no documented purpose."),
     Rule("Unapproved configuration drift", "Medium", ["Drifted Settings", "Change Approval"], lambda d: (d["Drifted Settings"] >= 5) & (d["Change Approval"] == "Not Approved"),
          {"Drifted Settings": (5, 40), "Change Approval": "Not Approved"},
          "Fails when 5 or more settings have drifted without approval.", "The system has moved away from its approved state and nobody has accepted the change.",
          "Restore the approved settings or record the change through change control.")],
    [("Approved\nbaseline", 0, 0, S), ("Actual system\nsettings", 0, 2, S), ("Setting by setting\ncomparison", 1, 1, C), ("Configuration\ndrift", 2, 1, T), ("Restore approved\nsettings", 3, 1, O)],
    [(0, 2), (1, 2), (2, 3), (3, 4)],
    [Chart("hist", "Hardening Score", None, "Hardening scores", "Shows how many systems reached each score. The dashed line marks the 80 percent target. Bars to the left are below target.", 80),
     Chart("bar", "Operating System", None, "Systems by operating system", "Shows which platform has the most noncompliant systems.")],
    "NIST SP 800-53 controls CM-2, CM-6, CM-7 and AU-2. CIS Controls.",
    "Tenable, configuration manager, endpoint manager")


# ---------------------------------------------------------------- 14
def base14(g, n):
    tier = pick(g, n, ["Tier 1", "Tier 2", "Tier 3"], [.3, .4, .3])
    rto = np.select([tier == "Tier 1", tier == "Tier 2"], [4, 12], 48)
    rpo = np.select([tier == "Tier 1", tier == "Tier 2"], [2, 8], 24)
    return pd.DataFrame({
        "Backup ID": tag("Backup", n), "System": systems(g, n), "Mission Tier": tier, "Backup Result": "Completed", "Backup Encryption": "Encrypted",
        "Protected Copy": np.where(tier == "Tier 1", "Available", pick(g, n, ["Available", "Not Available"], [.8, .2])), "Backup Access": "Restricted",
        "Recovery Time Target Hours": rto, "Measured Recovery Hours": np.round(rto * g.uniform(.3, .95, n), 1),
        "Data Loss Target Hours": rpo, "Measured Data Loss Hours": np.round(rpo * g.uniform(.2, .95, n), 1), "Restore Test": "Passed"})


UC14 = UseCase(
    14, "Backup and Recovery Validation", "Data Protection", "High",
    "Determine whether the enclave can recover from ransomware, system failures or destructive cyber incidents.",
    "Backup results, encryption, protected copies and access rights are checked. Measured recovery times from real restoration tests are then compared with approved targets.",
    "Critical mission systems and data are shown to be restorable within approved recovery requirements.",
    [Field("Backup ID", "id", "Unique number of the backup job."),
     Field("System", "text", "System that is backed up."),
     Field("Mission Tier", ["Tier 1", "Tier 2", "Tier 3"], "Importance to the mission. Tier 1 is the most important."),
     Field("Backup Result", ["Completed", "Failed"], "Result of the most recent backup."),
     Field("Backup Encryption", ["Encrypted", "Not Encrypted"], "Whether the backup copy is encrypted."),
     Field("Protected Copy", ["Available", "Not Available"], "Whether an immutable copy exists that cannot be changed or deleted."),
     Field("Backup Access", ["Restricted", "Too Broad"], "Whether only backup administrators can reach the copies."),
     Field("Recovery Time Target Hours", "num", "Longest acceptable time to restore the system."),
     Field("Measured Recovery Hours", "num", "Time actually needed in the last test."),
     Field("Data Loss Target Hours", "num", "Longest acceptable period of lost data."),
     Field("Measured Data Loss Hours", "num", "Period of data actually lost in the last test."),
     Field("Restore Test", ["Passed", "Failed", "Not Performed"], "Result of the last full restoration test.")],
    base14,
    [Rule("Mission systems without a protected copy", "Critical", ["Mission Tier", "Protected Copy"],
          lambda d: (d["Mission Tier"] == "Tier 1") & (d["Protected Copy"] == "Not Available"),
          {"Mission Tier": "Tier 1", "Protected Copy": "Not Available", "Recovery Time Target Hours": 4, "Measured Recovery Hours": (1, 3), "Data Loss Target Hours": 2, "Measured Data Loss Hours": 1},
          "Fails when a Tier 1 system has no protected copy.", "Ransomware that reaches the backups could destroy every copy of a mission system.",
          "Create an immutable copy, kept separate from the enclave's normal administrator accounts."),
     Rule("Restoration not proven", "High", ["Restore Test"], lambda d: d["Restore Test"].isin(["Failed", "Not Performed"]), {"Restore Test": ["Failed", "Not Performed"]},
          "Fails when the restore test Failed or was Not Performed.", "A backup that has not been restored is only a hope. Recovery is unproven.",
          "Run a full restoration test and repeat it on a fixed schedule."),
     Rule("Failed backups", "High", ["Backup Result"], lambda d: d["Backup Result"] == "Failed", {"Backup Result": "Failed"},
          "Fails when the most recent backup Failed.", "New data is not being saved, so losses grow every day.",
          "Correct the cause, run the backup again and alert on every failure."),
     Rule("Recovery takes too long", "High", ["Measured Recovery Hours", "Recovery Time Target Hours"], lambda d: d["Measured Recovery Hours"] > d["Recovery Time Target Hours"],
          {"Mission Tier": "Tier 2", "Recovery Time Target Hours": 12, "Measured Recovery Hours": (14, 60), "Data Loss Target Hours": 8, "Measured Data Loss Hours": 4},
          "Fails when measured recovery is longer than the target.", "The mission would be interrupted for longer than leadership has accepted.",
          "Improve the recovery process or agree a realistic target with the mission owner."),
     Rule("Too much data would be lost", "High", ["Measured Data Loss Hours", "Data Loss Target Hours"], lambda d: d["Measured Data Loss Hours"] > d["Data Loss Target Hours"],
          {"Mission Tier": "Tier 2", "Recovery Time Target Hours": 12, "Measured Recovery Hours": 8, "Data Loss Target Hours": 8, "Measured Data Loss Hours": (9, 48)},
          "Fails when measured data loss is longer than the target.", "Backups are too far apart, so recent work could not be recovered.",
          "Back up more often or add continuous replication."),
     Rule("Backup access too broad", "High", ["Backup Access"], lambda d: d["Backup Access"] == "Too Broad", {"Backup Access": "Too Broad"},
          "Fails when backup access is Too Broad.", "A stolen ordinary account could delete or read the backups.",
          "Limit access to a small group and require multifactor authentication."),
     Rule("Backups not encrypted", "Medium", ["Backup Encryption"], lambda d: d["Backup Encryption"] == "Not Encrypted", {"Backup Encryption": "Not Encrypted"},
          "Fails when the backup is Not Encrypted.", "A copied or lost backup would reveal all of its data.",
          "Turn on backup encryption and protect the keys separately.")],
    [("Mission systems\nand data", 0, 1, S), ("Backup and\nencryption check", 1, 0, C), ("Protected copy\ncheck", 1, 2, C), ("Destructive\nattack", 2, 0, T), ("Restoration\ntest", 2, 2, C), ("Mission restored\nwithin target", 3, 1, O)],
    [(0, 1), (0, 2), (1, 3), (2, 4), (3, 5), (4, 5)],
    [Chart("scatter", "Recovery Time Target Hours", "Measured Recovery Hours", "Recovery target compared with measured recovery",
           "Each dot is one backup. Measured time should be no higher than the target. Red dots failed at least one control in this use case."),
     Chart("bar", "Mission Tier", None, "Backups by mission tier", "Findings in Tier 1 matter most because those systems support the mission directly.")],
    "NIST SP 800-53 controls CP-4, CP-9 and CP-10. MITRE ATTACK techniques T1485, T1486 and T1490.",
    "Backup manager, recovery exercise records")


# ---------------------------------------------------------------- 15
LAYERS = {"Identity": "Unusual login", "Endpoint": "Suspicious process", "Network": "Unusual outbound traffic",
          "Database": "Unexpected data access", "User Behavior": "Unusual download volume"}


def _times(g, n, days=7):
    end = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return [(end - timedelta(minutes=int(m))).strftime("%Y-%m-%d %H:%M") for m in g.integers(60, days * 1440, n)]


def base15(g, n):
    layer = np.repeat(pick(g, n // 2 + 1, list(LAYERS)), 2)[:n]
    return pd.DataFrame({
        "Event ID": tag("Event", n), "Event Time": _times(g, n), "Security Layer": layer, "Observation": [LAYERS[x] for x in layer],
        "Account": [f"KNET User {i // 2 + 1:04d}" for i in range(n)], "System": systems(g, n),
        "Mission Role": pick(g, n, ["Support", "Mission Critical"], [.75, .25]), "Event Score": ints(g, n, 10, 65)})


def _chain(layers, score, acct, gap):
    size = len(layers)

    def plant(d, idx, g):
        for start in range(0, max(1, len(idx) // size) * size, size):
            t0 = datetime.now().replace(hour=1, minute=0) - timedelta(days=int(g.integers(1, 6)))
            for k, r in enumerate(idx[start:start + size]):
                lay = layers[k]
                d.loc[r, ["Event Time", "Security Layer", "Observation", "Account", "System", "Mission Role"]] = [
                    (t0 + timedelta(minutes=gap * k)).strftime("%Y-%m-%d %H:%M"), lay, LAYERS[lay], f"{acct}{start // size + 1:02d}",
                    f"{['Application Server', 'File Server', 'Database Server'][k % 3]} {start // size + 1:02d}", "Mission Critical" if k % 3 == 2 else "Support"]
                d.loc[r, "Event Score"] = int(g.integers(*score))
    return plant


def _layers_24h(d):
    """For each event: number of distinct layers seen for the same account in the 24 hours around a chain that includes it."""
    t = pd.to_datetime(d["Event Time"], errors="coerce")
    out = pd.Series(False, index=d.index)
    for _, i in d.groupby("Account").groups.items():
        if len(i) < 3:
            continue
        x = t[i].sort_values()
        for s in x:
            w = x[(x >= s) & (x <= s + timedelta(hours=24))].index
            if d.loc[w, "Security Layer"].nunique() >= 3:
                out[w] = True
    return out


def _login_then_data(d):
    t = pd.to_datetime(d["Event Time"], errors="coerce")
    out = pd.Series(False, index=d.index)
    for _, i in d.groupby("Account").groups.items():
        lay = d.loc[i, "Security Layer"]
        for a in i[lay == "Identity"]:
            near = [b for b in i[lay == "Database"] if timedelta(0) <= t[b] - t[a] <= timedelta(hours=4)]
            if near:
                out[[a] + near] = True
    return out


def _low_slow(d):
    low = d["Event Score"] < 40
    return low & (low.groupby(d["Account"]).transform("sum") >= 5)


ORDER = ["Identity", "Endpoint", "Database", "Network", "User Behavior"]
UC15 = UseCase(
    15, "Correlated Threat Detection with Artificial Intelligence", "Monitoring and Response", "Advanced",
    "Correlate seemingly unrelated events to identify a potentially coordinated attack.",
    "Events from five security layers are grouped by account and time. Rules look for several layers involved within a short period, and a machine learning model ranks the most unusual events for human review.",
    "One consolidated incident is produced with confidence, affected users and systems, attack path, mission impact, containment advice and evidence.",
    [Field("Event ID", "id", "Unique number of the security event."),
     Field("Event Time", "time", "Date and time of the event."),
     Field("Security Layer", list(LAYERS), "Which part of the enclave reported the event."),
     Field("Observation", "text", "Short description of what was seen."),
     Field("Account", "text", "Account linked to the event."),
     Field("System", "text", "System linked to the event."),
     Field("Mission Role", ["Support", "Mission Critical"], "Importance of the system to the mission."),
     Field("Event Score", "num", "Seriousness given by the source tool, from 0 to 100.")],
    base15,
    [Rule("Coordinated activity across several layers", "Critical", ["Event Time", "Security Layer", "Account"], _layers_24h,
          _chain(ORDER, (35, 70), "KNET Suspect ", 25),
          "Fails when one account appears in 3 or more security layers within 24 hours.",
          "Each event looks small alone. Together they describe one attack: entry, control, access to data and removal of data.",
          "Open one incident, disable the account, isolate the systems on the path and preserve all evidence."),
     Rule("Unusual login followed by data access", "High", ["Event Time", "Security Layer", "Account"], _login_then_data,
          _chain(["Identity", "Database"], (40, 65), "KNET Login ", 90),
          "Fails when an unusual login is followed by unexpected data access within 4 hours by the same account.",
          "The account may have been taken over and used at once to reach data.",
          "Confirm the login with the user, reset credentials and review the records accessed."),
     Rule("High score event on a mission critical system", "High", ["Mission Role", "Event Score"],
          lambda d: (d["Mission Role"] == "Mission Critical") & (d["Event Score"] >= 80), {"Mission Role": "Mission Critical", "Event Score": (80, 99)},
          "Fails when an event scored 80 or more occurs on a Mission Critical system.",
          "A serious event is affecting a system that the mission depends on.",
          "Assign an analyst now and tell the mission owner about possible impact."),
     Rule("Repeated low level events by one account", "Medium", ["Account", "Event Score"], _low_slow,
          _chain(["User Behavior"] * 5, (10, 39), "KNET Quiet ", 700),
          "Fails when one account has 5 or more events scored below 40.",
          "A patient attacker stays below alert levels. The number of small events is the warning.",
          "Review the full history of the account and lower its alert threshold for a time.")],
    [("Identity and\nendpoint events", 0, 0, S), ("Network and\ndatabase events", 0, 2, S), ("Group by account\nand time", 1, 1, C), ("Machine learning\nand graph analysis", 2, 0, C), ("Coordinated\nattack", 2, 2, T), ("One incident with\nevidence", 3, 1, O)],
    [(0, 2), (1, 2), (2, 3), (2, 4), (3, 5), (4, 5)],
    [Chart("timeline", "Event Time", "Security Layer", "Timeline of events by security layer",
           "Each dot is one event placed by time and layer. Red dots that line up vertically across layers show a coordinated attack."),
     Chart("network", "Account", "System", "Accounts linked to systems in flagged events",
           "Accounts are on the left and systems on the right. An account joined to many systems shows how far an attack may reach. Red circles are mission critical systems.")],
    "NIST SP 800-53 controls AU-6, IR-4, IR-5 and SI-4. NIST SP 800-61. MITRE ATTACK.",
    "Splunk or Microsoft Sentinel, CrowdStrike Falcon, Zeek, Neo4j")

USE_CASES = [UC1, UC2, UC3, UC4, UC5, UC6, UC7, UC8, UC9, UC10, UC11, UC12, UC13, UC14, UC15]
BY_ID = {u.id: u for u in USE_CASES}
AREAS = ["Identity and Access", "Network Protection", "Endpoint Protection", "Data Protection", "Monitoring and Response"]
APP = "KNet EnclaveGuard"
TAGLINE = "AI Driven Enclave Cybersecurity Assessment and Continuous Validation Platform"
CREDIT = "Developed by Randy Singh from Kalsnet (KNet) Consulting"


# ============================================================================
# PART 2. ENGINE
# ============================================================================
SEVERITIES = ["Critical", "High", "Medium", "Low"]
WEIGHT = {"Critical": 10, "High": 6, "Medium": 3, "Low": 1}
SCENARIOS = ["Mixed Weaknesses", "Active Attack", "Clean Baseline"]
SCENARIO_HELP = {
    "Mixed Weaknesses": "About two thirds of the controls receive weaknesses, so some pass and some fail.",
    "Active Attack": "Every control receives weaknesses.",
    "Clean Baseline": "No weaknesses are added, so every control should pass."}
UNUSUAL = 65


# ------------------------------------------------------------ synthetic data
def _plant(df, spec, idx, g):
    if callable(spec):
        spec(df, idx, g)
        return
    for col, v in spec.items():
        if isinstance(v, tuple):
            df.loc[idx, col] = g.integers(v[0], v[1] + 1, len(idx))
        elif isinstance(v, list):
            df.loc[idx, col] = [v[k] for k in g.integers(0, len(v), len(idx))]
        else:
            df.loc[idx, col] = v


def generate(uc_id, n=250, scenario="Mixed Weaknesses", percent=8, seed=1, fixed=()):
    """Compliant records plus planted weaknesses. Rules listed in `fixed` are left compliant.

    Each rule draws from its own random stream and its own slice of records, so
    correcting one weakness never changes the others.
    """
    uc = BY_ID[uc_id]
    df = uc.base(np.random.default_rng([seed, uc_id]), n).reset_index(drop=True)
    if scenario != "Clean Baseline" and percent > 0:
        g = np.random.default_rng([seed, uc_id, 99])
        k = len(uc.rules)
        chosen = list(range(k)) if scenario == "Active Attack" else sorted(
            g.permutation(k)[:max(2, round(k * 2 / 3))].tolist())
        rows = g.permutation(n)
        share = g.uniform(.4, 1.6, len(chosen))
        sizes = [max(5 if uc_id == 15 else 1, round(n * percent / 100 * x)) for x in share / share.sum()]
        ends = np.cumsum(sizes)
        for r, size, end in zip(chosen, sizes, ends):
            idx = rows[end - size:end]
            if r in fixed or not len(idx):
                continue
            _plant(df, uc.rules[r].plant, idx, np.random.default_rng([seed, uc_id, r]))
    return df[[f.name for f in uc.fields]]


# ------------------------------------------------------------ import of real data
def read_table(name, raw):
    if name.lower().endswith(".json"):
        obj = json.loads(raw.decode("utf-8-sig"))
        if isinstance(obj, dict):
            obj = next((v for v in obj.values() if isinstance(v, list)), [obj])
        df = pd.json_normalize(obj)
    else:
        df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig", sep=None, engine="python",
                         keep_default_na=False, na_values=["", "NA", "N/A", "NULL", "null", "NaN", "nan"])
    if df.empty:
        raise ValueError("The file has no records.")
    df.columns = [str(c) for c in df.columns]
    return df


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def guess_mapping(uc, columns):
    look = {_norm(c): c for c in columns}
    return {f.name: look.get(_norm(f.name)) for f in uc.fields}


def conform(uc, raw, mapping):
    """Return the data in the use case layout plus notes on anything that could not be read.

    Values that do not fit a field become blank, and blank values are reported as
    not tested. They are never treated as a pass.
    """
    out, notes = pd.DataFrame(index=raw.index), []
    for f in uc.fields:
        src = mapping.get(f.name)
        if not src:
            notes.append(f"{f.name} is not in the file. Controls that need it will be reported as Not Tested.")
            continue
        col = raw[src]
        if f.kind == "num":
            val = pd.to_numeric(col, errors="coerce").replace([np.inf, -np.inf], np.nan)
        elif f.kind == "time":
            t = pd.to_datetime(col, errors="coerce", format="mixed", utc=True)
            val = t.dt.strftime("%Y-%m-%d %H:%M").where(t.notna())
        elif isinstance(f.kind, list):
            look = {_norm(o): o for o in f.kind}
            if _norm("Yes") in look:
                look.update({"true": "Yes", "1": "Yes", "y": "Yes", "false": "No", "0": "No", "n": "No"})
            val = col.map(lambda x: look.get(_norm(x)) if pd.notna(x) else None)
        else:
            val = col.where(col.isna(), col.astype(str))
        lost = int((val.isna() & col.notna()).sum())
        if lost:
            allowed = f" Accepted values are {', '.join(f.kind)}." if isinstance(f.kind, list) else ""
            notes.append(f"{f.name} has {lost} values that could not be read and were left blank.{allowed}")
        out[f.name] = val
    return out.reset_index(drop=True), notes


# ------------------------------------------------------------ assessment
def unusual_scores(uc, df):
    """Isolation Forest: records that are easy to separate from the rest score higher. Advisory only."""
    x = pd.DataFrame(index=df.index)
    for f in uc.fields:
        if f.name in df:
            if f.kind == "num":
                v = pd.to_numeric(df[f.name], errors="coerce")
                x[f.name] = v.fillna(v.median() if v.notna().any() else 0)
            elif isinstance(f.kind, list):
                for o in f.kind[1:]:
                    x[f.name + o] = (df[f.name] == o).astype(float)
    if len(df) < 10 or x.shape[1] == 0:
        return pd.Series(np.nan, index=df.index)
    m = IsolationForest(n_estimators=100, random_state=0).fit(x)
    return pd.Series(np.round(-m.score_samples(x) * 100, 0), index=df.index)


def assess(uc_id, df):
    uc = BY_ID[uc_id]
    df = df.copy()
    ident = uc.fields[0].name
    if ident not in df:
        df.insert(0, ident, [f"Record {i + 1:04d}" for i in range(len(df))])
    reasons = pd.Series([[] for _ in range(len(df))], index=df.index)
    findings = []
    for k, r in enumerate(uc.rules, 1):
        missing = [c for c in r.cols if c not in df or df[c].isna().all()]
        hit = pd.Series(False, index=df.index)
        tested = 0
        if not missing:
            ok = df[r.cols].notna().all(axis=1)
            tested = int(ok.sum())
            if tested:
                hit.loc[ok] = np.asarray(r.test(df.loc[ok]), dtype=bool)
        flagged = int(hit.sum())
        status = "Not Tested" if not tested else "Fail" if flagged else "Pass"
        unknown = len(df) - tested
        share = 100 * flagged / tested if tested else 0
        if status == "Fail":
            text = f"{flagged} of {tested} tested records failed this control, which is {share:.1f} percent."
        elif status == "Pass":
            text = f"All {tested} tested records met this control."
        else:
            text = ("The required evidence is missing: " + ", ".join(missing) + ". " if missing else "No record had complete evidence. ") + "The result is unknown and must not be read as a pass."
        if status != "Not Tested" and unknown:
            text += f" Another {unknown} records had blank values and could not be tested."
        for i in df.index[hit]:
            reasons[i].append(r.name)
        findings.append({
            "Control": f"Control {uc.id}.{k}", "Name": r.name, "Severity": r.severity, "Status": status,
            "Records Tested": tested, "Records Flagged": flagged, "Records Not Tested": unknown, "Result": text,
            "Test Condition": r.check, "Meaning": r.meaning, "Recommended Action": r.action,
            "Evidence": [str(x) for x in df.loc[hit, ident].head(8)]})
    df["Assessment Result"] = ["Flagged" if x else "Normal" for x in reasons]
    df["Reason"] = ["; ".join(x) if x else "No failed control" for x in reasons]
    df["Unusual Score"] = unusual_scores(uc, df)
    fails = [f for f in findings if f["Status"] == "Fail"]
    done = [f for f in findings if f["Status"] != "Not Tested"]
    if done:
        lost = sum(WEIGHT[f["Severity"]] * (.5 + .5 * min(1, f["Records Flagged"] / f["Records Tested"] / .05)) for f in fails)
        risk = round(100 * lost / sum(WEIGHT[f["Severity"]] for f in done), 1)
    else:
        risk = None
    rating = next((s for s in SEVERITIES if any(f["Severity"] == s for f in fails)), None) or (
        "Incomplete" if len(done) < len(findings) else "No Failures Found")
    return {"uc": uc_id, "data": df, "findings": findings, "risk": risk, "rating": rating,
            "failed": len(fails), "passed": len(done) - len(fails), "untested": len(findings) - len(done),
            "flagged": int((df["Assessment Result"] == "Flagged").sum()), "records": len(df),
            "leads": int(((df["Unusual Score"] >= UNUSUAL) & (df["Assessment Result"] == "Normal")).sum())}


def summary_text(res):
    uc = BY_ID[res["uc"]]
    s = (f"{res['records']} records were tested against {len(uc.rules)} controls. {res['passed']} controls passed, "
         f"{res['failed']} failed and {res['untested']} could not be tested. {res['flagged']} records were flagged.")
    worst = sorted((f for f in res["findings"] if f["Status"] == "Fail"), key=lambda f: (SEVERITIES.index(f["Severity"]), -f["Records Flagged"]))
    if worst:
        s += f" The most important finding is {worst[0]['Name'].lower()}, rated {worst[0]['Severity']}, with {worst[0]['Records Flagged']} records affected."
    elif res["untested"]:
        s += " No failures were found in what was tested, but the assessment is not complete."
    else:
        s += " No failures were found. This means that these tests found no weakness. It does not prove that the enclave is free of compromise."
    return s


# ------------------------------------------------------------ graph analysis
def flagged(res):
    d = res["data"]
    return d[d["Assessment Result"] == "Flagged"]


def attack_paths(res, limit=5):
    """Shortest routes from a workstation to a mission critical system using flagged connections only."""
    d = flagged(res)
    need = ["Source System", "Destination System", "Destination Criticality"]
    if any(c not in d for c in need):
        return []
    d = d.dropna(subset=need)
    gr = nx.DiGraph()
    gr.add_edges_from(zip(d["Source System"], d["Destination System"]))
    crit = set(d.loc[d["Destination Criticality"] == "Mission Critical", "Destination System"])
    paths = []
    for s in sorted(x for x in gr if gr.in_degree(x) == 0):
        paths += [p for t, p in nx.single_source_shortest_path(gr, s).items() if t in crit]
    return sorted(paths, key=lambda p: (-len(p), p))[:limit]


def incidents(res):
    """Consolidated incidents for use case 15, one for each account active in several layers."""
    d = res["data"]
    d = d[d["Reason"].str.contains("Coordinated activity")]
    out = []
    for acc, x in d.groupby("Account"):
        x = x.sort_values("Event Time")
        layers = list(dict.fromkeys(x["Security Layer"]))
        crit = sorted(set(x.loc[x["Mission Role"] == "Mission Critical", "System"])) if "Mission Role" in x and "System" in x else []
        score = x["Event Score"].mean() if "Event Score" in x else 0
        conf = min(99, round(15 * len(layers) + 0.4 * (0 if pd.isna(score) else score)))
        out.append({
            "Incident": f"Incident {len(out) + 1:02d}", "Account": acc, "Confidence Percent": conf, "Layers Involved": len(layers),
            "Attack Path": ", then ".join(f"{a} on {b}" if b else a for a, b in zip(x["Security Layer"], x["System"] if "System" in x else [""] * len(x))),
            "Mission Impact": "Mission critical systems reached: " + ", ".join(crit) if crit else "No mission critical system reached",
            "Containment": f"Disable {acc}, isolate the systems on the path and preserve evidence",
            "Evidence": ", ".join(x["Event ID"].astype(str)) if "Event ID" in x else ""})
    return pd.DataFrame(out)


# ------------------------------------------------------------ enclave posture
def _count(res, *names):
    d = res["data"]["Reason"]
    return int(d.apply(lambda r: any(n in r for n in names)).sum())


def posture(results, tracker=None):
    """Combine the 15 results. Area scores are the mean of 100 less risk; overall is the mean of the areas."""
    tracker = tracker or {}
    areas = {}
    for a in AREAS:
        v = [100 - results[u.id]["risk"] for u in USE_CASES if u.area == a and results[u.id]["risk"] is not None]
        areas[a] = round(sum(v) / len(v), 1) if v else None
    known = [v for v in areas.values() if v is not None]
    fnd = [f for r in results.values() for f in r["findings"]]
    fails = [f for f in fnd if f["Status"] == "Fail"]
    crit = [f for f in fails if f["Severity"] == "Critical"]
    d4 = results[4]["data"]
    metrics = {
        "Consolidated incidents": len(incidents(results[15])),
        "Endpoints confirmed compromised": int((d4["Analyst Verdict"] == "Confirmed").sum()) if "Analyst Verdict" in d4 else None,
        "Critical vulnerabilities open": _count(results[6], "Known exploited weakness", "Critical patches overdue"),
        "Accounts with unauthorized access signs": results[1]["flagged"],
        "Zero Trust policy violations": results[9]["flagged"],
        "Suspicious internal connections": results[5]["flagged"],
        "Findings not resolved": sum(tracker.get(f["Control"], {}).get("Status") != "Risk Accepted" for f in fails),
        "Controls not tested": sum(f["Status"] == "Not Tested" for f in fnd)}
    rating = ("Critical" if crit else "High" if any(f["Severity"] == "High" for f in fails) else "Medium" if fails
              else "Incomplete" if metrics["Controls not tested"] else "No Failures Found")
    return {"areas": areas, "overall": round(sum(known) / len(known), 1) if known else None, "metrics": metrics,
            "critical": crit, "fails": fails, "rating": rating}


def safe_csv(df):
    """CSV bytes. Text that a spreadsheet would run as a formula is made harmless."""
    d = df.copy()
    for c in d.columns:
        if not pd.api.types.is_numeric_dtype(d[c]):
            d[c] = d[c].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v)
    return d.to_csv(index=False).encode("utf-8-sig")


# ============================================================================
# PART 3. CHARTS AND CONCEPT DIAGRAMS
# ============================================================================
alt.data_transformers.disable_max_rows()
INK, MUTED, GRID, BLUE, RED = "#191919", "#555555", "#e7e7e7", "#257de0", "#dc3c3d"
SEV_COLOR = {"Critical": "#dc3c3d", "High": "#f18a59", "Medium": "#fbb315", "Low": "#84b9f3"}
STATE = alt.Color("Assessment Result:N", title="Result", scale=alt.Scale(domain=["Normal", "Flagged"], range=[BLUE, RED]))
STATE_SHAPE = alt.Shape("Assessment Result:N", title="Result", scale=alt.Scale(domain=["Normal", "Flagged"], range=["circle", "triangle-up"]))


def _finish(c, height=320):
    return (c.properties(width="container", height=height, background="white", padding={"left": 8, "right": 8, "top": 8, "bottom": 8})
            .configure_view(stroke=None)
            .configure_axis(labelFontSize=13, titleFontSize=14, labelColor=MUTED, titleColor=INK, gridColor=GRID, domainColor="#c2c2c2",
                            tickColor="#c2c2c2", labelLimit=320, titleFontWeight="normal")
            .configure_legend(orient="top", labelFontSize=13, titleFontSize=13, labelColor=INK, titleColor=INK, symbolSize=120))


def controls_chart(res):
    d = pd.DataFrame(res["findings"])[["Name", "Severity", "Status", "Records Flagged"]]
    d["Label"] = np.where(d["Status"] == "Not Tested", "Not Tested", np.where(d["Status"] == "Pass", "Pass", d["Records Flagged"].astype(str)))
    top = max(1, int(d["Records Flagged"].max()))
    b = alt.Chart(d).encode(
        y=alt.Y("Name:N", sort=d["Name"].tolist(), title=None),
        x=alt.X("Records Flagged:Q", title="Number of records flagged", scale=alt.Scale(domain=[0, top * 1.15]), axis=alt.Axis(tickMinStep=1, format="d")),
        tooltip=["Name", "Severity", "Status", "Records Flagged"])
    bars = b.mark_bar(size=20, cornerRadiusEnd=4).encode(color=alt.Color("Severity:N", sort=SEVERITIES, scale=alt.Scale(domain=SEVERITIES, range=[SEV_COLOR[s] for s in SEVERITIES])))
    text = b.mark_text(align="left", dx=6, fontSize=13, color=INK).encode(text="Label:N")
    return _finish(bars + text, 32 * len(d) + 100)


def _sample(d, n=4000):
    if len(d) <= n:
        return d
    f = d[d["Assessment Result"] == "Flagged"].head(n)
    return pd.concat([f, d[d["Assessment Result"] == "Normal"].sample(n - len(f), random_state=0)]) if len(f) < n else f


def _network(res, src, dst):
    d = flagged(res)
    if src not in d or dst not in d or d.empty:
        return None
    d = d.dropna(subset=[src, dst])
    d = d.assign(_p=d["Reason"].str.count(";") + d["Reason"].str.contains("far more servers|Coordinated") * 10).sort_values("_p", ascending=False)
    e = d.drop_duplicates([src, dst]).head(24)
    crit_col = next((c for c in ("Destination Criticality", "Mission Role") if c in d), None)
    crit = set(d.loc[d[crit_col] == "Mission Critical", dst]) if crit_col else set()
    kinds = ["Web Server", "File Server", "Application Server", "Database Server"]
    names = sorted(set(e[src]) | set(e[dst]))
    if src == "Account":
        kinds = []
    present = [k for k in kinds if any(str(x).startswith(k) for x in names)]
    level = {x: next((i + 1 for i, k in enumerate(present) if str(x).startswith(k)), 0 if x in set(e[src]) else len(present) + 1) for x in names}
    pos = {}
    for lv in set(level.values()):
        grp = [x for x in names if level[x] == lv]
        for i, x in enumerate(grp):
            pos[x] = (lv, (i + .5) / len(grp) + (.03 if lv % 2 else 0))
    nodes = pd.DataFrame([{"System or Account": x, "x": p[0], "y": p[1], "Type": "Mission critical" if x in crit else "Support or account"} for x, p in pos.items()])
    edges = pd.DataFrame([{"x": pos[a][0], "y": pos[a][1], "x2": pos[b][0], "y2": pos[b][1], "From": a, "To": b} for a, b in zip(e[src], e[dst])])
    xs = alt.Scale(domain=[-.1, max(level.values()) + .7])
    lines = alt.Chart(edges).mark_rule(strokeWidth=2, color="#9a9a9a", opacity=.7).encode(
        x=alt.X("x:Q", axis=None, scale=xs), y=alt.Y("y:Q", axis=None), x2="x2", y2="y2", tooltip=["From", "To"])
    n = alt.Chart(nodes).encode(x=alt.X("x:Q", axis=None, scale=xs), y=alt.Y("y:Q", axis=None), tooltip=["System or Account", "Type"])
    dots = n.mark_circle(size=230, opacity=1, stroke="white", strokeWidth=2).encode(
        color=alt.Color("Type:N", title="System", scale=alt.Scale(domain=["Support or account", "Mission critical"], range=[BLUE, RED])))
    halo = n.mark_text(align="left", dx=11, fontSize=12, stroke="white", strokeWidth=4).encode(text="System or Account:N")
    lab = n.mark_text(align="left", dx=11, fontSize=12, color=INK).encode(text="System or Account:N")
    return _finish(lines + dots + halo + lab, max(300, 30 * max(list(level.values()).count(v) for v in set(level.values()))))


def build(res, spec):
    """Return a chart, or None when the uploaded data does not contain the needed fields."""
    d, a, b = res["data"], spec.a, spec.b
    if spec.kind == "network":
        return _network(res, a, b)
    if any(c and (c not in d or d[c].isna().all()) for c in (a, b)):
        return None
    if spec.kind == "scatter":
        c = alt.Chart(_sample(d)).mark_point(size=75, filled=True, opacity=.75, stroke="white", strokeWidth=.7).encode(
            x=alt.X(a, type="quantitative", axis=alt.Axis(tickCount=6, labelOverlap=True)), y=alt.Y(b, type="quantitative", axis=alt.Axis(tickCount=6)), color=STATE, shape=STATE_SHAPE,
            order=alt.Order("rank:Q"), tooltip=[d.columns[0], a, b, "Reason"]).transform_calculate(rank="datum['Assessment Result'] == 'Flagged' ? 1 : 0")
        return _finish(c)
    if spec.kind == "timeline":
        x = _sample(d).copy()
        x[a] = pd.to_datetime(x[a], errors="coerce")
        c = alt.Chart(x).mark_point(size=80, filled=True, opacity=.75).encode(
            x=alt.X(a, type="temporal", axis=alt.Axis(format="%b %d", tickCount="day", labelOverlap=True)), y=alt.Y(b, type="nominal", title=None, axis=alt.Axis(grid=True)),
            color=STATE, shape=STATE_SHAPE, tooltip=[d.columns[0], alt.Tooltip(a, type="temporal", format="%Y-%m-%d %H:%M"), "Account", "Reason"])
        return _finish(c, 280)
    if spec.kind == "bar":
        x = d.groupby([a, "Assessment Result"]).size().reset_index(name="Records")
        order = x.groupby(a)["Records"].sum().sort_values(ascending=False).index.tolist()[:15]
        x = x[x[a].isin(order)]
        c = alt.Chart(x).mark_bar(size=22, stroke="white", strokeWidth=1).encode(
            y=alt.Y(a, type="nominal", sort=order, title=None), x=alt.X("Records:Q", title="Number of records"),
            color=STATE, order=alt.Order("Assessment Result:N", sort="ascending"), tooltip=[a, "Assessment Result", "Records"])
        return _finish(c, 34 * len(order) + 100)
    if spec.kind == "hist":
        v = d[[a, "Assessment Result"]].dropna()
        edges = np.histogram_bin_edges(v[a], bins=20)
        rows, base = [], np.zeros(len(edges) - 1, dtype=int)
        for s in ("Flagged", "Normal"):
            h, _ = np.histogram(v.loc[v["Assessment Result"] == s, a], bins=edges)
            rows += [{"from": lo, "to": hi, "Records": int(k), "low": int(z), "high": int(z + k), "Assessment Result": s} for lo, hi, k, z in zip(edges[:-1], edges[1:], h, base) if k]
            base = base + h
        c = alt.Chart(pd.DataFrame(rows)).mark_rect(stroke="white", strokeWidth=1).encode(
            x=alt.X("from:Q", title=a), x2="to:Q", y=alt.Y("low:Q", title="Number of records"), y2="high:Q", color=STATE,
            tooltip=[alt.Tooltip("from:Q", format=".0f"), alt.Tooltip("to:Q", format=".0f"), "Assessment Result", "Records"])
        line = alt.Chart(pd.DataFrame({"x": [spec.limit]})).mark_rule(strokeDash=[6, 4], strokeWidth=2, color=INK).encode(x="x:Q")
        return _finish(c + line)
    # heat: flagged counts for every pair of categories
    order = {f.name: f.kind for f in BY_ID[res["uc"]].fields if isinstance(f.kind, list)}
    rows, cols = (order.get(k) or sorted(d[k].dropna().unique()) for k in (a, b))
    f = d[d["Assessment Result"] == "Flagged"]
    t = pd.crosstab(f[a], f[b]).reindex(index=rows, columns=cols, fill_value=0)
    x = t.rename_axis(index=a, columns=b).stack().reset_index(name="Flagged Records")
    top = max(1, x["Flagged Records"].max())
    q = alt.Chart(x).encode(x=alt.X(b, type="nominal", sort=list(cols), axis=alt.Axis(labelAngle=0 if len(cols) < 5 else -30)), y=alt.Y(a, type="nominal", sort=list(rows)), tooltip=[a, b, "Flagged Records"])
    r = q.mark_rect(stroke="white", strokeWidth=2).encode(color=alt.Color("Flagged Records:Q", scale=alt.Scale(domain=[0, top], range=["#eef5fd", "#1757ac"]), legend=None))
    tx = q.mark_text(fontSize=15).encode(text="Flagged Records:Q", color=alt.condition(alt.datum["Flagged Records"] > top * .5, alt.value("white"), alt.value(INK)))
    return _finish(r + tx, 40 * len(rows) + 90)


def area_chart(areas):
    d = pd.DataFrame([{"Area": k, "Score": v or 0, "Label": "Not Tested" if v is None else f"{v} percent"} for k, v in areas.items()])
    b = alt.Chart(d).encode(y=alt.Y("Area:N", sort=list(areas), title=None), x=alt.X("Score:Q", title="Posture score in percent. Higher is better.", scale=alt.Scale(domain=[0, 118]), axis=alt.Axis(values=[0, 20, 40, 60, 80, 100])), tooltip=["Area", "Score"])
    return _finish(b.mark_bar(size=24, color=BLUE, cornerRadiusEnd=4) + b.mark_text(align="left", dx=6, fontSize=14, color=INK).encode(text="Label:N"), 230)


def failures_chart(results):
    rows = [{"Use Case": f"{u.id}. {u.name}", "Severity": f["Severity"], "Failed Controls": 1, "s": SEVERITIES.index(f["Severity"])} for u in USE_CASES for f in results[u.id]["findings"] if f["Status"] == "Fail"]
    if not rows:
        return None
    d = pd.DataFrame(rows).groupby(["Use Case", "Severity", "s"], as_index=False)["Failed Controls"].sum()
    c = alt.Chart(d).mark_bar(size=18, stroke="white", strokeWidth=1).encode(
        y=alt.Y("Use Case:N", sort=[f"{u.id}. {u.name}" for u in USE_CASES], title=None), x=alt.X("Failed Controls:Q", axis=alt.Axis(tickMinStep=1, format="d"), title="Number of failed controls"),
        color=alt.Color("Severity:N", sort=SEVERITIES, scale=alt.Scale(domain=SEVERITIES, range=[SEV_COLOR[s] for s in SEVERITIES])), order="s:Q", tooltip=["Use Case", "Severity", "Failed Controls"])
    return _finish(c, 470)


def png(chart, width=620):
    """Image for reports."""
    return vlc.vegalite_to_png(chart.properties(width=width).to_dict(), scale=2)


def svg_png(svg):
    return vlc.svg_to_png(svg, scale=2)


# ------------------------------------------------------------ diagrams
ROLE = {"Data source": ("#e3effc", "#257de0"), "Security control": ("#e2f6e6", "#008a17"), "Threat signal": ("#fdeaea", "#dc3c3d"), "Outcome": ("#edeafc", "#6a4ce2")}
FONT = 'font-family="Helvetica, Arial, sans-serif"'


def diagram(nodes, edges, title="Concept diagram"):
    """Numbered boxes joined by plain lines, coloured and captioned by role."""
    bw, bh, gx, gy, top = 172, 84, 30, 22, 50
    ncol, rows = max(n[1] for n in nodes) + 1, sorted({n[2] for n in nodes})
    w = ncol * bw + (ncol - 1) * gx + 20
    h = top + (max(rows) + 1) * (bh + gy)
    at = lambda n: (10 + n[1] * (bw + gx), top + n[2] * (bh + gy))
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}"><rect width="{w}" height="{h}" fill="white"/>']
    lx = 10
    for role, (fill, edge) in ROLE.items():
        s.append(f'<rect x="{lx}" y="10" width="20" height="20" rx="4" fill="{fill}" stroke="{edge}" stroke-width="2"/><text x="{lx + 28}" y="26" font-size="16" fill="{INK}" {FONT}>{role}</text>')
        lx += 48 + 9 * len(role)
    for a, b in edges:
        (x1, y1), (x2, y2) = at(nodes[a]), at(nodes[b])
        if nodes[a][1] == nodes[b][1]:
            s.append(f'<path d="M{x1 + bw / 2} {y1 + bh / 2} V{y2 + bh / 2}" stroke="#8a8a8a" stroke-width="2.5" fill="none"/>')
        else:
            mid = x1 + bw + gx / 2
            s.append(f'<path d="M{x1 + bw} {y1 + bh / 2} H{mid} V{y2 + bh / 2} H{x2}" stroke="#8a8a8a" stroke-width="2.5" fill="none"/>')
    for i, n in enumerate(nodes, 1):
        x, y = at(n)
        fill, edge = ROLE[n[3]]
        lines = [f"Step {i}"] + n[0].split("\n")
        s.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="8" fill="{fill}" stroke="{edge}" stroke-width="2"/>')
        y0 = y + bh / 2 - (len(lines) - 1) * 10 + 5
        for k, t in enumerate(lines):
            s.append(f'<text x="{x + bw / 2}" y="{y0 + k * 20}" text-anchor="middle" font-size="{15 if k == 0 else 17}" fill="{edge if k == 0 else INK}" font-weight="{"bold" if k == 0 else "normal"}" {FONT}>{escape(t)}</text>')
    return "".join(s) + "</svg>"


def concept(uc):
    return diagram(uc.nodes, uc.edges, f"Concept diagram for {uc.name}")


PLATFORM = ([("Network, identity,\nendpoint, data logs", 0, 1, S), ("Collect and\nnormalize events", 1, 1, C), ("Anomaly detection\nand risk scoring", 2, 0, C), ("Graph analysis of\nattack paths", 2, 2, C),
             ("Findings, evidence\nand mission impact", 3, 1, T), ("Approved response\nand retest", 4, 1, O)], [(0, 1), (1, 2), (1, 3), (2, 4), (3, 4), (4, 5)])


def mock_gui():
    """Labelled picture of the interface layout. Values are illustrative."""
    W, H = 1400, 1010
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#f4f7fb"/>']
    box = lambda x, y, w, h, f="white", e="#c5d3e6": s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="{e}" stroke-width="1.5"/>')
    txt = lambda x, y, t, z=15, c=INK, b=False, a="start": s.append(f'<text x="{x}" y="{y}" font-size="{z}" fill="{c}" font-weight="{"bold" if b else "normal"}" text-anchor="{a}" {FONT}>{escape(t)}</text>')
    DB = "#0b3fae"
    txt(700, 52, APP, 44, DB, True, "middle")
    txt(700, 82, TAGLINE, 18, DB, True, "middle")
    txt(700, 110, CREDIT, 20, DB, True, "middle")
    box(16, 130, 300, 864, "#eaf1fb")
    txt(32, 160, "Left panel: 15 use cases", 17, DB, True)
    for i, u in enumerate(USE_CASES):
        y = 178 + i * 53
        box(28, y, 276, 45, DB if i == 0 else "white")
        words, lines = f"{u.id}. {u.name}".split(), [""]
        for w in words:
            if len(lines[-1]) + len(w) > 31:
                lines.append("")
            lines[-1] = (lines[-1] + " " + w).strip()
        for k, l in enumerate(lines[:2]):
            txt(38, y + (28 if len(lines) == 1 else 19 + k * 18), l, 14, "white" if i == 0 else INK)
    box(332, 130, 1052, 84)
    txt(348, 156, "Synthetic Data Bar", 17, DB, True)
    for i, (a, b) in enumerate([("Scenario", "Mixed Weaknesses"), ("Number of records", "250"), ("Weakness level", "8 percent"), ("Random seed", "101")]):
        txt(348 + i * 215, 180, a, 13, MUTED)
        txt(348 + i * 215, 201, b, 15)
    box(1220, 156, 146, 40, DB, DB)
    txt(1293, 182, "Run Test", 16, "white", True, "middle")
    for i, (a, b) in enumerate([("Overall Rating", "Critical"), ("Risk Score", "46.8"), ("Controls Failed", "3"), ("Controls Passed", "2"), ("Not Tested", "0")]):
        x = 332 + i * 212
        box(x, 226, 204, 68)
        txt(x + 14, 250, a, 13, MUTED)
        txt(x + 14, 280, b, 22, RED if i == 0 else INK, True)
    box(332, 306, 620, 372)
    txt(348, 334, "Center: explanation, fields and concept diagram", 17, DB, True)
    txt(348, 360, "Objective: Determine whether unauthorized users can access resources.", 14)
    u = USE_CASES[0]
    inner = concept(u).split(">", 1)[1].rsplit("</svg>", 1)[0]
    s.append(f'<g transform="translate(390,374) scale(0.62)">{inner}</g>')
    for i, f in enumerate(u.fields[2:5]):
        txt(348, 606 + i * 24, f.name, 13, INK, True)
        txt(530, 606 + i * 24, f.desc if len(f.desc) < 62 else f.desc[:f.desc.index(" exists")] + " exists.", 13)
    box(968, 306, 416, 372)
    txt(984, 334, "Right: findings and recommendations", 17, DB, True)
    for i, (r, col) in enumerate([(u.rules[0], SEV_COLOR["Critical"]), (u.rules[1], SEV_COLOR["High"]), (u.rules[2], SEV_COLOR["High"])]):
        y = 348 + i * 108
        box(984, y, 384, 98)
        s.append(f'<rect x="984" y="{y}" width="7" height="98" fill="{col}"/>')
        txt(1002, y + 24, r.name, 14, INK, True)
        txt(1002, y + 46, f"{r.severity}. Result: Fail. Records flagged: 4", 13)
        act = ["Disable the account now.", "Disable accounts unused for 90 days.", "Lock the account and contact the owner."][i]
        txt(1002, y + 68, "Recommended action:", 13, MUTED)
        txt(1002, y + 87, act, 13)
    box(332, 690, 1052, 66)
    txt(348, 716, "Export results", 17, DB, True)
    for i, t in enumerate(["PDF Report", "Word Report", "Text Report", "CSV Findings", "CSV Dataset"]):
        box(500 + i * 174, 704, 162, 38, DB, DB)
        txt(581 + i * 174, 728, t, 15, "white", True, "middle")
    box(332, 768, 1052, 226)
    txt(348, 796, "Bottom: complete dataset used in the test", 17, DB, True)
    heads = ["Account ID", "Account Status", "Authorization Record", "Failed Logins", "Assessment Result", "Reason"]
    xs = [348, 490, 625, 800, 920, 1080]
    s.append('<rect x="340" y="808" width="1036" height="28" fill="#dce8f8"/>')
    for x, t in zip(xs, heads):
        txt(x, 827, t, 13, INK, True)
    for i, r in enumerate([["KNET User 0001", "Active", "Authorized", "2", "Normal", "No failed control"], ["KNET User 0002", "Active", "Not Authorized", "1", "Flagged", "Active accounts without authorization"],
                           ["KNET User 0003", "Active", "Authorized", "46", "Flagged", "Repeated failed logins"], ["KNET User 0004", "Disabled", "Authorized", "0", "Normal", "No failed control"], ["KNET User 0005", "Active", "Authorized", "3", "Normal", "No failed control"]]):
        y = 836 + i * 30
        if r[4] == "Flagged":
            s.append(f'<rect x="340" y="{y}" width="1036" height="30" fill="#fdeaea"/>')
        for x, t in zip(xs, r):
            txt(x, y + 20, t, 13)
    return "".join(s) + "</svg>"


# ============================================================================
# PART 4. REPORTS
# ============================================================================
REPORT_BLUE = "#0b3fae"
METHOD = ("Each failed control loses points according to its severity: Critical 10, High 6, Medium 3 and Low 1. Half of the points are lost on any failure. "
          "The rest are lost in step with the share of records affected, reaching the full amount at 5 percent. The risk score is the points lost as a percent of the points for all tested controls. "
          "The overall rating is always the highest severity that failed, so a good score can never hide a critical finding.")
ADVISORY = (f"The unusual score comes from a machine learning model called Isolation Forest. A score of {UNUSUAL} or more marks a record that looks different from the rest. "
            "It is a lead for human review and does not change the rating.")
LIMIT = "No assessment can guarantee that an enclave is free of cyber attacks. This report shows only what was tested, with the evidence supplied."


def _status_rows(res):
    return pd.DataFrame([{k: f[k] for k in ("Control", "Name", "Severity", "Status", "Records Tested", "Records Flagged")} for f in res["findings"]])


def use_case_blocks(res, source):
    uc = BY_ID[res["uc"]]
    fs = res["findings"]
    fails = sorted((f for f in fs if f["Status"] == "Fail"), key=lambda f: (SEVERITIES.index(f["Severity"]), -f["Records Flagged"]))
    b = [("title", f"Use Case {uc.id}: {uc.name}"),
         ("facts", [("Overall rating", res["rating"]), ("Risk score", "Not available" if res["risk"] is None else f"{res['risk']} of 100"),
                    ("Records tested", str(res["records"])), ("Controls failed", str(res["failed"])), ("Controls passed", str(res["passed"])), ("Controls not tested", str(res["untested"]))]),
         ("p", summary_text(res)), ("p", f"Data source: {source}."),
         ("h", "1. Use case explanation"), ("p", f"Objective. {uc.objective}"), ("p", f"Method. {uc.method}"), ("p", f"Expected outcome. {uc.outcome}"),
         ("img", svg_png(concept(uc)), "Concept diagram. Read the boxes in step order. Lines show how information moves."),
         ("h", "2. What was tested"), ("table", _status_rows(res), [.12, .4, .12, .12, .12, .12])]
    b.append(("h", "3. Findings explained"))
    if not fails:
        b.append(("p", "No control failed in this assessment."))
    for f in fails:
        b.append(("finding", f"{f['Control']}: {f['Name']}", f["Severity"],
                  [("Result", f["Result"]), ("Test condition", f["Test Condition"]), ("What it means", f["Meaning"]), ("Recommended action", f["Recommended Action"]),
                   ("Evidence", ", ".join(f["Evidence"]) + (f" and {f['Records Flagged'] - len(f['Evidence'])} more." if f["Records Flagged"] > len(f["Evidence"]) else "."))]))
    ok = [f["Name"] for f in fs if f["Status"] == "Pass"]
    unk = [f for f in fs if f["Status"] == "Not Tested" or f["Records Not Tested"]]
    b += [("h", "4. What passed"), ("p", ("; ".join(ok) + ".") if ok else "No control passed."),
          ("h", "5. What remains unknown")]
    b += [("p", f"{f['Name']}. {f['Result']}") for f in unk] or [("p", "All controls had complete evidence. Areas outside these controls were not examined.")]
    if uc.id == 5 and (paths := attack_paths(res)):
        b += [("h", "Possible attack paths"), ("p", "These routes join flagged connections from a workstation to a mission critical system. They show what is possible, not proof of an attack.")]
        b += [("p", f"Path {i}. " + ", then ".join(p) + ".") for i, p in enumerate(paths, 1)]
    if uc.id == 15 and len(inc := incidents(res)):
        b.append(("h", "Consolidated incidents"))
        for r in inc.head(10).to_dict("records"):
            b.append(("finding", f"{r['Incident']}: {r['Account']}", "Critical", [("Confidence", f"{r['Confidence Percent']} percent, based on {r['Layers Involved']} security layers and the average event score."),
                      ("Attack path", r["Attack Path"] + "."), ("Mission impact", r["Mission Impact"] + "."), ("Containment", r["Containment"] + "."), ("Evidence", r["Evidence"] + ".")]))
    b.append(("h", "6. Charts"))
    b.append(("img", png(controls_chart(res)), "Records flagged by each control. Longer bars affect more records. Color shows severity."))
    for s in uc.charts:
        c = build(res, s)
        if c is not None:
            b.append(("img", png(c, 880 if s.kind == "network" else 620), f"{s.title}. {s.caption}"))
    b += [("h", "7. Field definitions"), ("table", pd.DataFrame([{"Field": f.name, "Explanation": f.desc} for f in uc.fields]), [.3, .7])]
    d = res["data"]
    x = d[d["Assessment Result"] == "Flagged"]
    b.append(("h", "8. Flagged records"))
    if len(x):
        if len(x) > 40:
            b.append(("p", f"The first 40 of {len(x)} flagged records are listed. The CSV dataset contains every record and every field."))
        else:
            b.append(("p", "The CSV dataset contains every record and every field."))
        b.append(("table", x[[d.columns[0], "Reason", "Unusual Score"]].head(40), [.25, .57, .18]))
    else:
        b.append(("p", "No records were flagged."))
    b += [("h", "9. Scoring method, standards and limits"), ("p", METHOD), ("p", ADVISORY), ("p", f"Reference standards. {uc.refs}"), ("p", LIMIT)]
    return b


def executive_blocks(results, post, sources):
    n = {s: sum(f["Severity"] == s for f in post["fails"]) for s in SEVERITIES}
    rows = pd.DataFrame([{"Use Case": f"{u.id}. {u.name}", "Rating": results[u.id]["rating"], "Risk Score": results[u.id]["risk"] if results[u.id]["risk"] is not None else "Not available",
                          "Failed": results[u.id]["failed"], "Passed": results[u.id]["passed"], "Not Tested": results[u.id]["untested"]} for u in USE_CASES])
    b = [("title", "Executive Enclave Security Posture Report"),
         ("facts", [("Overall rating", post["rating"]), ("Posture score", "Not available" if post["overall"] is None else f"{post['overall']} percent"), ("Critical failures", str(n["Critical"])),
                    ("High failures", str(n["High"])), ("Medium failures", str(n["Medium"])), ("Not tested", str(post["metrics"]["Controls not tested"]))]),
         ("p", f"All 15 use cases were assessed. {len(post['fails'])} controls failed, including {n['Critical']} rated Critical." + (" Critical failures set the overall rating to Critical regardless of the posture score." if n["Critical"] else "")),
         ("p", f"Data source: {sources}."),
         ("h", "1. Scores by security area"), ("img", png(area_chart(post["areas"])), "Posture score for each area. A higher score is better. The overall score is the average of the five areas."),
         ("h", "2. Key measurements"), ("table", pd.DataFrame([{"Measurement": k, "Value": "Not available" if v is None else v} for k, v in post["metrics"].items()]), [.75, .25]),
         ("h", "3. Results by use case"), ("table", rows, [.46, .14, .13, .09, .09, .09])]
    if (c := failures_chart(results)) is not None:
        b.append(("img", png(c), "Failed controls in each use case, colored by severity."))
    b.append(("h", "4. Critical findings that need immediate action"))
    for f in post["critical"]:
        b.append(("finding", f"{f['Control']}: {f['Name']}", "Critical", [("Result", f["Result"]), ("What it means", f["Meaning"]), ("Recommended action", f["Recommended Action"])]))
    if not post["critical"]:
        b.append(("p", "No critical control failed."))
    return b + [("h", "5. Scoring method and limits"), ("p", METHOD), ("p", LIMIT)]


def _stamp():
    return datetime.now().strftime("%B %d, %Y at %H:%M")


# ------------------------------------------------------------ PDF
def to_pdf(blocks):
    buf = io.BytesIO()
    W = letter[0] - 1.5 * inch
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=.75 * inch, rightMargin=.75 * inch, topMargin=.85 * inch, bottomMargin=.8 * inch, title=blocks[0][1], author="Randy Singh, Kalsnet (KNet) Consulting")
    B = colors.HexColor(REPORT_BLUE)
    st = lambda name, **k: ParagraphStyle(name, **{**dict(fontName="Helvetica", fontSize=10.5, leading=14.5, textColor=colors.HexColor("#191919"), spaceAfter=7), **k})
    body, cell = st("b"), st("c", fontSize=9, leading=11.5, spaceAfter=0)
    head = st("hc", fontName="Helvetica-Bold", fontSize=9, leading=11.5, textColor=colors.white, spaceAfter=0)
    h1 = st("h", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=B, spaceBefore=12, spaceAfter=6)
    fh = st("fh", fontName="Helvetica-Bold", fontSize=11, leading=14, spaceAfter=3)
    cap = st("cap", fontSize=9, leading=12, textColor=colors.HexColor("#555555"), spaceAfter=12)
    e = lambda t: escape(str(t))
    out = [Paragraph(APP, st("t", fontName="Helvetica-Bold", fontSize=30, leading=36, textColor=B, alignment=TA_CENTER, spaceAfter=2)),
           Paragraph(TAGLINE, st("t2", fontName="Helvetica-Bold", fontSize=11, textColor=B, alignment=TA_CENTER, spaceAfter=2)),
           Paragraph(CREDIT, st("t3", fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=B, alignment=TA_CENTER, spaceAfter=12))]

    def table(rows, widths, header=True):
        t = Table(rows, colWidths=[w * W for w in widths], repeatRows=1 if header else 0)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), B), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor("#c5d3e6")),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7fb")]), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        return t

    for k, *v in blocks:
        if k == "title":
            out += [Paragraph(e(v[0]), st("tt", fontName="Helvetica-Bold", fontSize=17, leading=21, alignment=TA_CENTER, spaceAfter=2)), Paragraph(f"Report date: {_stamp()}", st("d", fontSize=9.5, alignment=TA_CENTER, spaceAfter=10))]
        elif k == "facts":
            big = st("big", fontName="Helvetica-Bold", fontSize=13, leading=16, alignment=TA_CENTER, spaceAfter=0)
            small = st("sm", fontSize=8.5, leading=11, alignment=TA_CENTER, spaceAfter=0)
            t = Table([[Paragraph(e(a), small) for a, _ in v[0]], [Paragraph(e(x), big) for _, x in v[0]]], colWidths=[W / len(v[0])] * len(v[0]))
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eaf1fb")), ("INNERGRID", (0, 0), (-1, -1), 0, colors.HexColor("#eaf1fb")), ("LINEAFTER", (0, 0), (-2, -1), 1, colors.white), ("BOTTOMPADDING", (0, 1), (-1, 1), 9), ("TOPPADDING", (0, 0), (-1, 0), 7), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            out += [t, Spacer(1, 10)]
        elif k == "p":
            out.append(Paragraph(e(v[0]), body))
        elif k == "h":
            out += [CondPageBreak(1.6 * inch), Paragraph(e(v[0]), h1)]
        elif k == "table":
            out += [table([[Paragraph(e(c), head) for c in v[0].columns]] + [[Paragraph(e(x), cell) for x in r] for r in v[0].itertuples(index=False)], v[1]), Spacer(1, 10)]
        elif k == "img":
            iw, ih = ImageReader(io.BytesIO(v[0])).getSize()
            w = min(W, 6.3 * inch)
            h = w * ih / iw
            if h > 5.2 * inch:
                w, h = w * 5.2 * inch / h, 5.2 * inch
            out.append(KeepTogether([Image(io.BytesIO(v[0]), w, h), Paragraph(e(v[1]), cap)]))
        elif k == "finding":
            sev = Table([[Paragraph(e(v[0]), fh), Paragraph(e(v[1]), st("sv", fontName="Helvetica-Bold", fontSize=10, alignment=TA_CENTER, spaceAfter=0))]], colWidths=[W * .84, W * .16])
            sev.setStyle(TableStyle([("BACKGROUND", (1, 0), (1, 0), colors.HexColor({"Critical": "#f6b9b9", "High": "#fbd3bf", "Medium": "#fde3a7", "Low": "#d3e6fb"}[v[1]])), ("LEFTPADDING", (0, 0), (0, 0), 0), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            out.append(KeepTogether([sev] + [Paragraph(f"<b>{e(a)}.</b> {e(x)}", st("fb", spaceAfter=3)) for a, x in v[2]] + [Spacer(1, 10)]))

    def deco(c, d):
        c.saveState()
        c.setFont("Helvetica", 8.5)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(.75 * inch, .5 * inch, CREDIT)
        c.drawRightString(letter[0] - .75 * inch, .5 * inch, f"Page {d.page}")
        c.setStrokeColor(B)
        c.setLineWidth(1.5)
        c.line(.75 * inch, letter[1] - .6 * inch, letter[0] - .75 * inch, letter[1] - .6 * inch)
        c.restoreState()

    doc.build(out, onFirstPage=deco, onLaterPages=deco)
    return buf.getvalue()


# ------------------------------------------------------------ Word
def _shade(cell, hexv):
    x = OxmlElement("w:shd")
    for a, b in (("val", "clear"), ("color", "auto"), ("fill", hexv.lstrip("#"))):
        x.set(qn("w:" + a), b)
    cell._tc.get_or_add_tcPr().append(x)


def to_docx(blocks):
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(.9)
    sec.top_margin = sec.bottom_margin = Inches(.85)
    d.core_properties.title, d.core_properties.author = blocks[0][1], "Randy Singh, Kalsnet (KNet) Consulting"
    W, blue = 6.7, RGBColor(0x0b, 0x3f, 0xae)
    n = d.styles["Normal"]
    n.font.name, n.font.size = "Arial", Pt(11)
    n.paragraph_format.space_after = Pt(7)
    for name, size in (("Title", 30), ("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12)):
        s = d.styles[name]
        s.font.name, s.font.size, s.font.bold, s.font.color.rgb = "Arial", Pt(size), True, blue
        rf = s.element.get_or_add_rPr().get_or_add_rFonts()
        for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            rf.attrib.pop(qn("w:" + a), None)

    def centered(t, size, style=None, color=blue):
        p = d.add_paragraph(style=style)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(t)
        r.bold, r.font.size = True, Pt(size)
        r.font.color.rgb = color
        return p

    def table(rows, widths, header=True, size=9.5):
        t = d.add_table(len(rows), len(rows[0]))
        t.style, t.autofit = "Table Grid", False
        for i, row in enumerate(rows):
            for j, x in enumerate(row):
                c = t.cell(i, j)
                c.width = Inches(widths[j] * W)
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(2)
                r = p.add_run(str(x))
                r.font.size = Pt(size)
                if header and i == 0:
                    r.bold, r.font.color.rgb = True, RGBColor(255, 255, 255)
                    _shade(c, REPORT_BLUE)
            pr = t.rows[i]._tr.get_or_add_trPr()
            pr.append(OxmlElement("w:cantSplit"))
            if header and i == 0:
                pr.append(OxmlElement("w:tblHeader"))
        for j, w in enumerate(widths):
            t.columns[j].width = Inches(w * W)
        d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    centered(APP, 30, "Title")
    centered(TAGLINE, 11)
    centered(CREDIT, 13)
    for k, *v in blocks:
        if k == "title":
            centered(v[0], 17, "Heading 1", RGBColor(0x19, 0x19, 0x19))
            centered(f"Report date: {_stamp()}", 9.5, color=RGBColor(0x55, 0x55, 0x55))
        elif k == "facts":
            t = table([[a for a, _ in v[0]], [x for _, x in v[0]]], [1 / len(v[0])] * len(v[0]), False)
            for i in (0, 1):
                for c in t.rows[i].cells:
                    _shade(c, "#eaf1fb")
                    c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if i:
                        c.paragraphs[0].runs[0].font.size, c.paragraphs[0].runs[0].bold = Pt(12), True
        elif k == "p":
            d.add_paragraph(v[0])
        elif k == "h":
            d.add_heading(v[0], 2)
        elif k == "table":
            table([list(v[0].columns)] + v[0].astype(str).values.tolist(), v[1])
        elif k == "img":
            iw, ih = ImageReader(io.BytesIO(v[0])).getSize()
            w = min(6.4, 5.5 * iw / ih)
            p = d.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(io.BytesIO(v[0]), width=Inches(w))
            pr = p._p.find(".//" + qn("wp:docPr"))
            pr.set("descr", v[1])
            c = d.add_paragraph().add_run(v[1])
            c.font.size, c.font.color.rgb = Pt(9.5), RGBColor(0x55, 0x55, 0x55)
        elif k == "finding":
            d.add_heading(f"{v[0]} ({v[1]})", 3)
            for i, (a, x) in enumerate(v[2]):
                p = d.add_paragraph()
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.keep_with_next = i < len(v[2]) - 1
                p.add_run(a + ". ").bold = True
                p.add_run(str(x))
    f = sec.footer.paragraphs[0]
    f.paragraph_format.tab_stops.add_tab_stop(Inches(W), alignment=2)
    f.style.paragraph_format.tab_stops.clear_all()
    r = f.add_run(CREDIT + "\tPage ")
    r2 = f.add_run()
    for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        x = OxmlElement("w:fldChar" if typ else "w:instrText")
        if typ:
            x.set(qn("w:fldCharType"), typ)
        else:
            x.text = txt
        r2._r.append(x)
    r.font.size = r2.font.size = Pt(8.5)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------ text
def to_text(blocks, width=92):
    wrap = lambda t, ind="": "\n".join(textwrap.wrap(str(t), width, initial_indent=ind, subsequent_indent=ind))
    out = [APP.upper(), wrap(TAGLINE), CREDIT, ""]
    for k, *v in blocks:
        if k == "title":
            out += [v[0].upper(), f"Report date: {_stamp()}", ""]
        elif k == "facts":
            out += [f"{a + ':':<24}{x}" for a, x in v[0]] + [""]
        elif k == "p":
            out += [wrap(v[0]), ""]
        elif k == "h":
            out += ["", v[0].upper(), ""]
        elif k == "img":
            out += [wrap("Chart in the PDF and Word reports: " + v[1]), ""]
        elif k == "finding":
            out += [f"{v[0]}", f"    Severity: {v[1]}"] + [wrap(f"{a}: {x}", "    ") for a, x in v[2]] + [""]
        elif k == "table":
            cols = [max(6, int(w * width) - 2) for w in v[1]]
            for r in [list(v[0].columns)] + v[0].astype(str).values.tolist():
                parts = [textwrap.wrap(str(x), c) or [""] for x, c in zip(r, cols)]
                for i in range(max(map(len, parts))):
                    out.append("  ".join((p[i] if i < len(p) else "").ljust(c) for p, c in zip(parts, cols)).rstrip())
            out.append("")
    return "\n".join(out).encode("utf-8")


def findings_table(results):
    return pd.DataFrame([{"Use Case": BY_ID[r["uc"]].name, **{k: v for k, v in f.items() if k != "Evidence"}, "Evidence": ", ".join(f["Evidence"])} for r in results for f in r["findings"]])


# ------------------------------------------------------------ reading saved reports
def read_report(name, raw):
    """Text of a saved PDF, Word or text report, or a table for CSV."""
    n = name.lower()
    if n.endswith(".csv"):
        return pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig")
    if n.endswith(".pdf"):
        return "\n\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(raw)).pages)
    if n.endswith(".docx"):
        d = Document(io.BytesIO(raw))
        return "\n\n".join(p.text if hasattr(p, "text") else "\n".join("   ".join(c.text for c in r.cells) for r in p.rows) for p in d.iter_inner_content())
    return raw.decode("utf-8-sig", errors="replace")


# ============================================================================
# PART 5. INTERFACE
# ============================================================================
THEME = {"theme.base": "light", "theme.primaryColor": "#0b3fae", "theme.textColor": "#191919", "theme.backgroundColor": "#ffffff",
         "theme.secondaryBackgroundColor": "#eaf1fb", "client.toolbarMode": "minimal"}
THEME_CHANGED = any(st_config.get_option(k) != v for k, v in THEME.items())
for k, v in THEME.items():
    st_config.set_option(k, v)

st.set_page_config(page_title=APP, layout="wide", initial_sidebar_state="auto")
ss = st.session_state
if THEME_CHANGED:
    st.rerun()
for key in ("cfg", "upload", "fixed", "tracker"):
    ss.setdefault(key, {})

st.html("""<style>
.block-container{padding-top:4.5rem;max-width:1600px}
.ttl{text-align:center;color:#0b3fae;font-weight:800;line-height:1.15;margin-bottom:.4rem}
.ttl .a{font-size:clamp(2.2rem,5vw,4rem)} .ttl .b{font-size:clamp(1rem,1.7vw,1.4rem);margin-top:.3rem} .ttl .c{font-size:clamp(1.15rem,2.1vw,1.75rem);margin-top:.4rem}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:.4rem 0}
.kpi div{background:#eaf1fb;border-radius:8px;padding:10px 14px} .kpi span{display:block;color:#444;font-size:.95rem} .kpi b{font-size:1.5rem;color:#191919}
.fnd{border:1px solid #c5d3e6;border-left:8px solid;border-radius:8px;padding:12px 16px;margin-bottom:12px}
.fnd h4{margin:0 0 4px;font-size:1.1rem;color:#191919} .fnd p{margin:5px 0;font-size:1rem;color:#191919}
h2,h3{color:#0b3fae!important}
section[data-testid="stSidebar"] [role="radiogroup"]{gap:6px;width:100%}
section[data-testid="stSidebar"] [role="radiogroup"]>label,section[data-testid="stSidebar"] [role="radiogroup"]>div{width:100%}
section[data-testid="stSidebar"] label[data-baseweb="radio"],section[data-testid="stSidebar"] [data-testid="stRadioOption"]{width:100%;margin:0;padding:9px 14px;background:#fff;border:1px solid #c5d3e6;border-left:6px solid #9dbbe8;border-radius:0 8px 8px 0;cursor:pointer}
section[data-testid="stSidebar"] [role="radiogroup"] p{font-size:1rem;line-height:1.3}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]>div>div:not([data-testid]){display:none}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover{border-color:#0b3fae}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:focus-visible){outline:3px solid #f2a600}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked){background:#0b3fae;border-color:#0b3fae}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) p{color:#fff;font-weight:700}
[data-testid="stElementToolbar"],[data-testid="stNumberInputStepDown"],[data-testid="stNumberInputStepUp"]{display:none}
</style>""")


# ------------------------------------------------------------ state and cached work
def default_cfg(i):
    return {"source": "Synthetic Data", "scenario": SCENARIOS[0], "n": 250, "percent": 8, "seed": 100 + i, "withheld": []}


@st.cache_data(show_spinner=False, max_entries=80)
def run_synthetic(i, scenario, n, percent, seed, withheld, fixed):
    return assess(i, generate(i, n, scenario, percent, seed, fixed).drop(columns=list(withheld)))


@st.cache_data(show_spinner="Testing the uploaded data", max_entries=30)
def run_uploaded(i, df):
    return assess(i, df)


def result(i):
    c = ss.cfg.setdefault(i, default_cfg(i))
    if c["source"] == "Uploaded Data" and i in ss.upload:
        return run_uploaded(i, ss.upload[i])
    return run_synthetic(i, c["scenario"], c["n"], c["percent"], c["seed"], tuple(c["withheld"]), tuple(sorted(ss.fixed.get(i, ()))))


def is_upload(i):
    return ss.cfg.get(i, {}).get("source") == "Uploaded Data" and i in ss.upload


def source_text(i):
    c = ss.cfg[i]
    if is_upload(i):
        return "Data uploaded by the user"
    extra = f", with {len(ss.fixed[i])} corrected controls" if ss.fixed.get(i) else ""
    return f"Synthetic data, {c['scenario']} scenario, {c['n']} records, random seed {c['seed']}{extra}"


@st.cache_data(show_spinner="Preparing the reports", max_entries=20)
def build_files(kind, _blocks_fn, token):
    b = _blocks_fn()
    return {"pdf": to_pdf(b), "docx": to_docx(b), "txt": to_text(b)}


def signature(results):
    return tuple((r["uc"], pd.util.hash_pandas_object(r["data"]).sum().item(), tuple(f["Status"] for f in r["findings"])) for r in results)


def keep(key, value):
    """Set a widget's starting value once. Its later value then survives page changes and is never reset."""
    if key not in ss:
        ss[key] = value
    return key


def show_table(df, height=None, **kw):
    st.dataframe(df, hide_index=True, width="stretch", **({"height": height} if height else {}), **kw)


def kpis(items):
    st.html('<div class="kpi">' + "".join(f"<div><span>{escape(a)}</span><b>{escape(str(b))}</b></div>" for a, b in items) + "</div>")


def downloads(kind, blocks_fn, results, base, dataset=None):
    token = (signature(results), date.today().isoformat(), tuple(source_text(r["uc"]) for r in results))
    key = f"files {kind}"
    if ss.get(key, (None,))[0] != token:
        st.write("Select the button to create PDF, Word, text and CSV files from the results shown on this page.")
        if not st.button("Prepare Report Files", type="primary", key="prep " + kind):
            return
        ss[key] = (token, build_files(kind, blocks_fn, token))
    f = ss[key][1]
    docx_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    items = [("Download PDF Report", f["pdf"], "pdf", "application/pdf"), ("Download Word Report", f["docx"], "docx", docx_type), ("Download Text Report", f["txt"], "txt", "text/plain"),
             ("Download CSV Findings", safe_csv(findings_table(results)), "csv", "text/csv")]
    if dataset is not None:
        items.append(("Download CSV Dataset", safe_csv(dataset), "csv", "text/csv"))
    for col, (label, data, ext, mime) in zip(st.columns(len(items)), items):
        name = f"{base} {'Dataset' if 'Dataset' in label else 'Findings' if ext == 'csv' else 'Report'}.{ext}".replace(" ", "_")
        col.download_button(label, data, name, mime, key=f"{kind} {label}", width="stretch", on_click="ignore")


# ------------------------------------------------------------ page 1
def upload_panel(uc):
    st.write("Upload assessment data that you are authorized to use. CSV and JSON files are accepted. The data stays in this session and is not saved by the application.")
    a, b = st.columns([2, 1])
    file = a.file_uploader("Assessment data file", ["csv", "json"], key=f"up {uc.id}")
    tpl = generate(uc.id, 100, "Clean Baseline", 0, 1).head(5)
    b.write("The template shows the field names and example values.")
    b.download_button("Download CSV Template", safe_csv(tpl), f"Use_Case_{uc.id}_Template.csv", "text/csv", key=f"tpl {uc.id}", on_click="ignore")
    if not file:
        if uc.id not in ss.upload:
            st.info("No file has been loaded yet. Synthetic results are shown until a file is loaded.")
        return
    try:
        raw = read_table(file.name, file.getvalue())
    except Exception:
        st.error("This file could not be read. Check that it is a valid CSV or JSON file with at least one record.")
        return
    guess = guess_mapping(uc, raw.columns)
    st.write(f"{len(raw)} records were read. Match each application field to a column in the file. Matching names are selected automatically.")
    opts = ["Not in file"] + list(raw.columns)
    mapping = {}
    with st.form(f"map {uc.id}"):
        cols = st.columns(3)
        for k, f in enumerate(uc.fields):
            v = cols[k % 3].selectbox(f.name, opts, index=opts.index(guess[f.name]) if guess[f.name] else 0, key=f"map {uc.id} {f.name} {file.file_id}")
            mapping[f.name] = None if v == "Not in file" else v
        go = st.form_submit_button("Load and Test Data", type="primary")
    if go:
        if not any(mapping.values()):
            st.error("Match at least one field before testing.")
            return
        df, notes = conform(uc, raw, mapping)
        ss.upload[uc.id] = df
        ss.notes = {**ss.get("notes", {}), uc.id: notes}
        ss.tracker = {k: v for k, v in ss.tracker.items() if not k.startswith(f"Control {uc.id}.")}
    for n in ss.get("notes", {}).get(uc.id, []):
        st.warning(n)


def data_bar(uc):
    c = ss.cfg.setdefault(uc.id, default_cfg(uc.id))
    with st.container(border=True):
        st.subheader("Synthetic Data Bar")
        src = st.radio("Data source", ["Synthetic Data", "Uploaded Data"], horizontal=True, key=keep(f"src {uc.id}", c["source"]))
        c["source"] = src
        if src == "Uploaded Data":
            return upload_panel(uc)
        with st.form(f"bar {uc.id}", border=False):
            q = st.columns([1.4, 1.3, 1.3, .8])
            sc = q[0].selectbox("Scenario", SCENARIOS, key=keep(f"sc {uc.id}", c["scenario"]))
            n = q[1].slider("Number of records", 100, 2000, step=50, key=keep(f"n {uc.id}", c["n"]))
            p = q[2].slider("Weakness level in percent", 1, 30, key=keep(f"p {uc.id}", c["percent"]))
            seed = q[3].number_input("Random seed", 1, 99999, key=keep(f"seed {uc.id}", c["seed"]))
            w = st.multiselect("Evidence to leave out. This shows how missing evidence is reported as Not Tested.", [f.name for f in uc.fields[1:]], key=keep(f"w {uc.id}", c["withheld"]), placeholder="Choose fields to leave out")
            st.caption(" ".join(f"{k}: {v}" for k, v in SCENARIO_HELP.items()) + " The same seed always produces the same data.")
            if st.form_submit_button("Run Test", type="primary"):
                new = dict(scenario=sc, n=n, percent=p, seed=int(seed), withheld=w)
                if any(c[k] != v for k, v in new.items()):
                    ss.fixed.pop(uc.id, None)
                    ss.tracker = {k: v for k, v in ss.tracker.items() if not k.startswith(f"Control {uc.id}.")}
                c.update(new)
                st.success("Test complete. The results below use these settings.")


def finding_card(f):
    color = SEV_COLOR[f["Severity"]] if f["Status"] == "Fail" else "#8a8a8a" if f["Status"] == "Not Tested" else "#008a17"
    rows = [("Result", f["Result"]), ("Test condition", f["Test Condition"])]
    if f["Status"] == "Fail":
        rows += [("What it means", f["Meaning"]), ("Recommended action", f["Recommended Action"]), ("Evidence", ", ".join(f["Evidence"]) + (f" and {f['Records Flagged'] - len(f['Evidence'])} more" if f["Records Flagged"] > len(f["Evidence"]) else ""))]
    else:
        rows.append(("If this control fails", f["Meaning"]))
    st.html(f'<div class="fnd" style="border-left-color:{color}"><h4>{escape(f["Control"])}: {escape(f["Name"])}</h4><p><b>Status: {f["Status"]}. Severity: {f["Severity"]}.</b></p>'
            + "".join(f"<p><b>{escape(a)}.</b> {escape(b)}</p>" for a, b in rows) + "</div>")


def show_chart(res, spec):
    st.subheader(spec.title)
    c = build(res, spec)
    if c is None:
        st.info("This chart needs fields or flagged records that are not present in the selected data.")
    else:
        st.altair_chart(c, theme=None)
        st.caption(spec.caption)


def page_assessment(uc):
    st.header(f"Use Case {uc.id}: {uc.name}")
    st.write(f"Security area: {uc.area}. Priority: {uc.priority}.")
    data_bar(uc)
    res = result(uc.id)
    kpis([("Overall Rating", res["rating"]), ("Risk Score of 100", "Not available" if res["risk"] is None else res["risk"]), ("Records Tested", res["records"]), ("Records Flagged", res["flagged"]),
          ("Controls Failed", res["failed"]), ("Controls Passed", res["passed"]), ("Controls Not Tested", res["untested"])])
    st.write(summary_text(res))
    st.caption(f"Data source: {source_text(uc.id)}. A higher risk score is worse.")

    mid, right = st.columns([1.25, 1], gap="large")
    with mid:
        st.subheader("Use Case Explanation")
        st.markdown(f"**Objective.** {uc.objective}\n\n**How it is tested.** {uc.method}\n\n**Expected outcome.** {uc.outcome}")
        st.subheader("Concept Diagram")
        st.image(concept(uc), width="stretch")
        st.caption("Read the boxes in step order. Lines show how information moves. Colors show the role of each box.")
        st.subheader("Assessment Fields")
        st.table(pd.DataFrame([{"Field": f.name, "Explanation": f.desc} for f in uc.fields]).set_index("Field"))
        st.markdown(f"**Typical evidence sources.** {uc.sources}.\n\n**Reference standards.** {uc.refs}")
        st.header("Graphs and Charts")
        st.subheader("Records flagged by each control")
        st.altair_chart(controls_chart(res), theme=None)
        st.caption("Longer bars affect more records. Color shows how serious each control is.")
        for spec in uc.charts:
            if spec.kind != "network":
                show_chart(res, spec)
    with right:
        st.subheader("Findings and Recommendations")
        order = {"Fail": 0, "Not Tested": 1, "Pass": 2}
        for f in sorted(res["findings"], key=lambda f: (order[f["Status"]], SEVERITIES.index(f["Severity"]))):
            finding_card(f)

    for spec in uc.charts:
        if spec.kind == "network":
            show_chart(res, spec)

    if uc.id == 5:
        st.subheader("Possible Attack Paths")
        paths = attack_paths(res)
        st.write("These routes join flagged connections from a workstation to a mission critical system. They show what is possible, not proof of an attack." if paths else "No path from a workstation to a mission critical system was found in the flagged connections.")
        for i, p in enumerate(paths, 1):
            st.write(f"Path {i}. " + ", then ".join(p) + ".")
    if uc.id == 15:
        st.subheader("Consolidated Incidents")
        inc = incidents(res)
        if len(inc):
            st.write("Each row joins related events into one incident. Confidence is 15 points for each security layer plus 40 percent of the average event score, up to 99.")
            st.table(inc.set_index("Incident"))
        else:
            st.write("No coordinated incident was found in the selected data.")

    st.header("Complete Dataset")
    a, b = st.columns([1, 2])
    view = a.selectbox("Records to display", ["All records", "Flagged records only", "Unusual records not flagged by any control"], key=f"view {uc.id}")
    d = res["data"]
    if view.startswith("Flagged"):
        d = d[d["Assessment Result"] == "Flagged"]
    elif view.startswith("Unusual"):
        d = d[(d["Assessment Result"] == "Normal") & (d["Unusual Score"] >= UNUSUAL)]
    b.write(f"Showing {len(d)} of {res['records']} records with all fields. Flagged records are shaded red. {ADVISORY}")
    styled = d.style.apply(lambda r: ["background-color:#fdeaea" if r["Assessment Result"] == "Flagged" else ""] * len(r), axis=1).format(precision=1, na_rep="Blank") if len(d) <= 3000 else d
    show_table(styled, 460)

    st.header("Export Results")
    downloads(f"uc{uc.id}", lambda: use_case_blocks(res, source_text(uc.id)), [res], f"KNet EnclaveGuard Use Case {uc.id}", res["data"])


# ------------------------------------------------------------ page 2
def all_results():
    with st.spinner("Testing all 15 use cases"):
        return {u.id: result(u.id) for u in USE_CASES}


def page_posture():
    st.header("Enclave Posture Dashboard")
    st.write("This page combines the current result of all 15 use cases, using the settings or uploaded data chosen for each one.")
    rs = all_results()
    p = posture(rs, ss.tracker)
    kpis([("Overall Rating", p["rating"]), ("Posture Score", "Not available" if p["overall"] is None else f"{p['overall']} percent"), ("Failed Controls", len(p["fails"])), ("Critical Failures", len(p["critical"]))])
    ups = [u.id for u in USE_CASES if is_upload(u.id)]
    src = "Synthetic data for all use cases" if not ups else "Uploaded data for use cases " + ", ".join(map(str, ups)) + (" and synthetic data for the others" if len(ups) < 15 else "")
    st.caption(f"Data source: {src}.")
    if p["critical"]:
        st.error(f"{len(p['critical'])} critical controls failed. The enclave is rated Critical whatever the posture score, because one critical weakness can defeat many strong controls.")
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("Score by Security Area")
        st.altair_chart(area_chart(p["areas"]), theme=None)
        st.caption("A higher score is better. Each area is the average of its use cases. The overall score is the average of the five areas.")
    with b:
        st.subheader("Key Measurements")
        st.table(pd.DataFrame([{"Measurement": k, "Value": "Not available" if v is None else str(v)} for k, v in p["metrics"].items()]).set_index("Measurement"))
    st.subheader("Failed Controls by Use Case")
    if (c := failures_chart(rs)) is not None:
        st.altair_chart(c, theme=None)
    st.subheader("Results for All Use Cases")
    show_table(pd.DataFrame([{"Use Case": f"{u.id}. {u.name}", "Security Area": u.area, "Rating": rs[u.id]["rating"], "Risk Score": rs[u.id]["risk"], "Failed": rs[u.id]["failed"], "Passed": rs[u.id]["passed"], "Not Tested": rs[u.id]["untested"], "Records Flagged": rs[u.id]["flagged"]} for u in USE_CASES]), 565)
    st.subheader("How Scores Are Calculated")
    st.write(METHOD)
    st.header("Export Executive Report")
    downloads("exec", lambda: executive_blocks(rs, p, src), list(rs.values()), "KNet EnclaveGuard Executive")


# ------------------------------------------------------------ page 3
STATUSES = ["Open", "In Progress", "Correction Applied", "Risk Accepted"]


def page_tracker():
    st.header("Remediation Tracker")
    st.write("Every failed control is listed here. Set the status to Correction Applied, then select Retest Corrected Findings. For synthetic data the application corrects the planted weakness and runs the same test again. For uploaded data, load a new file collected after the correction, because only new evidence can prove that a weakness is gone.")
    rs = all_results()
    rows = []
    for u in USE_CASES:
        for f in rs[u.id]["findings"]:
            t = ss.tracker.get(f["Control"], {})
            if f["Status"] == "Fail":
                rows.append({"Control": f["Control"], "Finding": f["Name"], "Severity": f["Severity"], "Status": t.get("Status", "Open"), "Owner": t.get("Owner", ""),
                             "Due Date": t.get("Due Date") or date.today() + timedelta(days={"Critical": 3, "High": 14, "Medium": 45, "Low": 90}[f["Severity"]]), "Records Flagged": f["Records Flagged"], "Use Case": u.name, "Recommended Action": f["Recommended Action"]})
    if ss.get("retest"):
        st.subheader("Latest Retest Results")
        st.table(pd.DataFrame(ss.retest).set_index("Control"))
    if not rows:
        st.success("No failed controls remain in the current results.")
        return
    df = pd.DataFrame(rows).sort_values("Severity", key=lambda s: s.map(SEVERITIES.index), kind="stable")
    kpis([("Findings Listed", len(df))] + [(s, int((df["Status"] == s).sum())) for s in STATUSES])
    with st.form("track"):
        ed = st.data_editor(df, hide_index=True, width="stretch", height=560, key=f"edit {ss.get('round', 0)}", disabled=["Control", "Finding", "Use Case", "Severity", "Records Flagged", "Recommended Action"],
                            column_config={"Status": st.column_config.SelectboxColumn(options=STATUSES, required=True), "Due Date": st.column_config.DateColumn(format="YYYY-MM-DD")})
        a, b, _ = st.columns([1, 1.4, 3])
        save, test = a.form_submit_button("Save Changes"), b.form_submit_button("Retest Corrected Findings", type="primary")
    if save or test:
        for r in ed.to_dict("records"):
            ss.tracker[r["Control"]] = {k: r[k] for k in ("Status", "Owner", "Due Date")}
        ss.round = ss.get("round", 0) + 1
        if test:
            out = []
            todo = [r for r in ed.to_dict("records") if r["Status"] == "Correction Applied"]
            for r in todo:
                i, k = map(int, r["Control"].split()[1].split("."))
                if not is_upload(i):
                    ss.fixed.setdefault(i, set()).add(k - 1)
            for r in todo:
                i, k = map(int, r["Control"].split()[1].split("."))
                f = result(i)["findings"][k - 1]
                good = f["Status"] == "Pass"
                note = "Verified. The same test now passes." if good else ("Not verified. Upload new evidence collected after the correction." if is_upload(i) else "Not verified. Records linked to another open finding still fail this test.")
                ss.tracker[r["Control"]]["Status"] = "Correction Applied" if good else "In Progress"
                out.append({"Control": r["Control"], "Finding": r["Finding"], "Flagged Before": r["Records Flagged"], "Flagged After": f["Records Flagged"], "Result": note})
            ss.retest = out
        st.rerun()
    st.download_button("Download CSV Remediation Plan", safe_csv(df), "KNet_EnclaveGuard_Remediation_Plan.csv", "text/csv", on_click="ignore")
    if any(ss.fixed.values()) and st.button("Restore Original Synthetic Weaknesses"):
        ss.fixed, ss.tracker, ss.retest = {}, {}, None
        st.rerun()


# ------------------------------------------------------------ page 4
def page_reports():
    st.header("Upload Saved Results")
    st.write("Upload a saved result in PDF, Word, text or CSV format to read it here. A CSV Findings file is also compared with the current results, which shows what has changed since the report was saved.")
    file = st.file_uploader("Saved result file", ["pdf", "docx", "txt", "csv"])
    if not file:
        st.info("Reports are created at the end of each use case page and on the Enclave Posture Dashboard.")
        return
    try:
        got = read_report(file.name, file.getvalue())
    except Exception:
        st.error("This file could not be read. It may be damaged, protected by a password or saved in another format.")
        return
    if isinstance(got, str):
        if not got.strip():
            st.warning("No text was found. The file may contain only images.")
        else:
            st.subheader("Report Contents")
            st.text_area("Text read from the file", got, height=560)
        return
    if {"Control", "Status", "Records Flagged"} <= set(got.columns):
        rs = all_results()
        now = pd.concat([pd.DataFrame(r["findings"]) for r in rs.values()])[["Control", "Name", "Severity", "Status", "Records Flagged"]]
        m = got[["Control", "Status", "Records Flagged"]].merge(now, on="Control", suffixes=(" Saved", " Now"))
        change = lambda r: "No change" if r["Status Saved"] == r["Status Now"] else "Corrected" if (r["Status Saved"], r["Status Now"]) == ("Fail", "Pass") else "New failure" if r["Status Now"] == "Fail" else "Status changed"
        m["Change"] = [change(r) for r in m.to_dict("records")]
        st.subheader("Comparison With Current Results")
        kpis([(k, int((m["Change"] == k).sum())) for k in ("Corrected", "New failure", "Status changed", "No change")])
        show_table(m[["Control", "Name", "Severity", "Status Saved", "Status Now", "Records Flagged Saved", "Records Flagged Now", "Change"]])
    st.subheader("File Contents")
    show_table(got, 460)


# ------------------------------------------------------------ page 5
def page_guide():
    st.header("Platform Architecture and Standards")
    st.image(diagram(*PLATFORM, "Platform architecture"), width="stretch")
    st.caption("This is the target architecture. The application performs steps 2 to 5 on synthetic or uploaded data. It has no live connection to security tools and never changes an enclave system.")
    st.subheader("Reference Standards")
    st.table(pd.DataFrame([("NIST SP 800-53", "Security and privacy controls"), ("NIST SP 800-207", "Zero Trust Architecture"), ("NIST SP 800-61", "Incident response"), ("NIST SP 800-115", "Technical security testing"),
                           ("DoD RMF", "Risk Management Framework"), ("MITRE ATTACK", "Adversary tactics and techniques"), ("CIS Controls", "Practical security safeguards")], columns=["Standard", "Use in the assessment"]).set_index("Standard"))
    st.subheader("Use in Classified Environments")
    st.write("Data collection, processing, storage and external connections must stay inside the approved security boundary and follow the classification and authorization requirements of the enclave. The application runs fully offline after installation.")


def page_mock():
    st.header("Mock GUI")
    st.write("This picture shows where each part of the assessment page is found. The values are illustrative.")
    st.image(mock_gui(), width="stretch")


st.html(f'<div class="ttl"><div class="a">{APP}</div><div class="b">{TAGLINE}</div><div class="c">{CREDIT}</div></div>')
PAGES = {"Enclave Posture Dashboard": page_posture, "Remediation Tracker": page_tracker, "Upload Saved Results": page_reports,
         "Architecture and Standards": page_guide, "Mock GUI": page_mock}
with st.sidebar:
    st.subheader("Use Cases and Pages")
    tab = st.radio("Select a tab", list(BY_ID) + list(PAGES), format_func=lambda t: f"{t}. {BY_ID[t].name}" if t in BY_ID else t,
                   label_visibility="collapsed", key="tab")
if tab in BY_ID:
    page_assessment(BY_ID[tab])
else:
    PAGES[tab]()