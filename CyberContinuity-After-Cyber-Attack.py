



# CyberContinuity 360 - Universal Cyber Resilience & Mission Recovery Platform
# Developed by Randy Singh, Computer Scientist, Kalsnet (KNet) Consulting

# Philosophy: an organization may lose its technology temporarily, but it should
# never lose its ability to perform its essential mission.

# One common engine (scoring, dependency mapping, prioritisation, scheduling,
# reconciliation) + eight industry "use-case packs". Ships with synthetic data;
# the sidebar lets you upload real CSV files in the same layout (production mode).

import datetime as dt
import io
import textwrap
import urllib.parse
from xml.sax.saxutils import escape as xml_escape

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="CyberContinuity 360", page_icon="🛡️", layout="wide")

# --------------------------------------------------------------------------
# Identity
# --------------------------------------------------------------------------
APP_NAME = "CyberContinuity 360"
APP_SUBTITLE = "Universal Cyber Resilience & Mission Recovery Platform"
DEVELOPER = "Developed by Randy Singh, Computer Scientist, Kalsnet (KNet) Consulting"
TAGLINE = "Detect. Contain. Continue. Recover."
PHILOSOPHY = ("An organization may lose its technology temporarily, but it should "
              "never lose its ability to perform its essential mission.")
BLUE = "#0B3D91"
DISCLAIMER = ("Demonstration output. Figures come from synthetic (or user-uploaded) data and "
              "simplified models. They are decision-support aids, not certified assessments, "
              "legal advice or guarantees of protection.")
DEMO_BASE_TIME = dt.datetime.combine(dt.date.today(), dt.time(9, 0))
STATUS_COLORS = {"Healthy": "#2e7d32", "Degraded": "#f9a825", "Isolated": "#1565c0", "Down": "#c62828"}
SEV_COLORS = {"Low": "#2e7d32", "Medium": "#f9a825", "High": "#ef6c00", "Critical": "#c62828"}
IMPACT_FACTOR = {"Healthy": 0.0, "Down": 1.0, "Isolated": 0.8, "Degraded": 0.4}
MODULES = ["Detect", "Contain", "Continue", "Recover", "Reconcile"]
MODULE_COLORS = {"Detect": "#1565c0", "Contain": "#6a1b9a", "Continue": "#ef6c00",
                 "Recover": "#2e7d32", "Reconcile": "#37474f"}
MODULE_DESC = {
    "Detect": "Tab 'Detect': anomaly scoring of events and hash-based integrity checks on records.",
    "Contain": "Tab 'Contain': dependency map, exposure scores and isolation readiness.",
    "Continue": "Tab 'Continue': degraded-mode capacity and the approved manual procedures.",
    "Recover": "Tab 'Recover': priority-ranked, dependency-aware restoration schedule against RTO.",
    "Reconcile": "Tab 'Reconcile': matching of work queued during the outage against what was processed.",
}

_COUNTER = [0]


# --------------------------------------------------------------------------
# Streamlit version-safe helpers
# --------------------------------------------------------------------------
def _key() -> str:
    _COUNTER[0] += 1
    return f"w{_COUNTER[0]}"


def show_plot(fig):
    fig.update_layout(margin=dict(l=10, r=10, t=50, b=10))
    try:
        st.plotly_chart(fig, width="stretch", key=_key())
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, key=_key())


def show_df(df: pd.DataFrame, height: int | None = None):
    kw = {"hide_index": True}
    if height:
        kw["height"] = height
    try:
        st.dataframe(df, width="stretch", **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, **kw)


def dl_button(label, data, file_name, mime):
    try:
        st.download_button(label, data, file_name=file_name, mime=mime, key=_key(), width="stretch")
    except TypeError:
        st.download_button(label, data, file_name=file_name, mime=mime, key=_key(), use_container_width=True)


# --------------------------------------------------------------------------
# Use-case packs (the industry-specific layer on top of one common engine)
# --------------------------------------------------------------------------
def S(sid, name, fn, crit, deps, rto, rpo, cost):
    return dict(system_id=sid, system_name=name, mission_function=fn, criticality=crit,
                depends_on=";".join(deps), rto_h=rto, rpo_h=rpo, hourly_impact_usd=cost)


FOUNDATION = [
    S("IAM", "Identity & Access Directory", "Logins and permissions for every system", 5, [], 4, 1, 40000),
    S("NET", "Core Network & DNS", "Connectivity between all systems", 5, [], 4, 4, 50000),
    S("VAULT", "Immutable Backup Vault", "Clean, protected restore source", 5, [], 8, 1, 20000),
    S("OOB", "Out-of-Band Communications", "Crisis calls/messages if email and VoIP are down", 4, [], 2, 24, 8000),
]

GENERIC_EVENTS = ["Impossible-travel login", "Admin login outside normal hours",
                  "Lateral movement (SMB/RDP burst)", "Mass file-encryption burst",
                  "Unusual bulk data export", "Security agent disabled"]

PACKS = {
    "benefits": dict(
        label="Social Security & Public Benefits", icon="🏛️",
        news_q=["Social Security Administration cyberattack", "public benefits agency ransomware"],
        hub=("CISA Known Exploited Vulnerabilities catalog", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
        what=("Benefit agencies pay millions of people on fixed schedules through one chain of systems: recipient "
              "records, identity checks, bank details and the payment engine. A ransomware outage stops payments; "
              "a quiet data-tampering attack can redirect them. This pack protects the whole chain."),
        how=("It watches payment and direct-deposit records for unauthorized change, ranks which services must be "
             "restored first, shows the manual and alternative-identity procedures that keep payments flowing at "
             "reduced capacity, and reconciles every payment queued during the outage after restoration."),
        safeguards=["Hash-based integrity checks on payment and bank-detail records catch silent edits",
                    "Dual approval and a cooling-off period for direct-deposit changes during an incident",
                    "Payments are issued only from the last verified clean file",
                    "Alternative identity checks (call-back, in-person) so real recipients are not locked out"],
        caps=[("Protect benefit recipient databases", "Contain"),
              ("Detect unauthorized changes to payment records", "Detect"),
              ("Detect suspicious changes in direct deposit information", "Detect"),
              ("Maintain benefit processing during ransomware", "Continue"),
              ("Provide alternative identity verification", "Continue"),
              ("Prioritize restoration of payment services", "Recover")],
        systems=[S("S1", "Beneficiary Records Database", "Master record of every recipient", 5, ["IAM", "NET", "VAULT"], 8, 1, 120000),
                 S("S2", "Payment Disbursement Engine", "Issues monthly benefit payments", 5, ["S1", "IAM", "NET"], 12, 1, 250000),
                 S("S3", "Direct Deposit Change Service", "Bank-account updates", 4, ["S1", "IAM"], 24, 4, 30000),
                 S("S4", "Identity Proofing Service", "Verifies who is applying", 4, ["IAM", "NET"], 12, 4, 45000),
                 S("S5", "Field Office Case System", "In-person claim intake", 3, ["S1", "IAM"], 24, 8, 25000),
                 S("S6", "Online Citizen Portal", "Self-service access", 2, ["S1", "S4", "NET"], 48, 12, 15000)],
        events=["Unauthorized payment-record change", "Direct-deposit change from new device", "Bulk edit of beneficiary records"],
        records=["Benefit payment records", "Direct-deposit bank details", "Beneficiary identity records"],
        unit="benefit payments",
        degraded=[("Benefit payments", "S2", "Pay from the last verified clean payment file; dual approval on every batch; no new bank changes", 70, "Payment Operations Lead"),
                  ("Alternative identity verification", "S4", "Call-back to number of record, in-person document check, knowledge-based questions", 60, "Identity Assurance Manager"),
                  ("Claims intake", "S5", "Paper/offline intake forms, keyed in after restoration", 50, "Field Office Director"),
                  ("Direct-deposit changes", "S3", "Freeze online changes; require in-person or mailed verification", 35, "Fraud Prevention Lead"),
                  ("Citizen self-service", "S6", "Phone line and public notices replace the online portal", 30, "Public Affairs Lead")]),
    "airlines": dict(
        label="Airlines & Aviation", icon="✈️",
        news_q=["airline cyberattack", "airport cyberattack systems outage"],
        hub=("Aviation ISAC (A-ISAC)", "https://www.a-isac.com/"),
        what=("Airlines depend on reservations, dispatch, crew scheduling and airport operational technology working "
              "together. Safety-critical functions must keep running, or stop safely, whatever happens to IT."),
        how=("It maps what dispatch and boarding depend on, flags attacks on reservation data, shows approved backup "
             "procedures and communications, and restores safety-critical services before commercial ones."),
        safeguards=["Safety-critical systems (dispatch, maintenance records) always rank ahead of revenue systems",
                    "Passenger and employee data are monitored for bulk access",
                    "IT/OT separation checks help stop attacks crossing into airport controllers",
                    "Backup communications are pre-approved and listed in the runbook"],
        caps=[("Detect attacks on reservation systems", "Detect"),
              ("Protect passenger and employee information", "Contain"),
              ("Handle airport operational-technology disruptions", "Contain"),
              ("Maintain flight scheduling and dispatch continuity", "Continue"),
              ("Maintain approved backup communication procedures", "Continue"),
              ("Prioritize restoration of safety-critical services", "Recover")],
        systems=[S("S1", "Reservation System (PSS)", "Bookings and ticketing", 5, ["IAM", "NET", "VAULT"], 4, 1, 400000),
                 S("S2", "Flight Dispatch & Scheduling", "Flight plans, aircraft and crew assignment", 5, ["IAM", "NET", "VAULT"], 2, 1, 500000),
                 S("S3", "Crew Management System", "Crew rosters and duty-time", 4, ["S2", "IAM"], 6, 1, 120000),
                 S("S4", "Airport Operations Control (OT)", "Baggage, gates, ground systems", 4, ["NET"], 6, 4, 150000),
                 S("S5", "Passenger Check-in & Boarding", "Check-in, boarding passes", 4, ["S1", "IAM", "NET"], 4, 1, 200000),
                 S("S6", "Loyalty & Passenger Data Platform", "Customer profiles", 2, ["S1", "IAM"], 48, 12, 20000)],
        events=["Reservation-system bulk query", "Dispatch configuration change", "OT controller command from IT network"],
        records=["Reservation records", "Crew duty-time records", "Aircraft maintenance logs"],
        unit="bookings and boarding transactions",
        degraded=[("Flight dispatch", "S2", "Approved backup dispatch: manual flight plans and load sheets verified by two dispatchers", 75, "Dispatch Director"),
                  ("Check-in & boarding", "S5", "Manual check-in with printed manifests; gate-agent boarding reconciliation", 55, "Airport Operations Manager"),
                  ("Crew scheduling", "S3", "Crew-desk phone tree and approved backup roster; paper duty-time log", 60, "Crew Operations Manager"),
                  ("Airport operations (OT)", "S4", "Manual baggage and gate procedures; ground radio", 50, "Airport Duty Manager"),
                  ("Passenger & crew communications", "OOB", "Approved backup comms: radio, satellite phone, SMS broadcast", 80, "Crisis Communications Lead")]),
    "federal": dict(
        label="Federal & State Departments", icon="🏢",
        news_q=["state government cyberattack", "federal agency cyberattack"],
        hub=("MS-ISAC (state & local government)", "https://www.cisecurity.org/ms-isac"),
        what=("Federal and state departments hold citizen records and deliver tax, licensing and benefit services, "
              "often through data exchanges shared with other agencies."),
        how=("It flags compromised employee accounts, protects interagency feeds with integrity checks, keeps essential "
             "public services running through approved manual processes, and gives one shared view for coordinating response."),
        safeguards=["Account-takeover detection on government employee identities",
                    "Integrity checks on citizen records and interagency feeds",
                    "Essential services (tax, licensing, benefits) have documented manual fallbacks",
                    "One coordination view so agencies act on the same facts"],
        caps=[("Protect citizen records", "Contain"),
              ("Detect compromised government employee accounts", "Detect"),
              ("Protect interagency data exchanges", "Detect"),
              ("Continue essential public services during outages", "Continue"),
              ("Maintain tax, licensing and benefit services", "Recover"),
              ("Coordinate cyber incident response", "Recover")],
        systems=[S("S1", "Citizen Records Repository", "Master citizen records", 5, ["IAM", "NET", "VAULT"], 12, 1, 150000),
                 S("S2", "Tax Processing Platform", "Filing and refunds", 5, ["S1", "IAM", "NET"], 12, 2, 220000),
                 S("S3", "Licensing & Permits System", "Licences and permits", 4, ["S1", "IAM"], 24, 4, 60000),
                 S("S4", "Benefits Eligibility Service", "Eligibility decisions", 4, ["S1", "IAM"], 24, 4, 80000),
                 S("S5", "Interagency Data Exchange Gateway", "Data sharing with other agencies", 4, ["IAM", "NET"], 8, 1, 70000),
                 S("S6", "Employee HR & Access Portal", "Staff services", 3, ["IAM"], 48, 12, 20000)],
        events=["Citizen-record bulk access", "Government employee account takeover", "Interagency feed anomaly"],
        records=["Citizen master records", "Tax filing records", "License & permit records"],
        unit="public-service transactions",
        degraded=[("Citizen records access", "S1", "Read-only snapshot from the vault for essential lookups", 60, "Records Manager"),
                  ("Tax & refund processing", "S2", "Accept filings on paper/batch; hold refunds for integrity review", 45, "Revenue Operations Lead"),
                  ("Licensing & permits", "S3", "Issue temporary authorizations by approved manual process", 50, "Licensing Director"),
                  ("Benefit eligibility", "S4", "Use last verified eligibility file; caseworker manual approval", 55, "Benefits Program Manager"),
                  ("Interagency data exchange", "S5", "Encrypted file transfer with call-back verification", 40, "Interagency Liaison")]),
    "immigration": dict(
        label="Immigration & Border Services", icon="🛂",
        news_q=["immigration agency cyberattack", "border systems cyberattack outage"],
        hub=("CISA Known Exploited Vulnerabilities catalog", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
        what=("Immigration and border services rely on passport, visa and case records plus biometric matching. "
              "Tampering or outages can delay legitimate travelers or let wrong decisions through."),
        how=("It detects case-record changes made outside the normal workflow, protects biometric and identity systems, "
             "shows controlled alternative processing at ports of entry, and reconciles every transaction afterwards."),
        safeguards=["Case-record changes outside the workflow are flagged as possible tampering",
                    "Biometric systems rank high in recovery and are checked for isolation readiness",
                    "Alternative processing needs supervisor sign-off and a paper trail",
                    "Post-restoration reconciliation makes sure no case is lost or duplicated"],
        caps=[("Protect passport and immigration records", "Contain"),
              ("Detect unauthorized modifications to case records", "Detect"),
              ("Protect biometric and identity-verification systems", "Contain"),
              ("Maintain controlled alternative processing during outages", "Continue"),
              ("Maintain secure case-processing continuity", "Recover"),
              ("Reconcile transactions after system restoration", "Reconcile")],
        systems=[S("S1", "Immigration Case Records DB", "Case files and decisions", 5, ["IAM", "NET", "VAULT"], 8, 1, 140000),
                 S("S2", "Passport & Document Issuance", "Issues travel documents", 5, ["S1", "IAM", "NET"], 12, 2, 180000),
                 S("S3", "Biometric Matching Service", "Fingerprint and face matching", 5, ["IAM", "NET"], 8, 1, 160000),
                 S("S4", "Border Inspection Terminals", "Primary inspection at ports", 5, ["S1", "S3", "NET"], 4, 1, 300000),
                 S("S5", "Case Adjudication Workflow", "Officer review and decisions", 3, ["S1", "IAM"], 24, 8, 50000),
                 S("S6", "Applicant Self-Service Portal", "Applications and status", 2, ["S1", "NET"], 48, 12, 15000)],
        events=["Case-record modification outside workflow", "Biometric template access anomaly", "Passport data export"],
        records=["Passport & visa records", "Case decision records", "Biometric templates"],
        unit="case and border transactions",
        degraded=[("Border primary inspection", "S4", "Manual document check with offline watch-list; supervisor on duty", 65, "Port Director"),
                  ("Biometric verification", "S3", "Secondary inspection with trained-officer review", 45, "Biometrics Lead"),
                  ("Document issuance", "S2", "Pause issuance except emergencies; two-person approval", 30, "Issuance Manager"),
                  ("Case adjudication", "S5", "Work from locked case snapshots; queue decisions for reconciliation", 50, "Adjudication Chief"),
                  ("Applicant service", "S6", "Call centre and scheduled appointments", 35, "Customer Service Lead")]),
    "defense": dict(
        label="DISA, DoD & Defense Organizations", icon="🎖️",
        news_q=["Department of Defense cyberattack", "military network cyber intrusion"],
        hub=("DoD Cyber Crime Center (DC3)", "https://www.dc3.mil/"),
        what=("Defense organizations run mission applications on networks that adversaries actively target. The aim is "
              "not only to defend but to keep the mission going in authorized degraded mode."),
        how=("It identifies mission-system dependencies, detects lateral movement and compromised accounts, shows which "
             "networks can be isolated, lists authorized degraded-mode procedures, and restores mission applications in priority order."),
        safeguards=["Mission dependencies are mapped so isolation does not cut off the wrong system",
                    "Lateral-movement and privileged-account misuse detection",
                    "Only pre-authorized degraded-mode procedures are listed",
                    "Command-and-control continuity is ranked at the top of recovery"],
        caps=[("Protect mission-critical systems", "Contain"),
              ("Identify mission-system dependencies", "Contain"),
              ("Detect lateral movement and compromised accounts", "Detect"),
              ("Isolate affected networks", "Contain"),
              ("Maintain authorized degraded-mode operations", "Continue"),
              ("Restore mission applications in priority order", "Recover"),
              ("Support secure command-and-control continuity", "Continue")],
        systems=[S("S1", "Mission Command & Control App", "Command and control", 5, ["IAM", "NET"], 2, 1, 900000),
                 S("S2", "Tactical Data Link Gateway", "Operational data sharing", 5, ["IAM", "NET"], 2, 1, 800000),
                 S("S3", "Logistics & Readiness System", "Supply and readiness", 4, ["IAM", "NET", "VAULT"], 12, 4, 250000),
                 S("S4", "Intelligence Data Platform", "Intelligence access", 5, ["IAM", "NET", "VAULT"], 6, 1, 600000),
                 S("S5", "Personnel & Clearance System", "Rosters and clearances", 3, ["IAM"], 24, 8, 60000),
                 S("S6", "Enterprise Email & Collaboration", "Staff communication", 3, ["IAM", "NET"], 12, 4, 40000)],
        events=["Lateral movement toward mission network", "Privileged account misuse", "Unauthorized cross-domain transfer"],
        records=["Mission configuration baselines", "Account & privilege records", "Logistics readiness records"],
        unit="mission transactions",
        degraded=[("Command & control", "S1", "Authorized degraded mode: backup C2 channel, voice and courier, pre-approved authentication", 70, "Operations Chief"),
                  ("Tactical data links", "S2", "Fallback to approved alternate links and manual reporting", 60, "Communications Officer"),
                  ("Logistics & readiness", "S3", "Manual readiness reports and paper requisitions", 50, "Logistics Officer"),
                  ("Intelligence access", "S4", "Air-gapped read-only mirror for priority users", 55, "Intelligence Lead"),
                  ("Personnel & clearances", "S5", "Offline roster with verified badge checks", 40, "Security Manager")]),
    "healthcare": dict(
        label="Hospitals & Healthcare", icon="🏥",
        news_q=["hospital ransomware attack", "health system cyberattack patient care"],
        hub=("Health-ISAC", "https://health-isac.org/"),
        what=("Hospitals must keep treating patients while systems are down. Ransomware can take electronic health "
              "records, laboratory, pharmacy and imaging offline at the same time."),
        how=("It ranks clinical systems by patient-safety impact, shows downtime clinical workflows, protects lab and "
             "pharmacy records with integrity checks, and reconciles patient identities and records after restoration."),
        safeguards=["Medication and lab records get integrity checks so wrong orders are caught",
                    "Downtime clinical workflows are pre-defined and owned by named roles",
                    "Patient-safety systems (EHR, pharmacy, lab) are restored first",
                    "Patient identity reconciliation prevents duplicate or merged charts"],
        caps=[("Protect electronic health records", "Contain"),
              ("Protect laboratory and pharmacy systems", "Detect"),
              ("Maintain patient care during ransomware", "Continue"),
              ("Provide downtime clinical workflows", "Continue"),
              ("Prioritize restoration of critical medical systems", "Recover"),
              ("Maintain patient identity and record reconciliation", "Reconcile")],
        systems=[S("S1", "Electronic Health Record (EHR)", "Patient charts and orders", 5, ["IAM", "NET", "VAULT"], 4, 1, 350000),
                 S("S2", "Laboratory Information System", "Lab orders and results", 5, ["S1", "IAM", "NET"], 6, 1, 150000),
                 S("S3", "Pharmacy & Medication Dispensing", "Medication safety", 5, ["S1", "IAM"], 4, 1, 180000),
                 S("S4", "Medical Imaging (PACS)", "Radiology images", 4, ["S1", "NET"], 12, 4, 100000),
                 S("S5", "Patient Registration & Identity (MPI)", "Patient identity matching", 4, ["IAM", "NET"], 6, 1, 90000),
                 S("S6", "Billing & Claims System", "Revenue cycle", 2, ["S1", "S5"], 72, 24, 40000)],
        events=["Medication-order record alteration", "EHR bulk patient lookup", "Medical-device network scan"],
        records=["Patient medication orders", "Laboratory results", "Patient identity (MPI) links"],
        unit="patient encounters and orders",
        degraded=[("Clinical documentation", "S1", "Downtime paper charts from printed census and last-known medication lists", 60, "Chief Nursing Officer"),
                  ("Laboratory orders & results", "S2", "Paper requisitions; phone critical results", 55, "Lab Director"),
                  ("Medication dispensing", "S3", "Manual double-check and paper MAR; cabinets in override mode", 65, "Pharmacy Director"),
                  ("Imaging", "S4", "Local modality storage; radiologist reads at the workstation", 50, "Radiology Manager"),
                  ("Patient registration", "S5", "Paper registration with wristbands; reconcile identities after restore", 55, "Patient Access Manager")]),
    "banking": dict(
        label="Banks & Financial Institutions", icon="🏦",
        news_q=["bank cyberattack", "financial institution ransomware outage"],
        hub=("FS-ISAC", "https://www.fsisac.com/"),
        what=("Banks must keep payments, balances and settlement correct, not just online. An attack that corrupts "
              "ledgers or hijacks accounts is as harmful as an outage."),
        how=("It detects account-takeover and fraud patterns, protects ledger and payee data with integrity checks, shows "
             "contingency payment channels with limits, and brings services back in controlled stages with full reconciliation."),
        safeguards=["Ledger and transaction integrity checks protect the 'source of truth'",
                    "Account-takeover and payee-change detection",
                    "Stand-in processing with conservative limits and dual authorization",
                    "Staged recovery: ledger first, then settlement, then channels"],
        caps=[("Detect fraudulent transactions", "Detect"),
              ("Detect account takeover", "Detect"),
              ("Protect customer accounts", "Contain"),
              ("Maintain payment and settlement continuity", "Continue"),
              ("Recover banking services in controlled stages", "Recover"),
              ("Preserve transaction integrity", "Reconcile")],
        systems=[S("S1", "Core Banking Ledger", "Balances and postings", 5, ["IAM", "NET", "VAULT"], 2, 0.5, 800000),
                 S("S2", "Payments & Settlement Gateway", "Payments and settlement", 5, ["S1", "IAM", "NET"], 2, 0.5, 700000),
                 S("S3", "Card Authorization & Fraud Engine", "Card approvals and fraud screening", 5, ["S1", "NET"], 2, 0.5, 500000),
                 S("S4", "Online & Mobile Banking", "Customer channels", 4, ["S1", "IAM", "NET"], 4, 1, 300000),
                 S("S5", "ATM & Branch Network", "Cash and branch service", 3, ["S1", "NET"], 8, 4, 120000),
                 S("S6", "Customer Identity & KYC", "Know-your-customer records", 4, ["IAM", "S1"], 12, 4, 90000)],
        events=["Account-takeover pattern", "Fraudulent transaction burst", "Payee-detail change from new device"],
        records=["Account balance ledger", "Transaction records", "Customer contact & payee details"],
        unit="payment transactions",
        degraded=[("Payments & settlement", "S2", "Contingency payment channels with limits and dual authorization", 60, "Payments Operations Head"),
                  ("Card authorization", "S3", "Stand-in processing with conservative limits", 70, "Card Services Head"),
                  ("Account access", "S1", "Read-only balance statements; branch manual transactions with caps", 45, "Retail Operations Head"),
                  ("Digital banking", "S4", "Fallback to phone banking and branches", 40, "Digital Channels Head"),
                  ("Identity & KYC", "S6", "Enhanced manual verification with call-back", 50, "Compliance Officer")]),
    "utilities": dict(
        label="Utilities & Critical Infrastructure", icon="⚡",
        news_q=["power utility cyberattack", "water utility cyberattack control system"],
        hub=("E-ISAC (Electricity ISAC)", "https://www.eisac.com/"),
        what=("Power and water utilities run physical processes through control systems. Safety comes first: the plant "
              "must be operated safely by hand if the digital controls cannot be trusted."),
        how=("It identifies operational-technology dependencies, detects unauthorized control-system changes against "
             "approved baselines, shows safe manual operating procedures, and restores services without compromising safety."),
        safeguards=["Control-system configurations are compared with approved baselines",
                    "Safe manual operating procedures are pre-approved and rehearsed",
                    "IT/OT separation and isolation readiness are tracked per system",
                    "Safety verification gates every restoration step"],
        caps=[("Protect power and water control environments", "Contain"),
              ("Identify operational-technology dependencies", "Contain"),
              ("Detect unauthorized control-system changes", "Detect"),
              ("Maintain safe manual operating procedures", "Continue"),
              ("Coordinate emergency response", "Continue"),
              ("Restore services while preserving safety", "Recover")],
        systems=[S("S1", "SCADA / Control Center (OT)", "Supervisory control", 5, ["NET"], 1, 0.5, 600000),
                 S("S2", "Substation / Plant Controllers (ICS)", "Local process control", 5, ["S1"], 1, 0.5, 500000),
                 S("S3", "Outage Management System", "Outage tracking", 4, ["S1", "IAM", "NET"], 4, 1, 150000),
                 S("S4", "Smart Meter & Billing Data", "Metering and billing", 3, ["IAM", "NET", "VAULT"], 24, 8, 80000),
                 S("S5", "Field Crew Dispatch & Mobile", "Crew coordination", 4, ["IAM", "NET"], 8, 2, 60000),
                 S("S6", "Engineering Config Vault", "Approved control baselines", 4, ["IAM", "VAULT"], 12, 1, 40000)],
        events=["Unauthorized control-system change", "PLC/RTU command outside schedule", "Engineering workstation remote session"],
        records=["Control-system configurations", "Setpoint & alarm thresholds", "Operator change logs"],
        unit="control and customer transactions",
        degraded=[("Grid / plant control", "S1", "Safe manual operating procedures; local control with field crews", 70, "Control Room Supervisor"),
                  ("Substation operations", "S2", "Local manual switching under verified instructions", 65, "Substation Manager"),
                  ("Outage management", "S3", "Paper outage log and radio dispatch", 50, "Distribution Manager"),
                  ("Customer billing", "S4", "Estimated billing; defer disconnections", 30, "Customer Operations Manager"),
                  ("Field crew coordination", "S5", "Radio dispatch and paper work orders", 60, "Field Operations Manager")]),
}

SCENARIOS = {
    "Baseline (no attack)": dict(share=0.0, mix=(0, 0, 0), blurb="Normal operations: shows standing readiness."),
    "Ransomware outbreak": dict(share=0.9, mix=(0.5, 0.3, 0.2), blurb="Systems are encrypted or shut down; many are down."),
    "Compromised privileged account": dict(share=0.6, mix=(0.1, 0.4, 0.5), blurb="Attacker moves laterally; many systems are isolated."),
    "Data tampering (integrity attack)": dict(share=0.5, mix=(0.0, 0.3, 0.7), blurb="Records silently altered; data cannot be trusted."),
    "Supply-chain / vendor compromise": dict(share=0.6, mix=(0.2, 0.5, 0.3), blurb="A trusted vendor link is abused; systems are isolated."),
}

# --------------------------------------------------------------------------
# Field dictionaries and formulas (shown to the user)
# --------------------------------------------------------------------------
INV_FIELDS = [
    ("system_id", "Short code used in dependency lists (e.g. IAM, S1).", "Input"),
    ("system_name", "Human-readable name of the IT/OT system.", "Input"),
    ("mission_function", "The essential mission task the system supports.", "Input"),
    ("criticality", "1-5 rating of how badly the mission suffers if the system is lost (5 = mission cannot continue).", "Input from mission owners"),
    ("depends_on", "Systems that must be running before this one can work (semicolon-separated ids).", "Input from architecture / CMDB"),
    ("rto_h", "Recovery Time Objective, hours: the longest outage the mission can tolerate.", "Input / policy"),
    ("rpo_h", "Recovery Point Objective, hours: the most data (measured in time) the mission can afford to lose.", "Input / policy"),
    ("hourly_impact_usd", "Estimated cost to the mission per hour of full outage.", "Input from finance / operations"),
    ("monitored", "True if security sensors (EDR/SIEM) cover the system.", "Input from security tooling"),
    ("isolation_ready", "True if the system can be quickly network-isolated without breaking others.", "Input from network team / runbooks"),
    ("vuln_severity", "0-100 summary of unpatched weaknesses.", "Input from vulnerability scanner"),
    ("internet_exposure", "0-100 how reachable the system is from untrusted networks.", "Input from attack-surface scan"),
    ("privilege_risk", "0-100 how many powerful or shared accounts can touch the system.", "Input from identity review"),
    ("status", "Healthy, Degraded, Isolated or Down in the current incident.", "Input from operations / scenario"),
    ("backup_age_h", "Hours since the last verified clean backup.", "Input from backup tool"),
    ("est_recovery_h", "Engineers' estimate of hours to restore the system once work starts (0 if healthy).", "Input / scenario"),
]
PLAN_FIELDS = [
    ("exposure_score", "How attractive and reachable the system is to attackers (0-100).", "0.5 x vuln_severity + 0.3 x internet_exposure + 0.2 x privilege_risk"),
    ("dependents", "How many other systems directly or indirectly need this one.", "Count of systems whose dependency chain includes it"),
    ("priority_score", "How urgently the system should be restored (0-100).", "0.45 x (criticality x 20) + 0.25 x min(100, dependents x 25) + 0.30 x 100 x (1 - min(rto_h,72)/72)"),
    ("restore_rank", "Order in which restoration work is started.", "Highest priority among systems whose prerequisites are done"),
    ("team", "Restoration team assigned.", "Earliest free team"),
    ("planned_start_h / planned_end_h", "Hours after detection when restoration starts and ends.", "start = max(team free time, prerequisites finished); end = start + est_recovery_h"),
    ("rto_met", "Whether planned_end_h is within the RTO.", "planned_end_h <= rto_h"),
    ("rpo_met", "Whether the last backup is recent enough.", "backup_age_h <= rpo_h"),
    ("outage_cost_usd", "Estimated mission cost of the outage until restored.", "hourly_impact_usd x planned_end_h x status factor (Down 1.0, Isolated 0.8, Degraded 0.4)"),
]
EVENT_FIELDS = [
    ("event_id", "Unique id of the detection event.", "Input"),
    ("timestamp", "When the activity happened.", "Input"),
    ("system_id", "System on which the activity was seen.", "Input"),
    ("event_type", "Kind of suspicious activity (generic and sector-specific).", "Input"),
    ("account", "User or service account involved (synthetic id).", "Input"),
    ("baseline_value", "Normal level of the measured activity (e.g. records touched per hour).", "Input from behavioural baseline"),
    ("observed_value", "Level actually observed.", "Input"),
    ("std_dev", "Normal variation around the baseline.", "Input from behavioural baseline"),
    ("z_score", "How many standard deviations the observation is from normal.", "(observed_value - baseline_value) / std_dev"),
    ("anomaly_score", "0-100 normalised strangeness (6 standard deviations = 100).", "min(100, 100 x |z_score| / 6)"),
    ("severity", "Band of the anomaly score.", "Critical >= 80; High >= 60; Medium >= 35; else Low"),
    ("status", "Handling status of the event.", "Input"),
    ("detect_delay_min", "Minutes between activity and detection.", "Input"),
    ("contain_delay_min", "Minutes between detection and containment (blank if not yet contained).", "Input"),
]
INTEGRITY_FIELDS = [
    ("record_set", "A group of sensitive records (e.g. payment records) guarded by hash checks.", "Input / sector pack"),
    ("records_checked", "How many records had their fingerprint (hash) compared with the trusted copy.", "Input"),
    ("hash_mismatches", "Records whose fingerprint differs from the trusted copy, i.e. changed without an approved ticket.", "Input"),
    ("mismatch_pct", "Share of records that changed.", "hash_mismatches / records_checked x 100"),
    ("verdict", "Decision band.", "> 0.5% INVESTIGATE; > 0.05% REVIEW; else OK"),
]
DEGRADED_FIELDS = [
    ("function", "Mission function that must carry on.", "Sector pack / input"),
    ("linked_system", "System that normally performs the function.", "Sector pack / input"),
    ("status", "Current status of the linked system.", "From the system inventory"),
    ("degraded_capacity_pct", "Share of normal output achievable using the manual procedure.", "Planning estimate from exercises"),
    ("current_capacity_pct", "Capacity right now.", "Healthy 100; Down/Isolated = degraded capacity; Degraded = average of 100 and degraded capacity"),
    ("manual_procedure", "The approved fallback procedure.", "Sector pack / input"),
    ("owner_role", "Role accountable for running the procedure.", "Sector pack / input"),
]
RECON_FIELDS = [
    ("batch_id", "Time window of work queued during the outage.", "Input"),
    ("window_start", "Start of the window.", "Input"),
    ("queued_count", "Items received while systems were degraded or manual.", "Input"),
    ("processed_count", "Items entered after restoration.", "Input"),
    ("matched_count", "Items whose manual record matches the system record exactly.", "Input"),
    ("exceptions", "Items that do not match or were never processed.", "queued_count - matched_count"),
    ("exception_rate_pct", "Share of queued items that need manual attention.", "exceptions / queued_count x 100"),
    ("amount_queued_usd / amount_variance_usd", "Value queued, and the absolute money difference found.", "Input"),
    ("status", "Decision band.", "< 1% Reconciled; 1-3% Needs review; > 3% Escalate"),
]
FORMULAS = [
    ("Exposure Score", "0.5 x Vulnerability + 0.3 x Internet exposure + 0.2 x Privilege risk",
     "Combines three attacker-relevant measures, each 0-100, weighted by how often they drive real breaches.",
     "Tells the team which systems to harden or isolate first."),
    ("Transitive dependents", "Number of systems that need this one directly or through a chain",
     "If Identity fails, everything that logs in through it fails too.",
     "Foundation systems get higher recovery priority because many others wait on them."),
    ("Recovery Priority Score", "0.45 x (Criticality x 20) + 0.25 x min(100, Dependents x 25) + 0.30 x 100 x (1 - min(RTO,72)/72)",
     "45% mission importance, 25% how many systems wait on it, 30% how short its tolerable outage is.",
     "Produces an objective restore order that can be explained to executives and auditors."),
    ("Restoration schedule", "Start = max(team free, prerequisites finished); End = Start + estimated recovery hours",
     "Greedy list scheduling: always start the highest-priority system whose prerequisites are done, on the earliest-free team.",
     "Shows when each service returns and whether the RTO is met."),
    ("RTO / RPO tests", "RTO met if planned_end_h <= rto_h; RPO met if backup_age_h <= rpo_h",
     "RTO limits downtime; RPO limits data loss.", "Flags systems that will break their promises."),
    ("Outage cost", "hourly_impact x planned_end_h x status factor (Down 1.0, Isolated 0.8, Degraded 0.4)",
     "Approximate cost of waiting.", "Helps justify resources for restoration and manual procedures."),
    ("Anomaly score", "z = (observed - baseline) / std_dev; score = min(100, 100 x |z| / 6)",
     "A z-score measures how unusual an observation is; scaling to 0-100 gives a simple severity.",
     "Separates real attacks from everyday noise."),
    ("MTTD / MTTC", "Mean of detect_delay_min / mean of contain_delay_min",
     "Mean time to detect and mean time to contain.", "Shows whether defenders are faster than attackers."),
    ("Integrity mismatch %", "hash_mismatches / records_checked x 100",
     "A hash is a fingerprint; a changed record gets a different fingerprint.",
     "Catches silent tampering with payments, medication orders, ledgers or configurations."),
    ("Current capacity", "Healthy = 100; Down/Isolated = degraded capacity; Degraded = (100 + degraded capacity) / 2",
     "How much of the mission continues through manual procedures.", "Measures the 'never lose the mission' goal."),
    ("Resilience pillars", "Detect = criticality-weighted monitored share; Contain = criticality-weighted isolation-ready share; "
                           "Continue = criticality-weighted mean current capacity; Recover = criticality-weighted share meeting both RTO and RPO",
     "Four 0-100 scores that mirror Detect, Contain, Continue, Recover.", "Shows which phase is weakest."),
    ("Resilience Index", "0.20 x Detect + 0.20 x Contain + 0.30 x Continue + 0.30 x Recover",
     "Continue and Recover are weighted higher because the philosophy is mission survival.", "One headline number for leadership."),
    ("Reconciliation", "exceptions = queued - matched; exception rate = exceptions / queued x 100",
     "After recovery, manual records must agree with system records.", "Prevents lost, duplicated or wrong transactions."),
]


# --------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------
def parse_deps(value) -> list[str]:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    return [d.strip() for d in str(value).replace(",", ";").split(";") if d.strip()]


def to_bool(v) -> bool:
    return str(v).strip().lower() in ("true", "yes", "y", "1", "1.0")


def severity_band(score: float) -> str:
    return "Critical" if score >= 80 else "High" if score >= 60 else "Medium" if score >= 35 else "Low"


def generate_inventory(pack, scenario, severity, seed) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for s in FOUNDATION + pack["systems"]:
        r = dict(s)
        r["monitored"] = bool(rng.random() < 0.88)
        r["isolation_ready"] = bool(rng.random() < 0.82)
        r["vuln_severity"] = int(np.clip(rng.normal(45, 18), 5, 95))
        r["internet_exposure"] = int(np.clip(rng.normal(40, 22), 5, 95))
        r["privilege_risk"] = int(np.clip(rng.normal(45, 20), 5, 95))
        r["backup_age_h"] = round(float(s["rpo_h"] * rng.uniform(0.3, 1.8)), 2)
        r["status"] = "Healthy"
        r["est_recovery_h"] = 0.0
        rows.append(r)
    df = pd.DataFrame(rows)
    scen = SCENARIOS[scenario]
    if scen["share"] > 0:
        expo = 0.5 * df.vuln_severity + 0.3 * df.internet_exposure + 0.2 * df.privilege_risk
        noisy = expo.values + rng.normal(0, 10, len(df))
        n_aff = int(np.clip(round(scen["share"] * severity / 10 * len(df)), 1, len(df)))
        chosen = list(np.argsort(-noisy)[:n_aff])
        n_down = int(round(scen["mix"][0] * n_aff))
        n_iso = int(round(scen["mix"][1] * n_aff))
        for k, idx in enumerate(chosen):
            status = "Down" if k < n_down else ("Isolated" if k < n_down + n_iso else "Degraded")
            factor = {"Down": 1.0, "Isolated": 0.8, "Degraded": 0.5}[status]
            df.loc[idx, "status"] = status
            df.loc[idx, "est_recovery_h"] = round(float(df.loc[idx, "rto_h"]) * rng.uniform(0.5, 1.5) * (1 + 0.06 * severity) * factor, 1)
            if scenario.startswith("Data tampering"):
                df.loc[idx, "backup_age_h"] = round(float(df.loc[idx, "backup_age_h"]) * 1.5, 2)
    return df


def compute_plan(inv: pd.DataFrame, teams: int) -> pd.DataFrame:
    df = inv.copy().reset_index(drop=True)
    df["exposure_score"] = (0.5 * df.vuln_severity + 0.3 * df.internet_exposure + 0.2 * df.privilege_risk).round(1)
    ids = set(df.system_id)
    deps = {r.system_id: [d for d in parse_deps(r.depends_on) if d in ids and d != r.system_id] for r in df.itertuples()}
    memo: dict[str, set] = {}

    def trans(x, seen=()):
        if x in memo:
            return memo[x]
        out: set = set()
        for d in deps[x]:
            if d in seen:
                continue
            out.add(d)
            out |= trans(d, seen + (x,))
        memo[x] = out
        return out

    dependents = {k: 0 for k in ids}
    for k in ids:
        for d in trans(k):
            dependents[d] += 1
    df["dependents"] = df.system_id.map(dependents)
    df["priority_score"] = (0.45 * df.criticality * 20
                            + 0.25 * np.minimum(100, df.dependents * 25)
                            + 0.30 * 100 * (1 - np.minimum(df.rto_h, 72) / 72)).round(1)

    prio = dict(zip(df.system_id, df.priority_score))
    hrs = dict(zip(df.system_id, df.est_recovery_h))
    aff_ids = set(df.loc[df.status != "Healthy", "system_id"])
    need = {s: [d for d in deps[s] if d in aff_ids] for s in aff_ids}
    done: dict[str, float] = {}
    team_free = [0.0] * max(1, int(teams))
    remaining = set(aff_ids)
    sched = {}
    rank = 1
    while remaining:
        ready = [s for s in remaining if all(d in done for d in need[s])] or list(remaining)
        s = max(ready, key=lambda x: (prio[x], x))
        dep_end = max([done[d] for d in need[s] if d in done], default=0.0)
        t = int(np.argmin(team_free))
        start = max(team_free[t], dep_end)
        end = start + float(hrs[s])
        team_free[t] = end
        done[s] = end
        sched[s] = (rank, t + 1, round(start, 1), round(end, 1))
        rank += 1
        remaining.discard(s)

    df["restore_rank"] = pd.array([sched[s][0] if s in sched else pd.NA for s in df.system_id], dtype="Int64")
    df["team"] = pd.array([sched[s][1] if s in sched else pd.NA for s in df.system_id], dtype="Int64")
    df["planned_start_h"] = [sched[s][2] if s in sched else 0.0 for s in df.system_id]
    df["planned_end_h"] = [sched[s][3] if s in sched else 0.0 for s in df.system_id]
    df["rto_met"] = np.where(df.status == "Healthy", True, df.planned_end_h <= df.rto_h)
    df["rpo_met"] = df.backup_age_h <= df.rpo_h
    df["outage_cost_usd"] = (df.hourly_impact_usd * df.planned_end_h * df.status.map(IMPACT_FACTOR)).round(0)
    return df


def build_degraded(proc_rows, plan: pd.DataFrame) -> pd.DataFrame:
    status = dict(zip(plan.system_id, plan.status))
    names = dict(zip(plan.system_id, plan.system_name))
    crit = dict(zip(plan.system_id, plan.criticality))
    rows = []
    for fn, sid, proc, cap, owner in proc_rows:
        stt = status.get(sid, "Healthy")
        cur = 100.0 if stt == "Healthy" else (float(cap) if stt in ("Down", "Isolated") else round((100 + float(cap)) / 2, 1))
        rows.append(dict(function=fn, linked_system=sid, linked_system_name=names.get(sid, sid), status=stt,
                         criticality=crit.get(sid, 3), degraded_capacity_pct=cap, current_capacity_pct=cur,
                         manual_procedure=proc, owner_role=owner))
    return pd.DataFrame(rows)


def score_events(ev: pd.DataFrame) -> pd.DataFrame:
    ev = ev.copy()
    ev["z_score"] = ((ev.observed_value - ev.baseline_value) / ev.std_dev.replace(0, np.nan)).round(2).fillna(0)
    ev["anomaly_score"] = np.minimum(100, 100 * ev.z_score.abs() / 6).round(1)
    ev["severity"] = ev.anomaly_score.map(severity_band)
    return ev


def generate_events(pack, plan, scenario, severity, seed, n) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 1)
    types = GENERIC_EVENTS + pack["events"]
    sys_ids = list(plan.system_id)
    affected = list(plan.loc[plan.status != "Healthy", "system_id"]) or sys_ids
    attack = scenario != "Baseline (no attack)"
    n_attack = int(round(n * 0.35 * severity / 10)) if attack else 0
    rows = []
    for i in range(n):
        is_att = i < n_attack
        base = float(rng.uniform(20, 200))
        std = base * float(rng.uniform(0.08, 0.2))
        if is_att:
            obs = base + std * float(rng.uniform(4, 9)) * float(rng.choice([1, 1, 1, -1]))
            ts = DEMO_BASE_TIME - dt.timedelta(minutes=float(rng.uniform(5, 12 * 60)))
            et = str(rng.choice(pack["events"] + GENERIC_EVENTS[:4]))
            sid = str(rng.choice(affected))
            dd = int(rng.integers(2, 90))
        else:
            obs = base + std * float(rng.normal(0, 1.1))
            ts = DEMO_BASE_TIME - dt.timedelta(minutes=float(rng.uniform(5, 72 * 60)))
            et = str(rng.choice(types))
            sid = str(rng.choice(sys_ids))
            dd = int(rng.integers(1, 15))
        acct = f"svc-{rng.integers(100, 999)}" if rng.random() < 0.3 else f"u-{rng.integers(1000, 9999)}"
        rows.append(dict(event_id=f"EV-{1000 + i}", timestamp=ts.replace(microsecond=0), system_id=sid, event_type=et,
                         account=acct, baseline_value=round(base, 1), observed_value=round(obs, 1),
                         std_dev=round(std, 2), detect_delay_min=dd))
    ev = score_events(pd.DataFrame(rows))
    status, contain = [], []
    for s in ev.anomaly_score:
        if s >= 60:
            st_ = str(rng.choice(["Contained", "Open"], p=[0.55, 0.45]))
        elif s >= 35:
            st_ = str(rng.choice(["Triaged", "Open"], p=[0.7, 0.3]))
        else:
            st_ = "Closed - benign"
        status.append(st_)
        contain.append(int(rng.integers(5, 240)) if st_ == "Contained" else np.nan)
    ev["status"] = status
    ev["contain_delay_min"] = contain
    cols = ["event_id", "timestamp", "system_id", "event_type", "account", "baseline_value", "observed_value",
            "std_dev", "z_score", "anomaly_score", "severity", "status", "detect_delay_min", "contain_delay_min"]
    return ev.sort_values("timestamp").reset_index(drop=True)[cols]


def finish_integrity(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["mismatch_pct"] = (df.hash_mismatches / df.records_checked.replace(0, np.nan) * 100).round(3).fillna(0)
    df["verdict"] = np.where(df.mismatch_pct > 0.5, "INVESTIGATE", np.where(df.mismatch_pct > 0.05, "REVIEW", "OK"))
    return df


def generate_integrity(pack, scenario, severity, seed) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 2)
    tamper = scenario.startswith("Data tampering") or scenario.startswith("Compromised")
    rows = []
    for rs in pack["records"]:
        checked = int(rng.integers(50_000, 5_000_000))
        mism = int(rng.poisson(3))
        if tamper:
            mism += int(checked * rng.uniform(0.002, 0.03) * severity / 10)
        rows.append(dict(record_set=rs, records_checked=checked, hash_mismatches=mism,
                         last_verified=(DEMO_BASE_TIME - dt.timedelta(minutes=int(rng.integers(5, 120)))).strftime("%Y-%m-%d %H:%M")))
    return finish_integrity(pd.DataFrame(rows))


def finish_recon(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["exceptions"] = df.queued_count - df.matched_count
    df["exception_rate_pct"] = (df.exceptions / df.queued_count.replace(0, np.nan) * 100).round(2).fillna(0)
    df["status"] = np.where(df.exception_rate_pct > 3, "Escalate", np.where(df.exception_rate_pct >= 1, "Needs review", "Reconciled"))
    return df


def generate_recon(pack, scenario, severity, seed) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 3)
    attack = scenario != "Baseline (no attack)"
    rows = []
    for i in range(8):
        queued = int(rng.integers(500, 5000) * (1.0 if attack else 0.3))
        proc = int(queued * (rng.uniform(0.9, 1.0) if attack else 1.0))
        bad = rng.uniform(0.005, 0.02) * (1 + severity / 5) if attack else rng.uniform(0.0, 0.004)
        matched = max(0, min(proc, int(queued * (1 - bad))))
        amt = float(queued * rng.uniform(80, 900))
        var = float((queued - matched) * rng.uniform(40, 600))
        rows.append(dict(batch_id=f"B{i + 1:02d}", window_start=(DEMO_BASE_TIME + dt.timedelta(hours=3 * i)).strftime("%Y-%m-%d %H:%M"),
                         queued_count=queued, processed_count=proc, matched_count=matched,
                         amount_queued_usd=round(amt, 0), amount_variance_usd=round(var, 0)))
    return finish_recon(pd.DataFrame(rows))


def pillars(plan: pd.DataFrame, degraded: pd.DataFrame) -> dict:
    w = plan.criticality.astype(float)
    detect = 100 * (w * plan.monitored.astype(int)).sum() / w.sum()
    contain = 100 * (w * plan.isolation_ready.astype(int)).sum() / w.sum()
    if len(degraded):
        wc = degraded.criticality.astype(float)
        cont = float((wc * degraded.current_capacity_pct).sum() / wc.sum())
    else:
        cont = 0.0
    ok = (plan.rto_met.astype(bool) & plan.rpo_met.astype(bool)).astype(int)
    recover = 100 * (w * ok).sum() / w.sum()
    idx = 0.2 * detect + 0.2 * contain + 0.3 * cont + 0.3 * recover
    return {"detect": round(detect, 1), "contain": round(contain, 1), "continue": round(cont, 1),
            "recover": round(recover, 1), "index": round(idx, 1)}


def nz(x) -> float:
    return float(x) if pd.notna(x) else 0.0


def kpis(plan, events, integrity, recon) -> dict:
    aff = plan.status != "Healthy"
    return dict(
        systems=len(plan), affected=int(aff.sum()), rto_at_risk=int((aff & ~plan.rto_met.astype(bool)).sum()),
        rpo_breaches=int((~plan.rpo_met.astype(bool)).sum()),
        critical_events=int((events.severity == "Critical").sum()), mttd=round(nz(events.detect_delay_min.mean()), 1),
        mttc=round(nz(events.contain_delay_min.mean()), 1), outage_cost=float(plan.outage_cost_usd.sum()),
        integrity_alerts=int((integrity.verdict != "OK").sum()),
        recon_rate=round(100 * nz(recon.matched_count.sum() / max(1, recon.queued_count.sum())), 2))


# --------------------------------------------------------------------------
# Optional production mode: user-supplied CSV files
# --------------------------------------------------------------------------
SYS_REQUIRED = ["system_id", "system_name", "mission_function", "criticality", "depends_on", "rto_h", "rpo_h",
                "hourly_impact_usd", "monitored", "isolation_ready", "vuln_severity", "internet_exposure",
                "privilege_risk", "status", "backup_age_h", "est_recovery_h"]
EV_REQUIRED = ["event_id", "timestamp", "system_id", "event_type", "account", "baseline_value", "observed_value",
               "std_dev", "status", "detect_delay_min", "contain_delay_min"]
INT_REQUIRED = ["record_set", "records_checked", "hash_mismatches"]
REC_REQUIRED = ["batch_id", "window_start", "queued_count", "processed_count", "matched_count",
                "amount_queued_usd", "amount_variance_usd"]
DEG_REQUIRED = ["function", "linked_system", "manual_procedure", "degraded_capacity_pct", "owner_role"]


def read_upload(f, required, label):
    if f is None:
        return None
    try:
        df = pd.read_csv(f)
    except Exception as exc:  # noqa: BLE001
        st.sidebar.error(f"{label}: could not read file ({exc})")
        return None
    missing = [c for c in required if c not in df.columns]
    if missing:
        st.sidebar.error(f"{label}: missing columns {missing}")
        return None
    return df


def assemble(pack, scenario, severity, seed, teams, n_events, uploads=None) -> dict:
    uploads = uploads or {}
    inv = uploads.get("systems")
    if inv is not None:
        inv = inv.copy()
        for c in ("monitored", "isolation_ready"):
            inv[c] = inv[c].map(to_bool)
        inv["status"] = inv["status"].where(inv["status"].isin(STATUS_COLORS), "Healthy")
        src = "User-uploaded CSV"
    else:
        inv = generate_inventory(pack, scenario, severity, seed)
        src = "Synthetic"
    plan = compute_plan(inv, teams)
    ev = uploads.get("events")
    if ev is not None:
        ev = score_events(ev)
    else:
        ev = generate_events(pack, plan, scenario, severity, seed, n_events)
    integ = uploads.get("integrity")
    integ = finish_integrity(integ) if integ is not None else generate_integrity(pack, scenario, severity, seed)
    rec = uploads.get("recon")
    rec = finish_recon(rec) if rec is not None else generate_recon(pack, scenario, severity, seed)
    deg = uploads.get("degraded")
    proc_rows = (list(deg[DEG_REQUIRED].itertuples(index=False, name=None)) if deg is not None else pack["degraded"])
    if deg is not None:
        proc_rows = [(r[0], r[1], r[2], r[3], r[4]) for r in
                     deg[["function", "linked_system", "manual_procedure", "degraded_capacity_pct", "owner_role"]].itertuples(index=False, name=None)]
    degraded = build_degraded(proc_rows, plan)
    pill = pillars(plan, degraded)
    return dict(inv=inv, plan=plan, events=ev, integrity=integ, recon=rec, degraded=degraded,
                pill=pill, kp=kpis(plan, ev, integ, rec), source=src)


# --------------------------------------------------------------------------
# Charts and diagrams
# --------------------------------------------------------------------------
def gauge(value, title):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value, title={"text": title},
        gauge={"axis": {"range": [0, 100]}, "bar": {"color": BLUE},
               "steps": [{"range": [0, 50], "color": "#f4c7c3"}, {"range": [50, 75], "color": "#fde9b0"},
                         {"range": [75, 100], "color": "#c8e6c9"}]}))
    fig.update_layout(height=280)
    return fig


def pillar_chart(p):
    names = ["Detect", "Contain", "Continue", "Recover"]
    vals = [p["detect"], p["contain"], p["continue"], p["recover"]]
    fig = px.bar(x=names, y=vals, color=names, color_discrete_map=MODULE_COLORS, text=[f"{v:.0f}" for v in vals],
                 labels={"x": "", "y": "Score (0-100)"}, title="Resilience pillars (0-100)")
    fig.update_layout(showlegend=False, yaxis_range=[0, 105], height=320)
    return fig


def lifecycle_dot(pack):
    lines = ['digraph L {', 'rankdir=LR; bgcolor="transparent";',
             'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, fontcolor=white, margin="0.18,0.12"];']
    for m in MODULES:
        cap = next((c for c, mm in pack["caps"] if mm == m), "See use-case guide")
        label = m.upper() + "\\n" + textwrap.fill(cap, 26).replace("\n", "\\n")
        lines.append(f'{m} [label="{label}", fillcolor="{MODULE_COLORS[m]}"];')
    lines.append("Detect -> Contain -> Continue -> Recover -> Reconcile;")
    lines.append('Reconcile -> Detect [label="lessons learned", style=dashed, fontname="Helvetica"];')
    lines.append("}")
    return "\n".join(lines)


def architecture_dot():
    return """digraph A {
rankdir=LR; bgcolor="transparent";
node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, fillcolor="#e3f2fd", color="#0B3D91"];
subgraph cluster_in { label="1. Data sources (synthetic now, real later)"; fontname="Helvetica"; color="#0B3D91";
  SIEM [label="SIEM / EDR\\nalerts"]; CMDB [label="CMDB / asset\\ninventory"]; BKP [label="Backup tool\\nstatus"]; IAMS [label="Identity\\nlogs"]; OPS [label="Ops & finance\\ninputs"]; }
ENGINE [label="2. Common engine\\nscoring | dependency map |\\nprioritisation | scheduling |\\nreconciliation", fillcolor="#0B3D91", fontcolor=white];
PACK [label="3. Use-case pack\\nsector systems, events,\\nprocedures, safeguards", fillcolor="#bbdefb"];
OUT [label="4. Outputs\\ndashboards | PDF | Word |\\nText | CSV", fillcolor="#c8e6c9"];
SIEM -> ENGINE; CMDB -> ENGINE; BKP -> ENGINE; IAMS -> ENGINE; OPS -> ENGINE;
ENGINE -> PACK -> OUT;
}"""


def dependency_dot(plan):
    ids = set(plan.system_id)
    lines = ['digraph D { rankdir=LR; bgcolor="transparent";',
             'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.08"];']
    for r in plan.itertuples():
        col = STATUS_COLORS.get(r.status, "#999999")
        fc = "black" if r.status == "Degraded" else "white"
        name = textwrap.fill(r.system_name.replace('"', ""), 22).replace("\n", "\\n")
        lines.append(f'{r.system_id} [label="{name}\\n[{r.status}]", fillcolor="{col}", fontcolor="{fc}"];')
    for r in plan.itertuples():
        for d in parse_deps(r.depends_on):
            if d in ids:
                lines.append(f"{d} -> {r.system_id};")
    lines.append("}")
    return "\n".join(lines)


def exposure_chart(plan):
    d = plan.copy()
    long = pd.DataFrame({
        "system": list(d.system_name) * 3,
        "component": ["Vulnerability (x0.5)"] * len(d) + ["Internet exposure (x0.3)"] * len(d) + ["Privilege risk (x0.2)"] * len(d),
        "points": list(0.5 * d.vuln_severity) + list(0.3 * d.internet_exposure) + list(0.2 * d.privilege_risk)})
    fig = px.bar(long, y="system", x="points", color="component", orientation="h", title="Exposure score = sum of weighted components")
    fig.update_layout(height=420, yaxis={"categoryorder": "total ascending"}, xaxis_title="Exposure points (max 100)")
    return fig


def events_scatter(ev):
    fig = px.scatter(ev, x="timestamp", y="anomaly_score", color="severity", color_discrete_map=SEV_COLORS,
                     hover_data=["event_type", "system_id", "account", "status"],
                     category_orders={"severity": ["Low", "Medium", "High", "Critical"]}, title="Detection events over time")
    fig.add_hline(y=60, line_dash="dash", annotation_text="High (60)")
    fig.add_hline(y=80, line_dash="dash", annotation_text="Critical (80)")
    fig.update_layout(height=380)
    return fig


def severity_chart(ev):
    c = ev.severity.value_counts().reindex(["Low", "Medium", "High", "Critical"]).fillna(0).reset_index()
    c.columns = ["severity", "events"]
    fig = px.bar(c, x="severity", y="events", color="severity", color_discrete_map=SEV_COLORS, title="Events by severity")
    fig.update_layout(showlegend=False, height=320)
    return fig


def integrity_chart(integ):
    fig = px.bar(integ, x="record_set", y="mismatch_pct", color="verdict",
                 color_discrete_map={"OK": "#2e7d32", "REVIEW": "#f9a825", "INVESTIGATE": "#c62828"},
                 title="Record-integrity mismatch % (hash check)")
    fig.add_hline(y=0.5, line_dash="dash", annotation_text="Investigate (0.5%)")
    fig.add_hline(y=0.05, line_dash="dot", annotation_text="Review (0.05%)")
    fig.update_layout(height=340, xaxis_title="")
    return fig


def capacity_chart(deg):
    d = deg.melt(id_vars="function", value_vars=["degraded_capacity_pct", "current_capacity_pct"],
                 var_name="measure", value_name="pct")
    d["measure"] = d.measure.map({"degraded_capacity_pct": "Capacity with manual procedure",
                                  "current_capacity_pct": "Capacity right now"})
    fig = px.bar(d, x="function", y="pct", color="measure", barmode="group", title="Mission continuity: capacity by function (%)")
    fig.add_hline(y=100, line_dash="dot", annotation_text="Normal (100%)")
    fig.update_layout(height=380, yaxis_range=[0, 110], xaxis_title="")
    return fig


def priority_chart(plan):
    d = plan[plan.status != "Healthy"].sort_values("priority_score")
    if d.empty:
        d = plan.sort_values("priority_score").tail(8)
    fig = px.bar(d, x="priority_score", y="system_name", color="status", color_discrete_map=STATUS_COLORS,
                 orientation="h", title="Recovery priority score (higher = restore sooner)")
    fig.update_layout(height=380, yaxis_title="", xaxis_range=[0, 100])
    return fig


def gantt_chart(plan):
    d = plan[plan.status != "Healthy"].sort_values("restore_rank")
    fig = go.Figure()
    fig.add_trace(go.Bar(y=d.system_name, x=d.planned_end_h - d.planned_start_h, base=d.planned_start_h, orientation="h",
                         marker_color=[STATUS_COLORS[s] for s in d.status], name="Restoration window",
                         customdata=np.stack([d.team.astype(str), d.restore_rank.astype(str)], axis=-1),
                         hovertemplate="%{y}<br>Team %{customdata[0]}, rank %{customdata[1]}<br>start %{base} h<extra></extra>"))
    fig.add_trace(go.Scatter(y=d.system_name, x=d.rto_h, mode="markers", name="RTO deadline",
                             marker=dict(symbol="diamond", size=12, color="black")))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(height=420, title="Restoration schedule (hours after detection)", xaxis_title="Hours after detection")
    return fig


def cost_chart(plan):
    d = plan[plan.outage_cost_usd > 0].sort_values("outage_cost_usd")
    fig = px.bar(d, x="outage_cost_usd", y="system_name", color="status", color_discrete_map=STATUS_COLORS,
                 orientation="h", title="Estimated outage cost until restored (USD)")
    fig.update_layout(height=380, yaxis_title="")
    return fig


def recon_charts(rec):
    d = rec.melt(id_vars="batch_id", value_vars=["queued_count", "processed_count", "matched_count"],
                 var_name="measure", value_name="items")
    f1 = px.bar(d, x="batch_id", y="items", color="measure", barmode="group", title="Work queued vs processed vs matched")
    f1.update_layout(height=340)
    f2 = px.line(rec, x="batch_id", y="exception_rate_pct", markers=True, title="Exception rate % by batch")
    f2.add_hline(y=1, line_dash="dot", annotation_text="Review (1%)")
    f2.add_hline(y=3, line_dash="dash", annotation_text="Escalate (3%)")
    f2.update_layout(height=320)
    return f1, f2


# --------------------------------------------------------------------------
# Reports: one block model, four renderers (PDF, Word, Text, CSV)
# --------------------------------------------------------------------------
def pdf_safe(s) -> str:
    s = str(s)
    for a, b in {"\u2192": "->", "\u2265": ">=", "\u2264": "<=", "\u03c3": "sigma", "\u03a3": "Sum",
                 "\u2212": "-", "\u2013": "-", "\u2014": "-", "\u2019": "'", "\u201c": '"', "\u201d": '"'}.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


def fmt(v) -> str:
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return "-"
    if isinstance(v, (bool, np.bool_)):
        return "Yes" if v else "No"
    if isinstance(v, (float, np.floating)):
        return f"{v:,.2f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:,.0f}"
    if isinstance(v, (int, np.integer)):
        return f"{v:,}"
    return str(v)


def table_block(df: pd.DataFrame, cols: dict, caption: str):
    d = df[list(cols)].copy()
    return ("table", caption, list(cols.values()), [[fmt(v) for v in row] for row in d.itertuples(index=False, name=None)])


def png_pillars(p) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 3))
    names = ["Detect", "Contain", "Continue", "Recover", "Resilience Index"]
    vals = [p["detect"], p["contain"], p["continue"], p["recover"], p["index"]]
    ax.bar(names, vals, color=["#1565c0", "#6a1b9a", "#ef6c00", "#2e7d32", BLUE])
    ax.set_ylim(0, 105)
    ax.set_ylabel("Score (0-100)")
    ax.set_title("Resilience pillars")
    for i, v in enumerate(vals):
        ax.text(i, v + 2, f"{v:.0f}", ha="center")
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    return buf.getvalue()


def png_priority(plan) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = plan[plan.status != "Healthy"].sort_values("priority_score")
    if d.empty:
        d = plan.sort_values("priority_score").tail(8)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.barh(d.system_name, d.priority_score, color=[STATUS_COLORS[s] for s in d.status])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Recovery priority score (higher = restore sooner)")
    ax.set_title("Recovery priority")
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    return buf.getvalue()


def news_links(pack):
    links = [(f"Latest news search: {q}", "https://news.google.com/search?q=" + urllib.parse.quote_plus(q)) for q in pack["news_q"]]
    links.append(("CISA cybersecurity advisories", "https://www.cisa.gov/news-events/cybersecurity-advisories"))
    links.append(pack["hub"])
    return links


def worked_examples(d, pack) -> list[str]:
    plan, ev, integ, rec = d["plan"], d["events"], d["integrity"], d["recon"]
    out = []
    r = plan.sort_values("priority_score", ascending=False).iloc[0]
    out.append(f"Exposure score for '{r.system_name}': 0.5 x {r.vuln_severity} + 0.3 x {r.internet_exposure} + 0.2 x {r.privilege_risk} = {r.exposure_score}")
    out.append(f"Priority score for '{r.system_name}': 0.45 x ({r.criticality} x 20) + 0.25 x min(100, {r.dependents} x 25) + "
               f"0.30 x 100 x (1 - min({r.rto_h},72)/72) = {r.priority_score}")
    e = ev.sort_values("anomaly_score", ascending=False).iloc[0]
    out.append(f"Anomaly for event {e.event_id} ({e.event_type}): z = ({e.observed_value} - {e.baseline_value}) / {e.std_dev} = {e.z_score}; "
               f"score = min(100, 100 x {abs(e.z_score)} / 6) = {e.anomaly_score} -> {e.severity}")
    i = integ.sort_values("mismatch_pct", ascending=False).iloc[0]
    out.append(f"Integrity for '{i.record_set}': {int(i.hash_mismatches):,} / {int(i.records_checked):,} x 100 = {i.mismatch_pct}% -> {i.verdict}")
    b = rec.sort_values("exception_rate_pct", ascending=False).iloc[0]
    out.append(f"Reconciliation for batch {b.batch_id}: exceptions = {int(b.queued_count):,} - {int(b.matched_count):,} = {int(b.exceptions):,}; "
               f"rate = {b.exception_rate_pct}% -> {b.status}")
    p = d["pill"]
    out.append(f"Resilience Index: 0.20 x {p['detect']} + 0.20 x {p['contain']} + 0.30 x {p['continue']} + 0.30 x {p['recover']} = {p['index']}")
    return out


def build_blocks(ctx) -> list:
    pack, d = ctx["pack"], ctx["data"]
    plan, ev, integ, rec, deg, pill, kp = d["plan"], d["events"], d["integrity"], d["recon"], d["degraded"], d["pill"], d["kp"]
    blocks = [("title", f"{pack['label']}: Cyber Resilience & Mission Recovery Report"),
              ("kv", [("Use case", pack["label"]), ("Data source", d["source"]), ("Scenario", ctx["scenario"]),
                      ("Attack severity (1-10)", ctx["severity"]), ("Parallel restoration teams", ctx["teams"]),
                      ("Random seed", ctx["seed"]), ("Generated", dt.datetime.now().strftime("%Y-%m-%d %H:%M"))]),
              ("h2", "1. Executive summary"),
              ("p", f"Scenario '{ctx['scenario']}' at severity {ctx['severity']}/10 impairs {kp['affected']} of {kp['systems']} systems. "
                    f"The Resilience Index is {pill['index']}/100. {kp['rto_at_risk']} impaired systems are projected to miss their RTO and "
                    f"{kp['rpo_breaches']} systems have backups older than their RPO. Estimated outage cost until restoration is "
                    f"${kp['outage_cost']:,.0f}. {kp['critical_events']} critical detection events were recorded; mean time to detect is "
                    f"{kp['mttd']} min and mean time to contain is {kp['mttc']} min. Records reconcile at {kp['recon_rate']}%. "
                    f"{pack['label']} mission statement: {PHILOSOPHY}"),
              ("h2", "2. Resilience pillars"),
              ("image", png_pillars(pill), 6.4, 6.4 * 3 / 8),
              table_block(pd.DataFrame([{"Pillar": "Detect", "Score": pill["detect"], "Meaning": "Criticality-weighted monitoring coverage"},
                                        {"Pillar": "Contain", "Score": pill["contain"], "Meaning": "Criticality-weighted isolation readiness"},
                                        {"Pillar": "Continue", "Score": pill["continue"], "Meaning": "Mission capacity kept via manual procedures"},
                                        {"Pillar": "Recover", "Score": pill["recover"], "Meaning": "Systems meeting both RTO and RPO"},
                                        {"Pillar": "Resilience Index", "Score": pill["index"], "Meaning": "0.2 Detect + 0.2 Contain + 0.3 Continue + 0.3 Recover"}]),
                          {"Pillar": "Pillar", "Score": "Score", "Meaning": "Meaning"}, "Pillar scores"),
              ("h2", "3. Recovery priority plan"),
              ("image", png_priority(plan), 6.4, 6.4 * 3.6 / 8)]
    aff = plan[plan.status != "Healthy"].sort_values("restore_rank")
    if aff.empty:
        blocks.append(("p", "No systems are impaired in this scenario, so no restoration schedule is required."))
    else:
        blocks.append(table_block(aff, {"restore_rank": "Rank", "system_name": "System", "status": "Status", "priority_score": "Priority",
                                        "team": "Team", "planned_start_h": "Start h", "planned_end_h": "End h", "rto_h": "RTO h",
                                        "rto_met": "RTO met", "outage_cost_usd": "Cost USD"}, "Restoration order"))
    blocks += [("h2", "4. Mission continuity (degraded mode)"),
               table_block(deg, {"function": "Function", "status": "Status", "degraded_capacity_pct": "Manual cap %",
                                 "current_capacity_pct": "Now %", "manual_procedure": "Approved procedure", "owner_role": "Owner"},
                           "Degraded-mode operations"),
               ("h2", "5. Detection highlights"),
               table_block(ev.sort_values("anomaly_score", ascending=False).head(10),
                           {"event_id": "Event", "event_type": "Type", "system_id": "System", "anomaly_score": "Anomaly",
                            "severity": "Severity", "status": "Status"}, "Top 10 events by anomaly score"),
               ("h2", "6. Record integrity"),
               table_block(integ, {"record_set": "Record set", "records_checked": "Checked", "hash_mismatches": "Mismatches",
                                   "mismatch_pct": "Mismatch %", "verdict": "Verdict"}, "Hash-check results"),
               ("h2", "7. Reconciliation after restoration"),
               table_block(rec, {"batch_id": "Batch", "queued_count": "Queued", "matched_count": "Matched", "exceptions": "Exceptions",
                                 "exception_rate_pct": "Exc. %", "amount_variance_usd": "Variance USD", "status": "Status"},
                           f"Reconciliation of {pack['unit']}"),
               ("h2", "8. Safeguards provided"),
               ("bullets", pack["safeguards"]),
               ("h2", "9. Formulas used"),
               ("bullets", [f"{n}: {f}" for n, f, _, _ in FORMULAS]),
               ("h2", "10. Worked examples from this run"),
               ("bullets", worked_examples(d, pack)),
               ("h2", "11. News and reference links"),
               ("bullets", [f"{t}: {u}" for t, u in news_links(pack)]),
               ("p", DISCLAIMER)]
    return blocks


def render_txt(ctx) -> bytes:
    pack = ctx["pack"]
    lines = ["=" * 78, APP_NAME + " - " + APP_SUBTITLE, DEVELOPER, TAGLINE, "=" * 78]
    for b in build_blocks(ctx):
        k = b[0]
        if k == "title":
            lines += ["", b[1].upper(), "-" * len(b[1])]
        elif k == "kv":
            lines += [f"{a:<30}: {v}" for a, v in b[1]]
        elif k == "h2":
            lines += ["", b[1], "-" * len(b[1])]
        elif k == "p":
            lines += textwrap.wrap(b[1], 90) + [""]
        elif k == "bullets":
            for t in b[1]:
                lines += textwrap.wrap(f"- {t}", 90, subsequent_indent="  ")
        elif k == "table":
            lines.append(b[1] + ":")
            lines.append(pd.DataFrame(b[3], columns=b[2]).to_string(index=False))
            lines.append("")
    lines += ["", "=" * 78, f"{APP_NAME} | {pack['label']} | SYNTHETIC/DEMO DATA UNLESS STATED OTHERWISE", "=" * 78]
    return "\n".join(lines).encode("utf-8")


def render_csv(ctx, which: str) -> bytes:
    d = ctx["data"]
    tables = {"Recovery plan": d["plan"], "System inventory": d["inv"], "Detection events": d["events"],
              "Record integrity": d["integrity"], "Degraded-mode operations": d["degraded"], "Reconciliation": d["recon"]}
    head = [f"# {APP_NAME} - {APP_SUBTITLE}", f"# {DEVELOPER}", f"# Use case: {ctx['pack']['label']}",
            f"# Dataset: {which}", f"# Data source: {d['source']}", f"# Scenario: {ctx['scenario']} (severity {ctx['severity']}/10)",
            f"# Generated: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "# Read with: pandas.read_csv(path, comment='#')", "# " + DISCLAIMER]
    return ("\n".join(head) + "\n" + tables[which].to_csv(index=False)).encode("utf-8")


def render_pdf(ctx) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    blue = colors.HexColor(BLUE)
    pack = ctx["pack"]
    gen = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    ss = getSampleStyleSheet()
    h_title = ParagraphStyle("t", parent=ss["Title"], textColor=blue, fontSize=17, leading=21, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=blue, fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=ss["BodyText"], fontSize=6.8, leading=8.2)
    cellh = ParagraphStyle("ch", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    cap = ParagraphStyle("cap", parent=ss["BodyText"], fontSize=8, textColor=colors.grey, spaceBefore=4)
    avail = letter[0] - 1.4 * inch

    def P(txt, style):
        return Paragraph(xml_escape(pdf_safe(txt)), style)

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(blue)
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(0.7 * inch, letter[1] - 0.55 * inch, APP_NAME)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(0.7 * inch, letter[1] - 0.74 * inch, pdf_safe(DEVELOPER))
        canvas.setStrokeColor(blue)
        canvas.setLineWidth(1.2)
        canvas.line(0.7 * inch, letter[1] - 0.84 * inch, letter[0] - 0.7 * inch, letter[1] - 0.84 * inch)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(0.7 * inch, 0.48 * inch, pdf_safe(f"{pack['label']} | Generated {gen} | Synthetic/demo data unless stated otherwise"))
        canvas.drawRightString(letter[0] - 0.7 * inch, 0.48 * inch, f"Page {doc.page}")
        canvas.restoreState()

    story = []
    for b in build_blocks(ctx):
        k = b[0]
        if k == "title":
            story += [P(b[1], h_title), P(TAGLINE, cap), Spacer(1, 6)]
        elif k == "kv":
            t = Table([[P(a, cellh), P(str(v), cell)] for a, v in b[1]], colWidths=[avail * 0.32, avail * 0.68])
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), blue), ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey)]))
            story.append(t)
        elif k == "h2":
            story.append(P(b[1], h2))
        elif k == "p":
            story += [P(b[1], body), Spacer(1, 4)]
        elif k == "bullets":
            for t in b[1]:
                story.append(Paragraph("&bull; " + xml_escape(pdf_safe(t)), body))
        elif k == "image":
            story += [Image(io.BytesIO(b[1]), width=b[2] * inch, height=b[3] * inch), Spacer(1, 4)]
        elif k == "table":
            _, caption, headers, rows = b
            lens = [max([len(str(headers[i]))] + [min(len(r[i]), 45) for r in rows]) for i in range(len(headers))]
            lens = [max(5, x) for x in lens]
            widths = [avail * x / sum(lens) for x in lens]
            data = [[P(h, cellh) for h in headers]] + [[P(c, cell) for c in r] for r in rows]
            t = Table(data, colWidths=widths, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), blue), ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef3fb")]),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story += [P(caption, cap), t, Spacer(1, 6)]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.7 * inch, rightMargin=0.7 * inch, topMargin=1.1 * inch,
                            bottomMargin=0.8 * inch, title=f"{APP_NAME} - {pack['label']}", author="Randy Singh, Kalsnet (KNet) Consulting")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def render_docx(ctx) -> bytes:
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    pack = ctx["pack"]
    blue = RGBColor(0x0B, 0x3D, 0x91)
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.8)
    hp = sec.header.paragraphs[0]
    r1 = hp.add_run(APP_NAME + "\n")
    r1.bold = True
    r1.font.size = Pt(16)
    r1.font.color.rgb = blue
    r2 = hp.add_run(DEVELOPER)
    r2.bold = True
    r2.font.size = Pt(9)
    r2.font.color.rgb = blue
    fp = sec.footer.paragraphs[0]
    fr = fp.add_run(f"{pack['label']} | Synthetic/demo data unless stated otherwise | Page ")
    fr.font.size = Pt(8)
    run = fp.add_run()
    for t in ("begin", "instr", "end"):
        if t == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = "PAGE"
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), t)
        run._r.append(el)
    run.font.size = Pt(8)

    def add_table(headers, rows):
        t = doc.add_table(rows=1, cols=len(headers))
        try:
            t.style = "Light Grid Accent 1"
        except Exception:  # noqa: BLE001
            t.style = "Table Grid"
        for i, h in enumerate(headers):
            t.rows[0].cells[i].text = ""
            rr = t.rows[0].cells[i].paragraphs[0].add_run(h)
            rr.bold = True
            rr.font.size = Pt(8)
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                cells[i].paragraphs[0].add_run(v).font.size = Pt(8)

    for b in build_blocks(ctx):
        k = b[0]
        if k == "title":
            p = doc.add_paragraph()
            rr = p.add_run(b[1])
            rr.bold = True
            rr.font.size = Pt(18)
            rr.font.color.rgb = blue
            q = doc.add_paragraph()
            qr = q.add_run(TAGLINE)
            qr.italic = True
        elif k == "kv":
            add_table(["Item", "Value"], [[a, str(v)] for a, v in b[1]])
        elif k == "h2":
            h = doc.add_heading(b[1], level=2)
            for rr in h.runs:
                rr.font.color.rgb = blue
        elif k == "p":
            doc.add_paragraph(b[1])
        elif k == "bullets":
            for t in b[1]:
                doc.add_paragraph(t, style="List Bullet")
        elif k == "image":
            doc.add_picture(io.BytesIO(b[1]), width=Inches(b[2]))
        elif k == "table":
            cp = doc.add_paragraph()
            cr = cp.add_run(b[1])
            cr.italic = True
            cr.font.size = Pt(9)
            add_table(b[2], b[3])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# --------------------------------------------------------------------------
# UI helpers
# --------------------------------------------------------------------------
def render_header():
    st.markdown(
        f"""<div style="line-height:1.15;margin-bottom:4px">
        <div style="color:{BLUE};font-weight:800;font-size:2.6rem">{APP_NAME}: {APP_SUBTITLE}</div>
        <div style="color:{BLUE};font-weight:800;font-size:1.9rem;margin-top:6px">{DEVELOPER}</div>
        </div>""", unsafe_allow_html=True)
    st.markdown(f"**{TAGLINE}**  \n*{PHILOSOPHY}*")
    st.divider()


def field_doc(rows, title="What each field means"):
    with st.expander(title):
        show_df(pd.DataFrame(rows, columns=["Field", "Meaning", "Source / formula"]))


def how_to_read(text):
    st.info("**How to read this tab:** " + text)


def kpi_row(kp, pill):
    c = st.columns(5)
    c[0].metric("Resilience Index", f"{pill['index']:.0f} / 100")
    c[1].metric("Systems impaired", f"{kp['affected']} of {kp['systems']}")
    c[2].metric("RTO at risk", kp["rto_at_risk"])
    c[3].metric("Critical events", kp["critical_events"])
    c[4].metric("Outage cost (est.)", f"${kp['outage_cost']:,.0f}")


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
def page_home(scenario, severity, seed, teams):
    st.subheader("🏠 Platform Home")
    st.markdown(f"**{APP_NAME}** has **one common cybersecurity engine** and **eight industry use-case packs**. "
                "Pick a use case in the left sidebar. Every number on screen is generated from the synthetic data you can inspect, "
                "and every use case can export a professional report in PDF, Word, Text and CSV.")
    st.markdown("#### The four-phase philosophy")
    c = st.columns(4)
    for col, (m, txt) in zip(c, [("Detect", "Spot attacks and silent data tampering early."),
                                 ("Contain", "Isolate the damage without cutting off the mission."),
                                 ("Continue", "Run essential services in approved degraded mode."),
                                 ("Recover", "Restore in priority order, then reconcile.")]):
        col.markdown(f"<div style='background:{MODULE_COLORS[m]};color:white;padding:14px;border-radius:10px'>"
                     f"<b style='font-size:1.2rem'>{m}</b><br>{txt}</div>", unsafe_allow_html=True)
    st.markdown("#### How the platform is built")
    st.graphviz_chart(architecture_dot())
    st.markdown("#### Use cases at a glance (resilience under your current scenario)")
    rows = []
    for key, pack in PACKS.items():
        inv = generate_inventory(pack, scenario, severity, seed)
        plan = compute_plan(inv, teams)
        deg = build_degraded(pack["degraded"], plan)
        p = pillars(plan, deg)
        rows.append(dict(use_case=f"{pack['icon']} {pack['label']}", resilience_index=p["index"], detect=p["detect"],
                         contain=p["contain"], cont=p["continue"], recover=p["recover"], impaired=int((plan.status != "Healthy").sum())))
    df = pd.DataFrame(rows)
    fig = px.bar(df, y="use_case", x="resilience_index", orientation="h", color="resilience_index",
                 color_continuous_scale="RdYlGn", range_color=[0, 100], title=f"Resilience Index by use case: {scenario}, severity {severity}")
    fig.update_layout(height=430, yaxis_title="", xaxis_range=[0, 100], coloraxis_showscale=False)
    show_plot(fig)
    show_df(df.rename(columns={"cont": "continue"}))
    st.markdown("#### How to use this demo")
    st.markdown("1. Choose a **use case** in the sidebar.  \n2. Choose an **attack scenario** and severity.  \n"
                "3. Walk the tabs: Guide, Data, Detect, Contain, Continue, Recover, Reconcile, Formulas, Export.  \n"
                "4. When ready for real data, see **Moving to Production** and switch the data source to CSV upload.")


def page_production():
    st.subheader("🏭 Moving to Production")
    st.warning("This build is a demonstration. Treat it as a reference design and prototype, not as a certified or accredited product. "
               "Do not load classified, CUI, PHI, PII or payment data into any deployment that has not been through your own security and compliance review.")
    st.markdown("#### 1. Plug in real data")
    show_df(pd.DataFrame([
        ("System inventory (systems CSV)", "CMDB / asset database, architecture records, service catalogue", "Nightly export or API into the same column layout"),
        ("Vulnerability, exposure, privilege scores", "Vulnerability scanner, attack-surface tool, identity governance", "Scale each to 0-100 and join on system_id"),
        ("Backup age", "Backup platform API (verified clean restore points)", "Hours since last verified clean backup"),
        ("Detection events", "SIEM / EDR / UEBA", "Export baseline, observed value and standard deviation per event"),
        ("Record integrity", "Database hashing jobs, file-integrity monitoring", "Records checked and records with unapproved change"),
        ("Degraded-mode procedures", "Business-continuity plans and exercises", "Function, linked system, capacity %, owner role"),
        ("Reconciliation batches", "Case, payment or order systems after restoration", "Queued, processed, matched counts and amounts"),
    ], columns=["Data needed", "Typical source", "How to feed it"]))
    st.markdown("Switch the sidebar to **Upload my own CSV files**, download the templates, and fill them with real exports. "
                "For a permanent integration, replace the `generate_*` functions with connectors, for example:")
    st.code("""# Example: replace generate_inventory() with a database read
import sqlalchemy as sa
engine = sa.create_engine(os.environ["CMDB_URL"])      # secret from a vault, not source code
inv = pd.read_sql("SELECT * FROM v_cybercontinuity_systems", engine)
plan = compute_plan(inv, teams=2)""", language="python")
    st.markdown("#### 2. Architecture and security recommendations")
    for t in [
        "Host the platform **out-of-band** (separate network, identity and backup path). A continuity tool that fails with the attacked network is useless.",
        "Keep an **offline copy** of the plan, procedures and contact lists (printed or on isolated media) for when everything is down.",
        "Use SSO with phishing-resistant MFA, role-based access (viewer, incident commander, administrator) and read-only service accounts to source systems.",
        "Encrypt data in transit and at rest, minimise and mask personal data, and set retention limits.",
        "Write an immutable audit log of who viewed, changed or exported what.",
        "Protect backups with immutability and test restores regularly; a backup that has never been restored is an assumption.",
        "Exercise it: run tabletop and live failover exercises, record the real capacity % and recovery hours, and feed them back in.",
        "Validate the scoring weights with your own mission owners; the weights here are sensible defaults, not universal truths.",
    ]:
        st.markdown(f"- {t}")
    st.markdown("#### 3. Governance and compliance mapping (verify with your compliance team)")
    show_df(pd.DataFrame([
        ("All sectors", "NIST Cybersecurity Framework 2.0; NIST SP 800-34 (contingency planning); NIST SP 800-61 (incident handling)"),
        ("Federal & state, benefits, immigration", "FISMA / NIST SP 800-53 controls; FedRAMP for cloud hosting; state requirements"),
        ("Defense", "DoD RMF, CMMC where applicable, and accredited environments only"),
        ("Hospitals", "HIPAA Security Rule and organisational downtime procedures"),
        ("Banks and financial institutions", "FFIEC guidance, GLBA safeguards, PCI DSS where card data is in scope"),
        ("Airlines & aviation", "Applicable aviation security directives and safety-management requirements"),
        ("Utilities", "NERC CIP (power) and applicable water-sector requirements; IEC 62443 for OT"),
    ], columns=["Sector", "Frameworks to consider"]))
    st.markdown("#### 4. Limitations to keep in mind")
    for t in ["It does not block attacks; it complements SIEM, EDR, firewalls and backups.",
              "Scores are only as good as the inputs; garbage in, garbage out.",
              "The recovery scheduler is a transparent greedy heuristic, not an optimal planner.",
              "News links are live news searches and reference hubs, not verified incident reports."]:
        st.markdown(f"- {t}")
    st.markdown("#### 5. Suggested rollout")
    show_df(pd.DataFrame([("Phase 1 (weeks 1-4)", "Inventory systems, set RTO/RPO and criticality, run on CSV exports"),
                          ("Phase 2 (weeks 5-10)", "Automate feeds, add integrity checks on crown-jewel records, document manual procedures"),
                          ("Phase 3 (weeks 11-16)", "Exercise, tune weights, connect ticketing and notification, harden and accredit hosting"),
                          ("Phase 4 (ongoing)", "Quarterly exercises, annual review, continuous improvement")],
                         columns=["Phase", "Focus"]))


def page_sector(key, pack, scenario, severity, seed, teams, n_events, uploads, mode_label):
    d = assemble(pack, scenario, severity, seed, teams, n_events, uploads)
    plan, ev, integ, rec, deg, pill, kp = d["plan"], d["events"], d["integrity"], d["recon"], d["degraded"], d["pill"], d["kp"]
    ctx = dict(pack=pack, data=d, scenario=scenario, severity=severity, seed=seed, teams=teams)
    st.subheader(f"{pack['icon']} {pack['label']}")
    st.caption(f"Data source: **{d['source']}** | Scenario: **{scenario}** | Severity: **{severity}/10** | Teams: **{teams}**")
    kpi_row(kp, pill)
    tabs = st.tabs(["📘 Use Case Guide", "🗂️ Data", "🔎 Detect", "🧱 Contain", "⚙️ Continue",
                    "♻️ Recover", "🧾 Reconcile", "📐 Formulas & Fields", "📤 Export"])

    with tabs[0]:
        st.markdown("### What is this use case?")
        st.write(pack["what"])
        st.markdown("### How CyberContinuity 360 helps")
        st.write(pack["how"])
        st.markdown("### Safeguards it provides")
        for s in pack["safeguards"]:
            st.markdown(f"- {s}")
        st.markdown("### Capabilities and where you will see them")
        show_df(pd.DataFrame([(c, m, MODULE_DESC[m]) for c, m in pack["caps"]], columns=["Capability", "Module", "Where in this app"]))
        st.markdown("### Concept diagram: the mission-continuity lifecycle for this sector")
        st.graphviz_chart(lifecycle_dot(pack))
        st.markdown("### Live readiness for the selected scenario")
        c1, c2 = st.columns([1, 2])
        with c1:
            show_plot(gauge(pill["index"], "Resilience Index"))
        with c2:
            show_plot(pillar_chart(pill))
        st.markdown("### Latest cyberattack news and reference links")
        st.caption("These are live news searches and reference hubs, so you always see current stories. They are not verified incident reports.")
        for t, u in news_links(pack):
            st.markdown(f"- [{t}]({u})")

    with tabs[1]:
        how_to_read("Everything below is the data behind every chart and number. With synthetic data it is generated from a random seed, so the "
                    "same seed always gives the same data. In production mode these tables are your uploaded files.")
        st.markdown("#### Parameters used")
        show_df(pd.DataFrame([("Data source", d["source"]), ("Scenario", scenario), ("Scenario description", SCENARIOS[scenario]["blurb"]),
                              ("Attack severity (1-10)", severity), ("Restoration teams", teams), ("Detection events requested", n_events),
                              ("Random seed", seed)], columns=["Parameter", "Value"]).astype(str))
        st.markdown("#### 1. System inventory (inputs)")
        show_df(d["inv"])
        field_doc(INV_FIELDS)
        st.markdown("#### 2. Detection events")
        show_df(ev)
        field_doc(EVENT_FIELDS)
        st.markdown("#### 3. Record integrity checks")
        show_df(integ)
        field_doc(INTEGRITY_FIELDS)
        st.markdown("#### 4. Degraded-mode operations")
        show_df(deg)
        field_doc(DEGRADED_FIELDS)
        st.markdown("#### 5. Reconciliation batches")
        show_df(rec)
        field_doc(RECON_FIELDS)
        st.markdown("#### 6. Computed recovery plan")
        show_df(plan)
        field_doc(PLAN_FIELDS)

    with tabs[2]:
        how_to_read("Each dot is a detection event. Height is the **anomaly score**: how far activity is from its normal baseline (0-100). "
                    "Dots above the dashed lines are High or Critical. The integrity chart shows whether sensitive records changed without approval.")
        c = st.columns(3)
        c[0].metric("Critical events", kp["critical_events"])
        c[1].metric("Mean time to detect (min)", kp["mttd"])
        c[2].metric("Mean time to contain (min)", kp["mttc"])
        show_plot(events_scatter(ev))
        c1, c2 = st.columns(2)
        with c1:
            show_plot(severity_chart(ev))
        with c2:
            show_plot(integrity_chart(integ))
        st.markdown("**Top 10 events by anomaly score**")
        show_df(ev.sort_values("anomaly_score", ascending=False).head(10))
        st.markdown("**Safeguard:** " + pack["safeguards"][0])

    with tabs[3]:
        how_to_read("Arrows run from a system to the systems that **depend on it** (e.g. Identity -> everything that logs in). Colours show the current "
                    "status. The bar chart shows why a system is exposed: vulnerabilities, internet reachability and privileged access.")
        st.graphviz_chart(dependency_dot(plan))
        show_plot(exposure_chart(plan))
        st.markdown("**Isolation readiness and monitoring**")
        show_df(plan[["system_id", "system_name", "status", "monitored", "isolation_ready", "exposure_score", "dependents"]])
        st.markdown("**Safeguard:** isolate a system only if it is isolation-ready and you know its dependents, so containment does not cut off the mission.")

    with tabs[4]:
        how_to_read("Each function has an approved manual procedure. The orange bar shows how much of normal output that procedure can deliver; "
                    "the blue bar shows capacity right now given the status of the linked system.")
        show_plot(capacity_chart(deg))
        show_df(deg[["function", "linked_system_name", "status", "degraded_capacity_pct", "current_capacity_pct", "manual_procedure", "owner_role"]])
        st.metric("Mission continuity (Continue pillar)", f"{pill['continue']:.0f} / 100")

    with tabs[5]:
        how_to_read("Systems are restored in priority order, but never before the systems they depend on. The black diamond is each system's RTO "
                    "deadline: a bar ending past its diamond misses the RTO. Use the sidebar to add restoration teams and see the effect.")
        c = st.columns(4)
        c[0].metric("Impaired systems", kp["affected"])
        c[1].metric("RTO at risk", kp["rto_at_risk"])
        c[2].metric("RPO breaches", kp["rpo_breaches"])
        c[3].metric("Outage cost (est.)", f"${kp['outage_cost']:,.0f}")
        if kp["affected"] == 0:
            st.success("No systems are impaired in this scenario. Choose an attack scenario in the sidebar to see the restoration plan.")
        else:
            show_plot(gantt_chart(plan))
        c1, c2 = st.columns(2)
        with c1:
            show_plot(priority_chart(plan))
        with c2:
            if kp["outage_cost"] > 0:
                show_plot(cost_chart(plan))
        show_df(plan.sort_values(["restore_rank", "priority_score"], ascending=[True, False])[
            ["restore_rank", "system_id", "system_name", "status", "priority_score", "team", "planned_start_h", "planned_end_h", "rto_h", "rto_met",
             "backup_age_h", "rpo_h", "rpo_met", "outage_cost_usd"]])

    with tabs[6]:
        how_to_read(f"While systems were degraded, {pack['unit']} were handled manually and queued. After restoration each batch is compared with "
                    "the system record. **Exceptions** are items that do not match or were never processed.")
        c = st.columns(3)
        c[0].metric("Overall match rate", f"{kp['recon_rate']}%")
        c[1].metric("Exceptions", f"{int(rec.exceptions.sum()):,}")
        c[2].metric("Money variance (USD)", f"${rec.amount_variance_usd.sum():,.0f}")
        f1, f2 = recon_charts(rec)
        show_plot(f1)
        show_plot(f2)
        show_df(rec)

    with tabs[7]:
        how_to_read("Every formula the app uses, in plain English, with live worked examples from the data on screen.")
        for n, f, plain, why in FORMULAS:
            with st.expander(n):
                st.code(f, language=None)
                st.markdown(f"**Plain English:** {plain}  \n**Why it matters here:** {why}")
        st.markdown("#### Worked examples from this run")
        for w in worked_examples(d, pack):
            st.markdown(f"- `{w}`")
        st.markdown("#### Field dictionaries")
        field_doc(INV_FIELDS, "System inventory fields")
        field_doc(PLAN_FIELDS, "Computed recovery-plan fields")
        field_doc(EVENT_FIELDS, "Detection event fields")
        field_doc(INTEGRITY_FIELDS, "Integrity check fields")
        field_doc(DEGRADED_FIELDS, "Degraded-mode fields")
        field_doc(RECON_FIELDS, "Reconciliation fields")

    with tabs[8]:
        st.markdown("Create a professional report with the platform name, developer line, use case, scenario and timestamp in the header. "
                    "PDF and Word include charts, tables, safeguards, formulas and worked examples.")
        which = st.selectbox("CSV dataset", ["Recovery plan", "System inventory", "Detection events", "Record integrity",
                                             "Degraded-mode operations", "Reconciliation"], key=f"csv_{key}")
        if st.checkbox("Prepare report files", key=f"prep_{key}"):
            stamp = dt.datetime.now().strftime("%Y%m%d_%H%M")
            base = f"CyberContinuity360_{key}_{stamp}"
            c = st.columns(4)
            with c[0]:
                dl_button("⬇️ PDF", render_pdf(ctx), base + ".pdf", "application/pdf")
            with c[1]:
                dl_button("⬇️ Word (.docx)", render_docx(ctx), base + ".docx",
                          "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            with c[2]:
                dl_button("⬇️ Text (.txt)", render_txt(ctx), base + ".txt", "text/plain")
            with c[3]:
                dl_button("⬇️ CSV", render_csv(ctx, which), f"{base}_{which.replace(' ', '_')}.csv", "text/csv")
        else:
            st.caption("Tick the box to generate the files (kept optional so the app stays fast).")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    pages = ["🏠 Platform Home"] + [f"{p['icon']} {p['label']}" for p in PACKS.values()] + ["🏭 Moving to Production"]
    with st.sidebar:
        st.markdown(f"### 🛡️ {APP_NAME}")
        choice = st.selectbox("Use case", pages, key="page")
        st.markdown("---")
        st.markdown("**Incident simulator**")
        mode = st.radio("Data source", ["Synthetic demo data", "Upload my own CSV files (production mode)"], key="mode")
        scenario = st.selectbox("Attack scenario", list(SCENARIOS), index=1, key="scenario")
        st.caption(SCENARIOS[scenario]["blurb"])
        severity = st.slider("Attack severity (1-10)", 1, 10, 6, key="severity")
        teams = st.slider("Parallel restoration teams", 1, 4, 2, key="teams")
        n_events = st.slider("Synthetic detection events", 40, 300, 120, step=20, key="n_events")
        seed = int(st.number_input("Random seed", 0, 99999, 42, key="seed"))
        uploads = {}
        if mode.startswith("Upload"):
            st.markdown("**Upload CSV files** (columns must match the templates)")
            uploads["systems"] = read_upload(st.file_uploader("Systems CSV (required)", type="csv", key="u_sys"), SYS_REQUIRED, "Systems")
            uploads["events"] = read_upload(st.file_uploader("Events CSV (optional)", type="csv", key="u_ev"), EV_REQUIRED, "Events")
            uploads["integrity"] = read_upload(st.file_uploader("Integrity CSV (optional)", type="csv", key="u_int"), INT_REQUIRED, "Integrity")
            uploads["recon"] = read_upload(st.file_uploader("Reconciliation CSV (optional)", type="csv", key="u_rec"), REC_REQUIRED, "Reconciliation")
            uploads["degraded"] = read_upload(st.file_uploader("Degraded-mode CSV (optional)", type="csv", key="u_deg"), DEG_REQUIRED, "Degraded-mode")
            uploads = {k: v for k, v in uploads.items() if v is not None}
            if "systems" not in uploads:
                st.info("No valid systems file yet, so synthetic data is shown. Download templates below.")
            with st.expander("Download CSV templates"):
                tp = PACKS["benefits"]
                inv_t = generate_inventory(tp, "Baseline (no attack)", 1, 1)
                plan_t = compute_plan(inv_t, 1)
                tmpl = {"systems": inv_t[SYS_REQUIRED], "events": generate_events(tp, plan_t, scenario, 5, 1, 5)[EV_REQUIRED],
                        "integrity": generate_integrity(tp, scenario, 5, 1)[INT_REQUIRED],
                        "recon": generate_recon(tp, scenario, 5, 1)[REC_REQUIRED],
                        "degraded": build_degraded(tp["degraded"], plan_t)[DEG_REQUIRED]}
                for name, frame in tmpl.items():
                    dl_button(f"{name}_template.csv", frame.to_csv(index=False).encode(), f"{name}_template.csv", "text/csv")
        st.markdown("---")
        st.caption("Product name is a proposed identity, not a verified trademark or domain claim.")

    render_header()
    if choice.startswith("🏠"):
        page_home(scenario, severity, seed, teams)
    elif choice.startswith("🏭"):
        page_production()
    else:
        key = list(PACKS)[pages.index(choice) - 1]
        page_sector(key, PACKS[key], scenario, severity, seed, teams, n_events, uploads, mode)
    st.divider()
    st.caption(f"{APP_NAME} | {DEVELOPER} | {DISCLAIMER}")


if __name__ == "__main__":
    main()