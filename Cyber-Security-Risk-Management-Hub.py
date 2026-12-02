

# KNet Cybersecurity Risk Management Hub
# Developed by Randy Singh | Kalsnet (KNet) Consulting Group

# Single Streamlit application covering five cybersecurity use cases:
  # 1. AI-Based Vulnerability and Enterprise Asset Risk Management
  # 2. Zero Trust Identity and Access Management (IAM)
  # 3. Intelligent SIEM/SOAR and Cyber Incident Response
  # 4. Security Configuration, Compliance and Continuous Monitoring
  # 5. Third-Party Risk, Supply Chain Security and Mission Continuity

# All demonstration data is synthetic and unclassified. Do not upload real
# Department systems data, classified information or credentials to a prototype.


import io
import json
import re
import datetime as dt
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import networkx as nx

try:
    from sklearn.ensemble import IsolationForest
    SKLEARN_AVAILABLE = True
except Exception:  # pragma: no cover
    SKLEARN_AVAILABLE = False

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.section import WD_ORIENT

from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


# ---------------------------------------------------------------------------
# Page setup and styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="KNet Cybersecurity Risk Management Hub",
    layout="wide",
    initial_sidebar_state="expanded",
)

BLUE = "#0B3D91"
LIGHT_BLUE = "#E8EEF9"
PRIORITY_COLORS = {"Critical": "#B00020", "High": "#E8710A", "Medium": "#F2B705", "Low": "#2E7D32"}
APP_TITLE = "KNet Cybersecurity Risk Management Hub"
APP_SUBTITLE = "Developed by Randy Singh | Kalsnet (KNet) Consulting Group"
TODAY = dt.date(2026, 12, 1)

st.markdown(
    f"""
    <style>
    .knet-header {{ border-bottom: 3px solid {BLUE}; padding-bottom: 0.6rem; margin-bottom: 1.0rem; }}
    .knet-title {{ color: {BLUE}; font-weight: 800; font-size: 2.15rem; line-height: 1.2; }}
    .knet-sub {{ color: {BLUE}; font-weight: 700; font-size: 1.15rem; margin-top: 0.2rem; }}
    .uc-title {{ color: {BLUE}; font-weight: 800; font-size: 1.6rem; margin: 0.2rem 0 0.3rem 0; }}
    .uc-sub {{ color: {BLUE}; font-weight: 700; font-size: 1.1rem; margin: 0.8rem 0 0.3rem 0; }}
    .prio-tag {{ display: inline-block; background: {BLUE}; color: white; font-weight: 700;
                 padding: 0.15rem 0.7rem; border-radius: 0.3rem; font-size: 0.85rem; }}
    .formula-box {{ background: {LIGHT_BLUE}; border-left: 5px solid {BLUE}; padding: 0.9rem 1.1rem;
                    font-family: Consolas, Menlo, monospace; font-size: 0.92rem; white-space: pre-wrap;
                    border-radius: 0.3rem; color: #10213F; }}
    .note-box {{ background: #F5F7FB; border: 1px solid #C9D4EA; padding: 0.7rem 1rem; border-radius: 0.3rem;
                 font-size: 0.9rem; color: #22324F; }}
    div[data-testid="stMetricValue"] {{ color: {BLUE}; font-weight: 800; }}
    section[data-testid="stSidebar"] .sb-title {{ color: {BLUE}; font-weight: 800; font-size: 1.05rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def yes(series):
    """Normalize Yes/No style values to boolean."""
    return series.astype(str).str.strip().str.lower().isin(
        ["yes", "y", "true", "1", "enabled", "on", "compliant"]
    )


def clean_columns(df):
    df = df.copy()
    df.columns = [re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    return df


def read_uploaded(uploaded):
    name = uploaded.name.lower()
    if name.endswith(".csv"):
        df = pd.read_csv(uploaded)
    elif name.endswith((".xlsx", ".xls")):
        df = pd.read_excel(uploaded)
    elif name.endswith(".json"):
        raw = json.loads(uploaded.getvalue().decode("utf-8"))
        if isinstance(raw, dict):
            for key in ("records", "data", "items", "rows"):
                if key in raw and isinstance(raw[key], list):
                    raw = raw[key]
                    break
            else:
                raw = [raw]
        df = pd.json_normalize(raw)
    else:
        raise ValueError("Unsupported file type. Please upload CSV, Excel or JSON.")
    return clean_columns(df)


def num(df, col, default=0.0):
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").fillna(default)
    return pd.Series(default, index=df.index, dtype=float)


def text(df, col, default=""):
    if col in df.columns:
        return df[col].fillna(default).astype(str)
    return pd.Series(default, index=df.index, dtype=str)


def flag(df, col, default=False):
    if col in df.columns:
        return yes(df[col])
    return pd.Series(default, index=df.index, dtype=bool)


def to_priority(score, bins, labels):
    return pd.cut(score, bins=bins, labels=labels, include_lowest=True).astype(str)


def section(title):
    st.markdown(f"<div class='uc-sub'>{title}</div>", unsafe_allow_html=True)


def metric_row(metrics):
    cols = st.columns(len(metrics))
    for col, (label, value) in zip(cols, metrics.items()):
        col.metric(label, value)


def blue_layout(fig, height=380):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=50, b=10),
        title_font=dict(color=BLUE, size=16),
        legend_title_text="",
        plot_bgcolor="white",
    )
    def tidy(ax):
        if ax.title and ax.title.text:
            ax.update(title_text=ax.title.text.replace("_", " ").title())
    fig.for_each_xaxis(tidy)
    fig.for_each_yaxis(tidy)
    fig.update_xaxes(showgrid=True, gridcolor="#EEF1F6")
    fig.update_yaxes(showgrid=True, gridcolor="#EEF1F6")
    return fig


def dot_flow(nodes, edges, rankdir="LR"):
    """Build a Graphviz DOT string. nodes: list of (id, label, kind). kind in input, process, decision, output."""
    styles = {
        "input": f'shape=folder, style="filled", fillcolor="{LIGHT_BLUE}", color="{BLUE}"',
        "process": f'shape=box, style="rounded,filled", fillcolor="white", color="{BLUE}"',
        "decision": f'shape=diamond, style="filled", fillcolor="#FFF4D6", color="#B07D00"',
        "output": f'shape=box, style="rounded,filled", fillcolor="{BLUE}", fontcolor="white", color="{BLUE}"',
        "risk": 'shape=box, style="rounded,filled", fillcolor="#FBE3E6", color="#B00020"',
    }
    lines = [
        "digraph G {",
        f'  rankdir={rankdir}; bgcolor="transparent"; nodesep=0.35; ranksep=0.45;',
        '  node [fontname="Helvetica", fontsize=11, penwidth=1.6];',
        f'  edge [color="{BLUE}", penwidth=1.3, fontname="Helvetica", fontsize=9, fontcolor="#33415C"];',
    ]
    for nid, label, kind in nodes:
        lines.append(f'  {nid} [label="{label}", {styles[kind]}];')
    for e in edges:
        if len(e) == 3:
            lines.append(f'  {e[0]} -> {e[1]} [label="{e[2]}"];')
        else:
            lines.append(f"  {e[0]} -> {e[1]};")
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Shared synthetic reference data
# ---------------------------------------------------------------------------
BUREAUS = [
    "Consular Affairs",
    "Diplomatic Security",
    "Information Resource Management",
    "Global Talent Management",
    "Comptroller and Global Financial Services",
    "Overseas Buildings Operations",
    "Political Military Affairs",
]
LOCATIONS = [
    "Washington DC Headquarters",
    "Embassy London",
    "Embassy Nairobi",
    "Embassy Manila",
    "Consulate Frankfurt",
    "Embassy Brasilia",
    "Embassy Islamabad",
    "Embassy Tokyo",
]
FIRST = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Jamie", "Avery", "Quinn", "Drew",
         "Cameron", "Reese", "Hayden", "Parker", "Rowan", "Sydney", "Logan", "Emerson", "Blake", "Dana"]
LAST = ["Brown", "Chen", "Patel", "Okafor", "Alvarez", "Nguyen", "Smith", "Khan", "Garcia", "Johnson",
        "Kim", "Lopez", "Walker", "Rossi", "Mensah", "Silva", "Novak", "Haddad", "Ito", "Murphy"]


# ===========================================================================
# USE CASE 1: Vulnerability and Asset Risk
# ===========================================================================
OS_CATALOG = {
    "Windows Server 2012 R2": True,
    "Windows Server 2016": False,
    "Windows Server 2019": False,
    "Windows Server 2022": False,
    "Windows 10": True,
    "Windows 11": False,
    "Red Hat Enterprise Linux 7": True,
    "Red Hat Enterprise Linux 9": False,
    "CentOS 7": True,
    "Ubuntu 18.04": True,
    "Ubuntu 22.04": False,
    "Cisco IOS XE 17": False,
}
SOFTWARE = ["Apache HTTP Server 2.4", "OpenSSL 1.1.1", "Microsoft Exchange Server", "Oracle Database 19c",
            "Java Runtime 8", "Adobe Acrobat Reader", "VMware ESXi 7", "Microsoft SQL Server 2016",
            "Cisco Secure Client", "Google Chrome"]
ASSET_TYPES = ["Server", "Workstation", "Laptop", "Network Device", "Database", "Web Application"]
UC1_SLA = {"Critical": 7, "High": 15, "Medium": 30, "Low": 90}


@st.cache_data(show_spinner=False)
def uc1_synth(n=150, seed=7):
    rng = np.random.default_rng(seed)
    os_names = list(OS_CATALOG)
    rows = []
    for i in range(n):
        os_name = os_names[rng.integers(len(os_names))]
        atype = ASSET_TYPES[rng.integers(len(ASSET_TYPES))]
        internet = rng.random() < (0.55 if atype in ("Web Application", "Network Device") else 0.15)
        days_open = int(min(240, rng.exponential(22)))
        status = "Resolved" if rng.random() < 0.18 else "Open"
        rows.append({
            "asset_id": f"A-{1001 + i}",
            "hostname": f"{atype[:3].upper()}-{LOCATIONS[i % len(LOCATIONS)].split()[-1][:4].upper()}-{100 + i}",
            "bureau": BUREAUS[rng.integers(len(BUREAUS))],
            "location": LOCATIONS[rng.integers(len(LOCATIONS))],
            "asset_type": atype,
            "operating_system": os_name,
            "os_end_of_life": "Yes" if OS_CATALOG[os_name] else "No",
            "software": SOFTWARE[rng.integers(len(SOFTWARE))],
            "cve_id": f"CVE-SYN-2026-{1000 + i}",
            "cvss_score": round(float(np.clip(rng.normal(6.6, 2.0), 0.5, 10.0)), 1),
            "asset_criticality": int(rng.choice([1, 2, 3, 4, 5], p=[0.1, 0.2, 0.3, 0.25, 0.15])),
            "internet_facing": "Yes" if internet else "No",
            "days_open": days_open,
            "patch_available": "Yes" if rng.random() < 0.75 else "No",
            "edr_installed": "Yes" if rng.random() < 0.8 else "No",
            "status": status,
        })
    return pd.DataFrame(rows)


def uc1_analyze(df):
    d = df.copy()
    cvss = num(d, "cvss_score").clip(0, 10)
    crit = num(d, "asset_criticality", 3).clip(1, 5)
    exposure = np.where(flag(d, "internet_facing"), 1.0, 0.4)
    if "os_end_of_life" in d.columns:
        eol = flag(d, "os_end_of_life")
    else:
        eol = text(d, "operating_system").map(lambda x: OS_CATALOG.get(x, False)).astype(bool)
    days_open = num(d, "days_open").clip(lower=0)
    age = (days_open / 90).clip(0, 1)
    missing_ctrl = ~flag(d, "edr_installed", True) if "edr_installed" in d.columns else pd.Series(False, index=d.index)

    d["severity_factor"] = (cvss / 10).round(2)
    d["criticality_factor"] = (crit / 5).round(2)
    d["exposure_factor"] = exposure
    d["lifecycle_factor"] = np.where(eol, 1.0, 0.0)
    d["age_factor"] = age.round(2)
    d["control_gap_factor"] = np.where(missing_ctrl, 1.0, 0.0)
    d["risk_score"] = (100 * (0.35 * d["severity_factor"] + 0.25 * d["criticality_factor"]
                              + 0.15 * d["exposure_factor"] + 0.10 * d["lifecycle_factor"]
                              + 0.10 * d["age_factor"] + 0.05 * d["control_gap_factor"])).round(1)
    d["priority"] = to_priority(d["risk_score"], [-1, 45, 55, 65, 101], ["Low", "Medium", "High", "Critical"])
    d["sla_days"] = d["priority"].map(UC1_SLA)
    d["days_until_due"] = (d["sla_days"] - days_open).astype(int)
    resolved = text(d, "status", "Open").str.lower().eq("resolved")
    d["tracking_status"] = np.select(
        [resolved, days_open > d["sla_days"]], ["Resolved", "Overdue"], default="Open"
    )

    patch = flag(d, "patch_available", True)

    def action(i):
        acts = []
        if resolved.iloc[i]:
            return "Verified resolved. Confirm closure with rescan."
        if patch.iloc[i]:
            acts.append("Apply vendor patch")
        else:
            acts.append("Apply compensating controls and document risk acceptance")
        if d["lifecycle_factor"].iloc[i] == 1.0:
            acts.append("Upgrade or replace unsupported operating system")
        if d["control_gap_factor"].iloc[i] == 1.0:
            acts.append("Deploy endpoint detection and response agent")
        if d["exposure_factor"].iloc[i] == 1.0 and d["risk_score"].iloc[i] >= 55:
            acts.append("Restrict internet exposure or place behind web application firewall")
        return ". ".join(acts) + "."

    d["recommended_action"] = [action(i) for i in range(len(d))]
    d = d.sort_values("risk_score", ascending=False).reset_index(drop=True)

    open_d = d[d["tracking_status"] != "Resolved"]
    metrics = {
        "Assets Analyzed": f"{len(d)}",
        "Critical Priority": f"{int((open_d['priority'] == 'Critical').sum())}",
        "Overdue Items": f"{int((d['tracking_status'] == 'Overdue').sum())}",
        "Unsupported OS": f"{int((d['lifecycle_factor'] == 1).sum())}",
        "Average Risk Score": f"{d['risk_score'].mean():.1f}",
    }
    top = d.iloc[0]
    findings = [
        f"{metrics['Critical Priority']} open vulnerabilities are rated Critical and must be remediated within 7 days.",
        f"{metrics['Overdue Items']} vulnerabilities have exceeded their remediation deadline.",
        f"{metrics['Unsupported OS']} assets run an end of life operating system that no longer receives security updates.",
        f"{int((d['control_gap_factor'] == 1).sum())} assets are missing an endpoint detection and response agent.",
        f"Highest risk asset is {top.get('hostname', top.get('asset_id'))} with a risk score of {top['risk_score']}.",
    ]
    recs = [
        "Remediate all Critical items within 7 days and High items within 15 days.",
        "Create a funded refresh plan to retire end of life operating systems.",
        "Deploy endpoint detection and response coverage to every asset in inventory.",
        "Automate weekly asset discovery and reconcile it against the official inventory.",
        "Report overdue remediation to bureau leadership every week.",
    ]
    return {"results": d, "metrics": metrics, "findings": findings, "recommendations": recs,
            "extra": {"Overdue Remediation Items": d[d["tracking_status"] == "Overdue"]}}


def uc1_visuals(out):
    d = out["results"]
    c1, c2 = st.columns(2)
    counts = d[d["tracking_status"] != "Resolved"]["priority"].value_counts().reindex(
        ["Critical", "High", "Medium", "Low"]).fillna(0).reset_index()
    counts.columns = ["priority", "count"]
    fig = px.bar(counts, x="priority", y="count", color="priority", color_discrete_map=PRIORITY_COLORS,
                 title="Open Vulnerabilities by Remediation Priority", text="count")
    c1.plotly_chart(blue_layout(fig), width="stretch")
    fig = px.scatter(d, x="cvss_score", y="risk_score", color="priority", color_discrete_map=PRIORITY_COLORS,
                     size=num(d, "asset_criticality", 3), hover_data=["asset_id", "hostname", "operating_system"],
                     title="CVSS Severity versus Calculated Risk Score")
    c2.plotly_chart(blue_layout(fig), width="stretch")

    c3, c4 = st.columns(2)
    if "bureau" in d.columns:
        b = d.groupby("bureau", as_index=False)["risk_score"].mean().sort_values("risk_score")
        fig = px.bar(b, x="risk_score", y="bureau", orientation="h", title="Average Risk Score by Bureau",
                     color_discrete_sequence=[BLUE])
        c3.plotly_chart(blue_layout(fig), width="stretch")
    t = d["tracking_status"].value_counts().reset_index()
    t.columns = ["status", "count"]
    fig = px.pie(t, names="status", values="count", hole=0.5, title="Remediation Tracking Status",
                 color="status", color_discrete_map={"Open": BLUE, "Overdue": "#B00020", "Resolved": "#2E7D32"})
    c4.plotly_chart(blue_layout(fig), width="stretch")

    section("Remediation Priority List (highest risk first)")
    st.dataframe(d[["asset_id", "hostname", "operating_system", "cve_id", "cvss_score", "asset_criticality",
                    "risk_score", "priority", "days_until_due", "tracking_status", "recommended_action"]],
                 width="stretch", height=360, hide_index=True)


# ===========================================================================
# USE CASE 2: Zero Trust IAM
# ===========================================================================
ROLE_REQUIRED = {
    "Consular Officer": {"Read Email", "Edit Documents", "View Visa Records", "Approve Visa"},
    "Financial Analyst": {"Read Email", "Edit Documents", "View Financial Data", "Create Purchase Order"},
    "Payment Approver": {"Read Email", "View Financial Data", "Approve Payment"},
    "System Administrator": {"Read Email", "Admin Servers", "Reset Passwords", "View Security Logs"},
    "HR Specialist": {"Read Email", "Edit Documents", "View HR Records", "Modify HR Records"},
    "Help Desk Technician": {"Read Email", "Reset Passwords", "Request Access"},
    "Security Officer": {"Read Email", "View Security Logs", "Approve Access"},
    "Software Developer": {"Read Email", "Edit Documents", "Develop Code"},
    "Procurement Officer": {"Read Email", "Create Vendor", "Create Purchase Order"},
}
ALL_PERMS = sorted({p for s in ROLE_REQUIRED.values() for p in s} | {"Deploy Production", "Create User",
                                                                     "Delete Audit Logs"})
SOD_PAIRS = [
    ("Create Vendor", "Approve Payment"),
    ("Create Purchase Order", "Approve Payment"),
    ("Request Access", "Approve Access"),
    ("Develop Code", "Deploy Production"),
    ("Create User", "Delete Audit Logs"),
    ("Admin Servers", "Delete Audit Logs"),
]
LOCATION_PENALTY = {"Domestic": 0, "Overseas Post": 10, "Unknown Network": 35}
SENSITIVITY_PENALTY = {"Low": 0, "Moderate": 10, "High": 20}


@st.cache_data(show_spinner=False)
def uc2_synth(n=200, seed=11):
    rng = np.random.default_rng(seed)
    roles = list(ROLE_REQUIRED)
    rows = []
    for i in range(n):
        role = roles[rng.integers(len(roles))]
        perms = set(ROLE_REQUIRED[role])
        if rng.random() < 0.35:
            extra = rng.choice(ALL_PERMS, size=int(rng.integers(1, 4)), replace=False)
            perms |= set(extra)
        acct = "Privileged" if role in ("System Administrator", "Security Officer") else (
            "Service" if rng.random() < 0.05 else "Standard")
        rows.append({
            "user_id": f"U-{2001 + i}",
            "full_name": f"{FIRST[rng.integers(20)]} {LAST[rng.integers(20)]}",
            "bureau": BUREAUS[rng.integers(len(BUREAUS))],
            "job_role": role,
            "account_type": acct,
            "last_login_days": int(rng.choice([rng.integers(0, 30), rng.integers(30, 90), rng.integers(91, 400)],
                                              p=[0.7, 0.15, 0.15])),
            "mfa_enabled": "Yes" if rng.random() < 0.85 else "No",
            "assigned_permissions": "; ".join(sorted(perms)),
            "device_compliant": "Yes" if rng.random() < 0.85 else "No",
            "login_location": rng.choice(list(LOCATION_PENALTY), p=[0.6, 0.32, 0.08]),
            "resource_sensitivity": rng.choice(list(SENSITIVITY_PENALTY), p=[0.35, 0.4, 0.25]),
            "last_access_review_days": int(rng.integers(10, 600)),
        })
    return pd.DataFrame(rows)


def zt_trust_score(mfa, device_ok, location, sensitivity, inactive):
    score = 100
    score -= 0 if mfa else 30
    score -= 0 if device_ok else 25
    score -= LOCATION_PENALTY.get(location, 35)
    score -= SENSITIVITY_PENALTY.get(sensitivity, 10)
    score -= 15 if inactive else 0
    return max(0, score)


def zt_decision(score):
    if score >= 70:
        return "Allow"
    if score >= 50:
        return "Allow with Step Up MFA"
    return "Deny"


def uc2_analyze(df):
    d = df.copy()
    perms = text(d, "assigned_permissions").apply(lambda s: {p.strip() for p in re.split(r"[;,|]", s) if p.strip()})
    if "required_permissions" in d.columns:
        req = text(d, "required_permissions").apply(lambda s: {p.strip() for p in re.split(r"[;,|]", s) if p.strip()})
    else:
        req = text(d, "job_role").map(lambda r: ROLE_REQUIRED.get(r, set()))
    excess = [sorted(p - r) if r else [] for p, r in zip(perms, req)]
    sod = [[f"{a} with {b}" for a, b in SOD_PAIRS if a in p and b in p] for p in perms]

    last_login = num(d, "last_login_days")
    d["inactive_account"] = np.where(last_login > 90, "Yes", "No")
    d["excess_permission_count"] = [len(x) for x in excess]
    d["excess_permissions"] = ["; ".join(x) for x in excess]
    d["sod_conflict_count"] = [len(x) for x in sod]
    d["sod_conflicts"] = ["; ".join(x) for x in sod]
    mfa = flag(d, "mfa_enabled")
    privileged = text(d, "account_type").str.lower().isin(["privileged", "admin", "administrator"])
    review_overdue = num(d, "last_access_review_days") > 365

    d["access_risk_score"] = np.minimum(
        100,
        25 * (last_login > 90) + 8 * d["excess_permission_count"] + 20 * d["sod_conflict_count"]
        + 15 * (~mfa) + 10 * review_overdue + 10 * privileged,
    ).astype(int)
    d["risk_level"] = to_priority(d["access_risk_score"], [-1, 19, 44, 100], ["Low", "Medium", "High"])

    device = flag(d, "device_compliant", True) if "device_compliant" in d.columns else pd.Series(True, index=d.index)
    loc = text(d, "login_location", "Domestic")
    sens = text(d, "resource_sensitivity", "Moderate")
    d["zero_trust_score"] = [zt_trust_score(m, dv, l, s, ia) for m, dv, l, s, ia in
                             zip(mfa, device, loc, sens, last_login > 90)]
    d["zero_trust_decision"] = d["zero_trust_score"].apply(zt_decision)

    def cert(row):
        if row["inactive_account"] == "Yes":
            return "Revoke"
        if row["excess_permission_count"] > 0 or row["sod_conflict_count"] > 0:
            return "Modify"
        return "Certify"

    d["certification_action"] = d.apply(cert, axis=1)

    def changes(i):
        acts = []
        if d["inactive_account"].iloc[i] == "Yes":
            acts.append("Disable inactive account")
        if d["excess_permissions"].iloc[i]:
            acts.append(f"Remove {d['excess_permissions'].iloc[i]}")
        if d["sod_conflicts"].iloc[i]:
            acts.append(f"Resolve duties conflict {d['sod_conflicts'].iloc[i]}")
        if not mfa.iloc[i]:
            acts.append("Enforce phishing resistant MFA")
        if review_overdue.iloc[i]:
            acts.append("Complete annual access review")
        return ". ".join(acts) + "." if acts else "No change required."

    d["least_privilege_recommendation"] = [changes(i) for i in range(len(d))]
    d = d.sort_values("access_risk_score", ascending=False).reset_index(drop=True)

    metrics = {
        "Accounts Analyzed": f"{len(d)}",
        "High Risk Accounts": f"{int((d['risk_level'] == 'High').sum())}",
        "Inactive Accounts": f"{int((d['inactive_account'] == 'Yes').sum())}",
        "Excess Privileges": f"{int((d['excess_permission_count'] > 0).sum())}",
        "Duties Conflicts": f"{int((d['sod_conflict_count'] > 0).sum())}",
    }
    findings = [
        f"{metrics['Inactive Accounts']} accounts have not logged in for more than 90 days and should be disabled.",
        f"{metrics['Excess Privileges']} users hold permissions beyond what their job role requires.",
        f"{metrics['Duties Conflicts']} users hold segregation of duties conflicts such as creating and approving the same transaction.",
        f"{int((~mfa).sum())} accounts do not have multifactor authentication enabled.",
        f"{int((d['zero_trust_decision'] == 'Deny').sum())} current access requests would be denied under the Zero Trust policy.",
    ]
    recs = [
        "Disable accounts inactive for more than 90 days and remove them after 30 more days.",
        "Remove excess permissions and adopt role based access templates per job role.",
        "Resolve all segregation of duties conflicts before the next access certification cycle.",
        "Require phishing resistant multifactor authentication for every account.",
        "Run quarterly access certification for privileged and high sensitivity accounts.",
    ]
    cert_cols = ["user_id", "full_name", "bureau", "job_role", "account_type", "access_risk_score",
                 "certification_action", "least_privilege_recommendation"]
    cert_cols = [c for c in cert_cols if c in d.columns]
    return {"results": d, "metrics": metrics, "findings": findings, "recommendations": recs,
            "extra": {"User Access Certification Report": d[cert_cols]}}


def uc2_visuals(out):
    d = out["results"]
    c1, c2 = st.columns(2)
    rl = d["risk_level"].value_counts().reindex(["High", "Medium", "Low"]).fillna(0).reset_index()
    rl.columns = ["risk_level", "count"]
    fig = px.bar(rl, x="risk_level", y="count", color="risk_level", color_discrete_map=PRIORITY_COLORS,
                 text="count", title="Accounts by Access Risk Level")
    c1.plotly_chart(blue_layout(fig), width="stretch")
    zd = d["zero_trust_decision"].value_counts().reset_index()
    zd.columns = ["decision", "count"]
    fig = px.pie(zd, names="decision", values="count", hole=0.5, title="Zero Trust Access Decisions",
                 color="decision", color_discrete_map={"Allow": "#2E7D32", "Allow with Step Up MFA": "#F2B705",
                                                       "Deny": "#B00020"})
    c2.plotly_chart(blue_layout(fig), width="stretch")

    c3, c4 = st.columns(2)
    ex = d.groupby("job_role", as_index=False)["excess_permission_count"].sum().sort_values("excess_permission_count")
    fig = px.bar(ex, x="excess_permission_count", y="job_role", orientation="h",
                 title="Excess Permissions by Job Role", color_discrete_sequence=[BLUE])
    c3.plotly_chart(blue_layout(fig), width="stretch")
    if "bureau" in d.columns:
        hm = pd.crosstab(d["bureau"], d["risk_level"]).reindex(columns=["High", "Medium", "Low"], fill_value=0)
        fig = px.imshow(hm, text_auto=True, color_continuous_scale="Blues", aspect="auto",
                        title="Access Risk Heatmap by Bureau")
        c4.plotly_chart(blue_layout(fig), width="stretch")

    section("Zero Trust Access Decision Simulator")
    s1, s2 = st.columns([1, 1])
    with s1:
        uid = st.selectbox("Select user", d["user_id"].tolist(), key="zt_user")
        row = d[d["user_id"] == uid].iloc[0]
        mfa_v = st.radio("MFA verified for this session", ["Yes", "No"], horizontal=True,
                         index=0 if str(row.get("mfa_enabled", "Yes")).lower() == "yes" else 1, key="zt_mfa")
        dev_v = st.radio("Device compliant", ["Yes", "No"], horizontal=True,
                         index=0 if str(row.get("device_compliant", "Yes")).lower() == "yes" else 1, key="zt_dev")
        loc_v = st.selectbox("Login location", list(LOCATION_PENALTY), key="zt_loc",
                             index=list(LOCATION_PENALTY).index(row.get("login_location", "Domestic"))
                             if row.get("login_location", "Domestic") in LOCATION_PENALTY else 0)
        sen_v = st.selectbox("Requested resource sensitivity", list(SENSITIVITY_PENALTY), key="zt_sen",
                             index=list(SENSITIVITY_PENALTY).index(row.get("resource_sensitivity", "Moderate"))
                             if row.get("resource_sensitivity", "Moderate") in SENSITIVITY_PENALTY else 1)
    score = zt_trust_score(mfa_v == "Yes", dev_v == "Yes", loc_v, sen_v, row["inactive_account"] == "Yes")
    decision = zt_decision(score)
    with s2:
        fig = go.Figure(go.Indicator(
            mode="gauge+number", value=score, title={"text": f"Trust Score: {decision}", "font": {"color": BLUE}},
            gauge={"axis": {"range": [0, 100]}, "bar": {"color": BLUE},
                   "steps": [{"range": [0, 50], "color": "#FBE3E6"}, {"range": [50, 70], "color": "#FFF4D6"},
                             {"range": [70, 100], "color": "#E3F2E5"}]}))
        st.plotly_chart(blue_layout(fig, 300), width="stretch")
        st.markdown(f"<div class='note-box'>User {uid} ({row['job_role']}). Decision: <b>{decision}</b>. "
                    f"Inactive account: {row['inactive_account']}. Excess permissions: "
                    f"{row['excess_permissions'] or 'None'}.</div>", unsafe_allow_html=True)

    section("User Access Risk and Least Privilege Recommendations")
    cols = ["user_id", "full_name", "job_role", "account_type", "last_login_days", "mfa_enabled",
            "excess_permissions", "sod_conflicts", "access_risk_score", "risk_level", "zero_trust_decision",
            "certification_action", "least_privilege_recommendation"]
    st.dataframe(d[[c for c in cols if c in d.columns]], width="stretch", height=360, hide_index=True)


# ===========================================================================
# USE CASE 3: SIEM / SOAR Incident Response
# ===========================================================================
INDICATOR_WEIGHTS = {
    "Brute Force Login": 30,
    "Brute Force Followed by Success": 20,
    "Impossible Travel": 35,
    "Data Exfiltration": 50,
    "Command and Control Beaconing": 25,
    "Malware Detected": 35,
    "Port Scan": 20,
    "Off Hours Privileged Login": 15,
    "Machine Learning Anomaly": 10,
}
PLAYBOOKS = {
    "Brute Force Login": ["Lock the targeted account", "Block the source IP address at the firewall",
                          "Force password reset and verify MFA enrollment"],
    "Brute Force Followed by Success": ["Treat account as compromised", "Revoke all active sessions and tokens",
                                        "Review all actions performed after the successful login"],
    "Impossible Travel": ["Suspend the session from the unexpected location", "Contact the user out of band to verify",
                          "Review conditional access and location policies"],
    "Data Exfiltration": ["Block the external destination address", "Preserve evidence and capture network traffic",
                          "Notify data owner and privacy office", "Assess whether reportable to US CERT within 1 hour"],
    "Malware Detected": ["Isolate the endpoint from the network", "Collect forensic image and memory",
                         "Reimage the host and rotate credentials used on it"],
    "Command and Control Beaconing": ["Block the beacon destination at proxy and firewall",
                                      "Hunt for the same destination across all hosts"],
    "Port Scan": ["Block scanning source at perimeter", "Verify exposed services against approved baseline"],
    "Off Hours Privileged Login": ["Confirm activity with the system owner", "Review privileged commands executed"],
    "Machine Learning Anomaly": ["Analyst triage of behavior baseline deviation", "Escalate if corroborated by other alerts"],
}
EVENT_PATTERNS = [
    (r"fail(ed)?\s+(password|login|logon)|authentication failure", "Login Failure"),
    (r"(successful|accepted)\s+(login|logon|password)|login success", "Login Success"),
    (r"malware|trojan|ransom|virus", "Malware Detected"),
    (r"denied|blocked|drop", "Connection Denied"),
    (r"download|export|upload", "File Download"),
]


@st.cache_data(show_spinner=False)
def uc3_synth(n=1200, seed=21):
    rng = np.random.default_rng(seed)
    base = pd.Timestamp("2026-11-30 00:00:00")
    users = [f"{f[0].lower()}.{l.lower()}" for f, l in zip(FIRST, LAST)]
    home = {u: ("United States" if i % 4 else ["United Kingdom", "Kenya", "Philippines", "Japan"][(i // 4) % 4])
            for i, u in enumerate(users)}
    rows = []

    def add(ts, src, user, host, sip, dip, country, etype, status, mb, priv="No", msg=""):
        rows.append({"timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"), "log_source": src, "user": user, "host": host,
                     "src_ip": sip, "dest_ip": dip, "country": country, "event_type": etype, "status": status,
                     "bytes_out_mb": round(mb, 2), "privileged": priv, "message": msg})

    for _ in range(n):
        u = users[rng.integers(len(users))]
        ts = base + pd.Timedelta(minutes=float(rng.uniform(7 * 60, 19 * 60)))
        host = f"WS-{100 + users.index(u)}"
        sip = f"10.20.{users.index(u)}.{rng.integers(2, 250)}"
        src = rng.choice(["Authentication", "Firewall", "Endpoint", "Application"], p=[0.3, 0.3, 0.2, 0.2])
        if src == "Authentication":
            fail = rng.random() < 0.04
            add(ts, src, u, host, sip, "10.1.1.10", home[u], "Login Failure" if fail else "Login Success",
                "Failure" if fail else "Success", 0, msg="Failed password for user" if fail else "Accepted login")
        elif src == "Firewall":
            add(ts, src, u, host, sip, f"172.16.{rng.integers(1, 9)}.{rng.integers(2, 250)}", home[u],
                "Connection Allowed", "Success", float(rng.gamma(2, 3)), msg="Outbound connection allowed")
        elif src == "Endpoint":
            add(ts, src, u, host, sip, "", home[u], rng.choice(["Process Start", "Software Update"]), "Success", 0,
                msg="Process started")
        else:
            add(ts, src, u, host, sip, "10.5.5.20", home[u], rng.choice(["Record Query", "File Access", "File Download"]),
                "Success", float(rng.gamma(2, 8)), msg="Application record access")

    # Scenario 1: brute force followed by success
    for k in range(9):
        add(base + pd.Timedelta(hours=2, minutes=10 + k * 0.6), "Authentication", "r.alvarez", "VPN-GW-01",
            "203.0.113.45", "10.1.1.10", "Unknown", "Login Failure", "Failure", 0, msg="Failed password for r.alvarez")
    add(base + pd.Timedelta(hours=2, minutes=17), "Authentication", "r.alvarez", "VPN-GW-01", "203.0.113.45",
        "10.1.1.10", "Unknown", "Login Success", "Success", 0, msg="Accepted login for r.alvarez")
    add(base + pd.Timedelta(hours=2, minutes=25), "Application", "r.alvarez", "VPN-GW-01", "203.0.113.45",
        "10.5.5.20", "Unknown", "File Download", "Success", 640, msg="Bulk export of personnel records")
    # Scenario 2: impossible travel
    add(base + pd.Timedelta(hours=9), "Authentication", "j.chen", "WS-101", "10.20.1.15", "10.1.1.10",
        "United States", "Login Success", "Success", 0, msg="Accepted login for j.chen")
    add(base + pd.Timedelta(hours=9, minutes=38), "Authentication", "j.chen", "UNKNOWN", "198.51.100.23",
        "10.1.1.10", "Romania", "Login Success", "Success", 0, msg="Accepted login for j.chen")
    # Scenario 3: exfiltration
    add(base + pd.Timedelta(hours=23, minutes=40), "Application", "c.patel", "WS-102", "10.20.2.40",
        "198.51.100.77", "United States", "File Download", "Success", 2800, msg="Large export to external storage")
    add(base + pd.Timedelta(hours=23, minutes=41), "Firewall", "c.patel", "WS-102", "10.20.2.40", "198.51.100.77",
        "United States", "Connection Allowed", "Success", 2750, msg="Outbound transfer to external address")
    # Scenario 4: malware with beaconing
    add(base + pd.Timedelta(hours=11, minutes=5), "Endpoint", "q.okafor", "WS-NAIROBI-114", "10.20.3.77", "",
        "Kenya", "Malware Detected", "Alert", 0, msg="Trojan detected in downloaded attachment")
    for k in range(6):
        add(base + pd.Timedelta(hours=11, minutes=8 + k * 5), "Firewall", "q.okafor", "WS-NAIROBI-114",
            "10.20.3.77", "198.51.100.200", "Kenya", "Connection Allowed", "Success", 0.4,
            msg="Periodic outbound beacon")
    # Scenario 5: port scan
    for k in range(40):
        add(base + pd.Timedelta(hours=4, minutes=k * 0.25), "Firewall", "unknown", "EDGE-FW-01", "192.0.2.66",
            "10.0.0.5", "Unknown", "Connection Denied", "Blocked", 0, msg=f"Denied inbound to port {20 + k * 37}")
    # Scenario 6: off hours privileged login
    add(base + pd.Timedelta(hours=3, minutes=15), "Authentication", "s.admin", "DC-01", "10.20.9.9", "10.1.1.10",
        "United States", "Login Success", "Success", 0, priv="Yes", msg="Accepted privileged login for s.admin")

    return pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)


def classify_event(msg):
    for pattern, label in EVENT_PATTERNS:
        if re.search(pattern, str(msg), flags=re.IGNORECASE):
            return label
    return "Other"


def uc3_analyze(df):
    d = df.copy()
    d["timestamp"] = pd.to_datetime(d["timestamp"], errors="coerce")
    d = d.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    if "event_type" not in d.columns or d["event_type"].isna().all():
        d["event_type"] = text(d, "message").apply(classify_event)
    d["event_type"] = text(d, "event_type")
    d["user"] = text(d, "user", "unknown")
    d["src_ip"] = text(d, "src_ip", "")
    d["entity"] = np.where(d["user"].str.lower().isin(["", "unknown", "nan", "none", "-"]), d["src_ip"], d["user"])
    d["country"] = text(d, "country", "Unknown")
    d["bytes_out_mb"] = num(d, "bytes_out_mb")
    d["privileged"] = flag(d, "privileged")
    d["log_source"] = text(d, "log_source", "Unknown")
    et = d["event_type"].str.lower()
    indicators = []

    def add_ind(entity, name, g, evidence):
        indicators.append({"entity": entity, "indicator": name, "weight": INDICATOR_WEIGHTS[name],
                           "first_seen": g["timestamp"].min(), "last_seen": g["timestamp"].max(),
                           "log_sources": ", ".join(sorted(g["log_source"].unique())), "evidence": evidence})

    # Brute force
    fails = d[et.str.contains("fail")]
    for ent, g in fails.groupby("entity"):
        t = g["timestamp"].values
        j, best, bi, bj = 0, 0, 0, 0
        for i in range(len(t)):
            while t[i] - t[j] > np.timedelta64(15, "m"):
                j += 1
            if i - j + 1 > best:
                best, bi, bj = i - j + 1, i, j
        if best >= 5:
            win = g.iloc[bj:bi + 1]
            add_ind(ent, "Brute Force Login", win, f"{best} failed logins within 15 minutes")
            after = d[(d["entity"] == ent) & et.str.contains("success") &
                      (d["timestamp"] > win["timestamp"].max()) &
                      (d["timestamp"] <= win["timestamp"].max() + pd.Timedelta(minutes=30))]
            if len(after):
                add_ind(ent, "Brute Force Followed by Success", after.head(1),
                        "Successful login within 30 minutes after failures")
    # Impossible travel
    succ = d[et.str.contains("login success")]
    for ent, g in succ.groupby("entity"):
        g = g.sort_values("timestamp")
        for a, b in zip(g.itertuples(), g.iloc[1:].itertuples()):
            if a.country != b.country and (b.timestamp - a.timestamp) <= pd.Timedelta(hours=2):
                add_ind(ent, "Impossible Travel", g[g.index.isin([a.Index, b.Index])],
                        f"Logins from {a.country} and {b.country} within "
                        f"{int((b.timestamp - a.timestamp).total_seconds() // 60)} minutes")
                break
    # Exfiltration
    pos = d.loc[d["bytes_out_mb"] > 0, "bytes_out_mb"]
    thr = min(500.0, float(pos.mean() + 3 * pos.std())) if len(pos) > 5 else 500.0
    thr = max(thr, 100.0)
    ex = d[d["bytes_out_mb"] > thr]
    for ent, g in ex.groupby("entity"):
        add_ind(ent, "Data Exfiltration", g, f"{g['bytes_out_mb'].sum():,.0f} MB sent above threshold of {thr:,.0f} MB")
    # Malware
    for ent, g in d[et.str.contains("malware")].groupby("entity"):
        add_ind(ent, "Malware Detected", g, f"{len(g)} malware alerts on {', '.join(text(g, 'host').unique())}")
    # Command and control beaconing: repeated allowed connections to one external address
    allowed = d[et.str.contains("allowed") & ~text(d, "dest_ip").str.match(r"^(10\.|172\.(1[6-9]|2[0-9]|3[01])\.|192\.168\.|$)")]
    for (ent, dip), g in allowed.groupby(["entity", "dest_ip"]):
        t = g["timestamp"].sort_values()
        if len(t) >= 5 and (t.iloc[4:].values - t.iloc[:-4].values).min() <= np.timedelta64(60, "m"):
            add_ind(ent, "Command and Control Beaconing", g, f"{len(g)} connections to {dip}")
    # Port scan
    denied = d[et.str.contains("denied")]
    for ent, g in denied.groupby("src_ip"):
        if len(g) >= 20:
            add_ind(ent, "Port Scan", g, f"{len(g)} denied connections from {ent}")
    # Off hours privileged
    hrs = d["timestamp"].dt.hour
    offp = d[d["privileged"] & et.str.contains("success") & ((hrs >= 22) | (hrs < 5))]
    for ent, g in offp.groupby("entity"):
        add_ind(ent, "Off Hours Privileged Login", g, f"Privileged login at {g['timestamp'].min():%H:%M}")

    # Machine learning anomaly (Isolation Forest) on per entity behavior
    feats = d.groupby("entity").agg(
        events=("event_type", "size"),
        failures=("event_type", lambda s: s.str.lower().str.contains("fail").sum()),
        countries=("country", "nunique"),
        hosts=("host", "nunique") if "host" in d.columns else ("event_type", "size"),
        mb_out=("bytes_out_mb", "sum"),
        off_hours=("timestamp", lambda s: ((s.dt.hour >= 22) | (s.dt.hour < 5)).mean()),
    )
    feats["anomaly_score"] = 0.0
    feats["ml_anomaly"] = False
    if SKLEARN_AVAILABLE and len(feats) >= 8:
        X = feats[["events", "failures", "countries", "hosts", "mb_out", "off_hours"]].astype(float)
        X = (X - X.mean()) / X.std().replace(0, 1)
        model = IsolationForest(contamination=0.08, random_state=0).fit(X)
        feats["anomaly_score"] = (-model.score_samples(X)).round(3)
        feats["ml_anomaly"] = model.predict(X) == -1
    for ent in feats.index[feats["ml_anomaly"]]:
        g = d[d["entity"] == ent]
        add_ind(ent, "Machine Learning Anomaly", g, f"Isolation Forest anomaly score {feats.loc[ent, 'anomaly_score']}")

    ind = pd.DataFrame(indicators)
    if ind.empty:
        ind = pd.DataFrame(columns=["entity", "indicator", "weight", "first_seen", "last_seen", "log_sources", "evidence"])
    incidents = []
    for k, (ent, g) in enumerate(ind.groupby("entity"), start=1):
        sources = set(", ".join(g["log_sources"]).split(", "))
        score = min(100, int(g["weight"].sum() + 10 * (len(sources) - 1)))
        steps = []
        for name in g["indicator"]:
            steps += [s for s in PLAYBOOKS[name] if s not in steps]
        incidents.append({
            "entity": ent, "indicators": "; ".join(g["indicator"]), "indicator_count": len(g),
            "log_sources": ", ".join(sorted(sources)), "first_seen": g["first_seen"].min(),
            "last_seen": g["last_seen"].max(), "severity_score": score,
            "evidence": "; ".join(g["evidence"]), "recommended_playbook": ". ".join(steps) + ".",
        })
    inc = pd.DataFrame(incidents)
    if not inc.empty:
        inc["severity"] = to_priority(inc["severity_score"], [-1, 39, 59, 79, 100], ["Low", "Medium", "High", "Critical"])
        inc = inc.sort_values("severity_score", ascending=False).reset_index(drop=True)
        inc.insert(0, "incident_id", [f"INC-{i + 1:03d}" for i in range(len(inc))])
        inc["status"] = "New"
        inc = inc[["incident_id", "entity", "severity", "severity_score", "indicators", "indicator_count",
                   "log_sources", "first_seen", "last_seen", "evidence", "recommended_playbook", "status"]]
    else:
        inc = pd.DataFrame(columns=["incident_id", "entity", "severity", "severity_score", "indicators",
                                    "indicator_count", "log_sources", "first_seen", "last_seen", "evidence",
                                    "recommended_playbook", "status"])
    metrics = {
        "Events Correlated": f"{len(d):,}",
        "Log Sources": f"{d['log_source'].nunique()}",
        "Incidents Raised": f"{len(inc)}",
        "Critical or High": f"{int(inc['severity'].isin(['Critical', 'High']).sum())}",
        "Entities Flagged by ML": f"{int(feats['ml_anomaly'].sum())}",
    }
    findings = []
    for r in inc.head(6).itertuples():
        findings.append(f"{r.incident_id} {r.severity} severity ({r.severity_score}) for {r.entity}: {r.indicators}.")
    if not findings:
        findings = ["No correlated incidents were detected in the supplied logs."]
    recs = [
        "Execute the recommended playbook for every Critical and High incident immediately.",
        "Forward firewall, authentication, endpoint and application logs to one central SIEM.",
        "Automate account lock, session revoke and host isolation through SOAR integration.",
        "Retain logs to meet OMB M-21-31 event logging maturity requirements.",
        "Review machine learning anomalies daily and tune thresholds monthly.",
    ]
    return {"results": inc, "metrics": metrics, "findings": findings, "recommendations": recs,
            "events": d, "features": feats.reset_index(),
            "extra": {"Detected Indicators": ind, "Entity Behavior Anomaly Scores": feats.reset_index()}}


def uc3_visuals(out):
    d, inc = out["events"], out["results"]
    c1, c2 = st.columns(2)
    h = d.assign(hour=d["timestamp"].dt.floor("h")).groupby(["hour", "log_source"]).size().reset_index(name="events")
    fig = px.bar(h, x="hour", y="events", color="log_source", title="Security Events per Hour by Log Source",
                 color_discrete_sequence=[BLUE, "#5B8DEF", "#9DB9F2", "#E8710A"])
    c1.plotly_chart(blue_layout(fig), width="stretch")
    if not inc.empty:
        fig = px.bar(inc, x="severity_score", y="entity", color="severity", orientation="h",
                     color_discrete_map=PRIORITY_COLORS, title="Correlated Incidents by Severity Score",
                     hover_data=["indicators"])
        fig.update_yaxes(categoryorder="total ascending")
        c2.plotly_chart(blue_layout(fig), width="stretch")

    section("Incident Queue")
    st.dataframe(inc, width="stretch", height=300, hide_index=True)

    if not inc.empty:
        section("Incident Timeline and Response Playbook")
        sel = st.selectbox("Select incident", inc["incident_id"] + "  " + inc["entity"], key="inc_sel")
        r = inc[inc["incident_id"] == sel.split()[0]].iloc[0]
        ev = d[(d["entity"] == r["entity"]) | (d["src_ip"] == r["entity"])]
        fig = px.scatter(ev, x="timestamp", y="log_source", color="event_type", size=ev["bytes_out_mb"].clip(lower=1) ** 0.3,
                         hover_data=["message", "country", "bytes_out_mb"],
                         title=f"Timeline for {r['entity']} ({r['severity']} severity)")
        st.plotly_chart(blue_layout(fig, 320), width="stretch")
        p1, p2 = st.columns(2)
        p1.markdown(f"<div class='note-box'><b>Indicators:</b> {r['indicators']}<br><b>Evidence:</b> "
                    f"{r['evidence']}<br><b>Sources:</b> {r['log_sources']}</div>", unsafe_allow_html=True)
        steps = r["recommended_playbook"].rstrip(".").split(". ")
        p2.markdown("<div class='note-box'><b>Recommended playbook</b><br>" +
                    "<br>".join(f"Step {i + 1}. {s}" for i, s in enumerate(steps)) + "</div>", unsafe_allow_html=True)


# ===========================================================================
# USE CASE 4: Configuration and Compliance
# ===========================================================================
BASELINE = [
    # setting, control id, control name, operator, expected, weight, allowed choices for simulator
    ("password_min_length", "IA-5", "Authenticator Management", ">=", 14, 2, [8, 10, 12, 14, 16]),
    ("mfa_required", "IA-2", "Identification and Authentication", "==", "Yes", 3, ["Yes", "No"]),
    ("audit_logging", "AU-2", "Event Logging", "==", "Enabled", 3, ["Enabled", "Disabled"]),
    ("encryption_at_rest", "SC-28", "Protection of Information at Rest", "==", "Yes", 3, ["Yes", "No"]),
    ("tls_min_version", "SC-8", "Transmission Confidentiality and Integrity", ">=", 1.2, 3, [1.0, 1.1, 1.2, 1.3]),
    ("session_timeout_minutes", "AC-12", "Session Termination", "<=", 15, 1, [10, 15, 30, 60]),
    ("auto_patching", "SI-2", "Flaw Remediation", "==", "Enabled", 3, ["Enabled", "Disabled"]),
    ("host_firewall", "SC-7", "Boundary Protection", "==", "Enabled", 2, ["Enabled", "Disabled"]),
    ("usb_storage_blocked", "MP-7", "Media Use", "==", "Yes", 1, ["Yes", "No"]),
    ("login_banner", "AC-8", "System Use Notification", "==", "Yes", 1, ["Yes", "No"]),
    ("change_tested_before_approval", "CM-3", "Configuration Change Control", "==", "Yes", 2, ["Yes", "No"]),
]
CAP_PRIORITY = {3: ("High", 30), 2: ("Moderate", 60), 1: ("Low", 90)}


@st.cache_data(show_spinner=False)
def uc4_synth(n=60, seed=31):
    rng = np.random.default_rng(seed)
    types = ["Domain Controller", "Web Server", "Database Server", "File Server", "Workstation Image",
             "Network Switch", "Cloud Tenant", "Visa Processing Server"]
    rows = []
    for i in range(n):
        good = rng.random() < 0.45
        def pick(ok, bad, p_ok):
            return ok if (good and rng.random() < 0.97) or rng.random() < p_ok else bad
        rows.append({
            "system_id": f"SYS-{301 + i}",
            "system_name": f"{types[i % len(types)]} {i + 1}",
            "bureau": BUREAUS[rng.integers(len(BUREAUS))],
            "location": LOCATIONS[rng.integers(len(LOCATIONS))],
            "system_type": types[i % len(types)],
            "password_min_length": int(pick(14, rng.choice([8, 10, 12]), 0.6)),
            "mfa_required": pick("Yes", "No", 0.75),
            "audit_logging": pick("Enabled", "Disabled", 0.7),
            "encryption_at_rest": pick("Yes", "No", 0.7),
            "tls_min_version": float(pick(1.2, rng.choice([1.0, 1.1]), 0.75)),
            "session_timeout_minutes": int(pick(15, rng.choice([30, 60]), 0.6)),
            "auto_patching": pick("Enabled", "Disabled", 0.65),
            "host_firewall": pick("Enabled", "Disabled", 0.8),
            "usb_storage_blocked": pick("Yes", "No", 0.6),
            "login_banner": pick("Yes", "No", 0.8),
            "change_tested_before_approval": pick("Yes", "No", 0.55),
        })
    return pd.DataFrame(rows)


def check_setting(value, op, expected):
    if pd.isna(value):
        return False
    if op in (">=", "<="):
        try:
            v = float(value)
        except (TypeError, ValueError):
            return False
        return v >= float(expected) if op == ">=" else v <= float(expected)
    return str(value).strip().lower() == str(expected).strip().lower() or (
        str(expected).lower() in ("yes", "enabled") and str(value).strip().lower() in
        ("yes", "y", "true", "enabled", "1", "on"))


def score_system(row, assessed):
    tot = sum(w for s, _, _, _, _, w, _ in BASELINE if s in assessed)
    got = sum(w for s, _, _, op, exp, w, _ in BASELINE if s in assessed and check_setting(row.get(s), op, exp))
    return round(100 * got / tot, 1) if tot else 0.0


def uc4_analyze(df):
    d = df.copy()
    if "bureau" not in d.columns:
        d["bureau"] = "Unassigned"
    assessed = [b[0] for b in BASELINE if b[0] in d.columns]
    checks, caps = [], []
    for _, row in d.iterrows():
        for s, cid, cname, op, exp, w, _ in BASELINE:
            if s not in assessed:
                continue
            ok = check_setting(row.get(s), op, exp)
            checks.append({"system_id": row["system_id"], "bureau": row["bureau"], "setting": s, "control_id": cid,
                           "control_name": cname, "current_value": row.get(s), "required": f"{op} {exp}",
                           "weight": w, "result": "Pass" if ok else "Fail"})
            if not ok:
                pr, days = CAP_PRIORITY[w]
                caps.append({"system_id": row["system_id"], "system_name": row.get("system_name", ""),
                             "bureau": row["bureau"], "control_id": cid, "control_name": cname, "setting": s,
                             "current_value": row.get(s), "required_value": f"{op} {exp}",
                             "corrective_action": f"Set {s.replace('_', ' ')} to {op.replace('==', '').strip()} {exp} per NIST SP 800-53 {cid}".replace("  ", " "),
                             "priority": pr, "target_completion": (TODAY + dt.timedelta(days=days)).isoformat()})
    chk = pd.DataFrame(checks)
    d["compliance_score"] = d.apply(lambda r: score_system(r, assessed), axis=1)
    d["compliance_status"] = to_priority(d["compliance_score"], [-1, 69.99, 89.99, 100],
                                         ["Non Compliant", "Partially Compliant", "Compliant"])
    fails = chk[chk["result"] == "Fail"].groupby("system_id")["control_id"].apply(lambda s: ", ".join(s))
    d["failed_controls"] = d["system_id"].map(fails).fillna("None")
    d["failed_count"] = d["failed_controls"].apply(lambda s: 0 if s == "None" else len(s.split(", ")))
    d = d.sort_values("compliance_score").reset_index(drop=True)
    cap = pd.DataFrame(caps)
    missing = [b[0] for b in BASELINE if b[0] not in d.columns]

    rate = chk.groupby(["control_id", "control_name"])["result"].apply(lambda s: (s == "Fail").mean() * 100)
    worst = rate.sort_values(ascending=False).head(3)
    metrics = {
        "Systems Assessed": f"{len(d)}",
        "Enterprise Compliance": f"{d['compliance_score'].mean():.1f} percent",
        "Non Compliant Systems": f"{int((d['compliance_status'] == 'Non Compliant').sum())}",
        "Failed Checks": f"{int((chk['result'] == 'Fail').sum())}",
        "Controls Checked": f"{len(assessed)}",
    }
    findings = [f"Enterprise weighted compliance is {d['compliance_score'].mean():.1f} percent against the approved baseline."]
    findings += [f"Control {cid} {cname} fails on {v:.0f} percent of systems." for (cid, cname), v in worst.items()]
    b = d.groupby("bureau")["compliance_score"].mean().sort_values()
    findings.append(f"Lowest scoring bureau is {b.index[0]} at {b.iloc[0]:.1f} percent.")
    if missing:
        findings.append(f"Settings not assessed because they were missing from the upload: {', '.join(missing)}.")
    recs = [
        "Close High priority corrective actions within 30 days and track them as POA and M items.",
        "Enforce the approved baseline through automated configuration management tooling.",
        "Require documented testing before any configuration change is approved, per CM-3.",
        "Publish bureau level compliance scores monthly to the CIO and bureau executives.",
        "Rescan every system after each change to keep monitoring continuous.",
    ]
    return {"results": d, "metrics": metrics, "findings": findings, "recommendations": recs, "checks": chk,
            "assessed": assessed,
            "extra": {"Corrective Action Plan": cap, "Control Check Detail": chk}}


def uc4_visuals(out):
    d, chk = out["results"], out["checks"]
    c1, c2 = st.columns(2)
    b = d.groupby("bureau", as_index=False)["compliance_score"].mean().sort_values("compliance_score")
    fig = px.bar(b, x="compliance_score", y="bureau", orientation="h", title="Bureau Level Compliance Score",
                 color_discrete_sequence=[BLUE], range_x=[0, 100])
    fig.add_vline(x=90, line_dash="dash", line_color="#2E7D32", annotation_text="Target 90")
    c1.plotly_chart(blue_layout(fig), width="stretch")
    r = chk.groupby("control_id")["result"].apply(lambda s: round((s == "Fail").mean() * 100, 1)).reset_index(name="fail_rate")
    fig = px.bar(r.sort_values("fail_rate"), x="fail_rate", y="control_id", orientation="h",
                 title="Failure Rate by NIST SP 800-53 Control (percent)", color_discrete_sequence=["#B00020"])
    c2.plotly_chart(blue_layout(fig), width="stretch")

    hm = chk.assign(p=(chk["result"] == "Pass") * 100).pivot_table(index="bureau", columns="control_id", values="p",
                                                                     aggfunc="mean").round(0)
    fig = px.imshow(hm, text_auto=True, color_continuous_scale="RdYlGn", zmin=0, zmax=100, aspect="auto",
                    title="Enterprise Compliance Heatmap (percent of systems passing)")
    st.plotly_chart(blue_layout(fig, 420), width="stretch")

    section("Configuration Change Impact Simulator")
    s1, s2, s3 = st.columns(3)
    sid = s1.selectbox("System", d["system_id"].tolist(), key="cfg_sys")
    opts = [b for b in BASELINE if b[0] in out["assessed"]]
    setting = s2.selectbox("Setting to change", [b[0] for b in opts], key="cfg_set")
    rule = [b for b in opts if b[0] == setting][0]
    row = d[d["system_id"] == sid].iloc[0].to_dict()
    new_val = s3.selectbox("Proposed value", rule[6], key="cfg_val")
    before = score_system(row, out["assessed"])
    row2 = dict(row)
    row2[setting] = new_val
    after = score_system(row2, out["assessed"])
    m1, m2, m3 = st.columns(3)
    m1.metric("Current value", str(row.get(setting)))
    m2.metric("Compliance before change", f"{before} percent")
    m3.metric("Compliance after change", f"{after} percent", delta=f"{after - before:+.1f}")
    verdict = "Approve. The change improves or keeps compliance." if after >= before else \
        "Reject or require risk acceptance. The change weakens the security baseline."
    st.markdown(f"<div class='note-box'><b>Change review recommendation:</b> {verdict} Control {rule[1]} "
                f"{rule[2]} requires {rule[3]} {rule[4]}.</div>", unsafe_allow_html=True)

    section("System Compliance Results")
    st.dataframe(d[["system_id", "system_name", "bureau", "location", "compliance_score", "compliance_status",
                    "failed_count", "failed_controls"]], width="stretch", height=300, hide_index=True)
    section("Corrective Action Plan")
    st.dataframe(out["extra"]["Corrective Action Plan"], width="stretch", height=300, hide_index=True)


# ===========================================================================
# USE CASE 5: Third-Party, Supply Chain and Mission Continuity
# ===========================================================================
MISSIONS = {
    "Diplomatic Communications": 4,
    "Emergency Evacuation Coordination": 2,
    "Security Operations": 8,
    "Consular Services": 24,
    "Financial Operations": 72,
    "HR and Personnel": 120,
    "Public Diplomacy": 168,
}
SERVICE_MISSIONS = {
    "Cloud Hosting": ["Consular Services", "Financial Operations", "Public Diplomacy"],
    "Network Equipment": ["Diplomatic Communications", "Security Operations", "Consular Services"],
    "Satellite Communications": ["Diplomatic Communications", "Emergency Evacuation Coordination"],
    "Software Development": ["Consular Services", "HR and Personnel"],
    "Help Desk Support": ["HR and Personnel", "Public Diplomacy"],
    "Visa Processing Platform": ["Consular Services"],
    "Physical Security Systems": ["Security Operations", "Emergency Evacuation Coordination"],
    "Data Center Operations": ["Financial Operations", "Diplomatic Communications", "HR and Personnel"],
    "Email and Collaboration": ["Diplomatic Communications", "Public Diplomacy", "HR and Personnel"],
    "Payroll Processing": ["Financial Operations", "HR and Personnel"],
}
VENDOR_PREFIX = ["Apex", "Meridian", "Harbor", "Summit", "Keystone", "Bluewater", "Ironclad", "Silverline",
                 "Northstar", "Clearpath", "Granite", "Beacon", "Liberty", "Pioneer", "Cobalt", "Evergreen",
                 "Atlas", "Sentinel", "Horizon", "Crescent"]
DATA_ACCESS = {"None": 1, "Low": 2, "Moderate": 3.5, "High": 5}
SCENARIO_MULT = {"Vendor Outage": 1.0, "Network Disruption": 1.5, "Compromised Supplier": 2.0}


@st.cache_data(show_spinner=False)
def uc5_synth(n=40, seed=41):
    rng = np.random.default_rng(seed)
    services = list(SERVICE_MISSIONS)
    rows = []
    for i in range(n):
        svc = services[i % len(services)]
        ms = SERVICE_MISSIONS[svc]
        rows.append({
            "vendor_id": f"V-{501 + i}",
            "vendor_name": f"{VENDOR_PREFIX[i % 20]} {svc.split()[0]} {'Group' if i >= 20 else 'Inc'}",
            "service_type": svc,
            "criticality": int(rng.choice([2, 3, 4, 5], p=[0.2, 0.3, 0.3, 0.2])),
            "data_access_level": rng.choice(list(DATA_ACCESS), p=[0.15, 0.3, 0.35, 0.2]),
            "security_assessment_score": int(np.clip(rng.normal(74, 14), 30, 99)),
            "days_since_assessment": int(rng.integers(30, 720)),
            "product_end_of_life": "Yes" if rng.random() < 0.18 else "No",
            "incidents_last_12_months": int(rng.choice([0, 0, 0, 1, 2, 3])),
            "sbom_provided": "Yes" if rng.random() < 0.55 else "No",
            "non_department_equipment": "Yes" if rng.random() < 0.1 else "No",
            "recovery_time_hours": int(rng.choice([2, 4, 8, 24, 48, 72])),
            "backup_tested": "Yes" if rng.random() < 0.6 else "No",
            "alternate_supplier": "Yes" if rng.random() < 0.45 else "No",
            "supported_missions": "; ".join(ms),
            "remediation_status": rng.choice(["Open", "In Progress", "Closed"], p=[0.35, 0.35, 0.3]),
            "open_findings": int(rng.integers(0, 6)),
        })
    return pd.DataFrame(rows)


def uc5_analyze(df):
    d = df.copy()
    score = num(d, "security_assessment_score", 70).clip(0, 100)
    inc = num(d, "incidents_last_12_months")
    eol = flag(d, "product_end_of_life")
    stale = num(d, "days_since_assessment", 0) > 365
    no_sbom = ~flag(d, "sbom_provided", True) if "sbom_provided" in d.columns else pd.Series(False, index=d.index)
    nde = flag(d, "non_department_equipment")
    lik_raw = (0.35 * (1 - score / 100) + 0.15 * (inc / 3).clip(0, 1) + 0.15 * eol + 0.10 * stale
               + 0.10 * no_sbom + 0.15 * nde).clip(0, 1)
    d["likelihood"] = (1 + (4 * lik_raw).round()).astype(int)
    crit = num(d, "criticality", 3).clip(1, 5)
    dav = text(d, "data_access_level", "Moderate").map(lambda x: DATA_ACCESS.get(x, 3))
    d["impact"] = (0.6 * crit + 0.4 * dav).round().clip(1, 5).astype(int)
    d["vendor_risk_score"] = d["likelihood"] * d["impact"]
    d["risk_rating"] = to_priority(d["vendor_risk_score"], [0, 3, 7, 11, 25], ["Low", "Medium", "High", "Critical"])

    def action(i):
        a = []
        if eol.iloc[i]:
            a.append("Replace end of life product")
        if nde.iloc[i]:
            a.append("Remove non Department network equipment from sensitive areas")
        if stale.iloc[i]:
            a.append("Perform new security assessment")
        if no_sbom.iloc[i]:
            a.append("Require software bill of materials")
        if score.iloc[i] < 60:
            a.append("Issue corrective action plan to vendor")
        if not flag(d, "alternate_supplier").iloc[i] and d["impact"].iloc[i] >= 4:
            a.append("Qualify an alternate supplier")
        return ". ".join(a) + "." if a else "Maintain standard monitoring."

    d["recommended_action"] = [action(i) for i in range(len(d))]
    d = d.sort_values("vendor_risk_score", ascending=False).reset_index(drop=True)

    # Mission continuity readiness
    dep = []
    for _, r in d.iterrows():
        for m in re.split(r"[;,|]", str(r.get("supported_missions", ""))):
            m = m.strip()
            if m:
                dep.append({"vendor_id": r["vendor_id"], "vendor_name": r["vendor_name"], "mission": m,
                            "backup": yes(pd.Series([r.get("backup_tested", "No")])).iloc[0],
                            "alt": yes(pd.Series([r.get("alternate_supplier", "No")])).iloc[0],
                            "rto": float(pd.to_numeric(r.get("recovery_time_hours", 24), errors="coerce") or 24)})
    dep = pd.DataFrame(dep)
    ready = []
    for m, g in dep.groupby("mission"):
        mtd = MISSIONS.get(m, 72)
        s = (100 * (0.4 * g["backup"] + 0.3 * g["alt"] + 0.3 * (g["rto"] <= mtd))).mean()
        ready.append({"mission": m, "max_tolerable_downtime_hours": mtd, "dependent_vendors": len(g),
                      "readiness_score": round(s, 1),
                      "readiness_status": "Ready" if s >= 70 else ("Partially Ready" if s >= 50 else "At Risk")})
    ready = pd.DataFrame(ready).sort_values("readiness_score")

    metrics = {
        "Vendors Assessed": f"{len(d)}",
        "Critical Vendors": f"{int((d['risk_rating'] == 'Critical').sum())}",
        "End of Life Products": f"{int(eol.sum())}",
        "Missions At Risk": f"{int((ready['readiness_status'] == 'At Risk').sum())}",
        "Open Remediation": f"{int(text(d, 'remediation_status').isin(['Open', 'In Progress']).sum())}",
    }
    findings = [
        f"{metrics['Critical Vendors']} vendors are rated Critical on the likelihood times impact matrix.",
        f"{metrics['End of Life Products']} vendors supply end of life products that no longer receive security fixes.",
        f"{int(nde.sum())} vendors have non Department network equipment in sensitive areas.",
        f"{int(stale.sum())} vendor security assessments are more than one year old.",
    ]
    if len(ready):
        findings.append(f"Least ready mission is {ready.iloc[0]['mission']} with readiness of {ready.iloc[0]['readiness_score']} percent.")
    recs = [
        "Replace end of life products supplied by Critical and High risk vendors first.",
        "Require a software bill of materials and annual security assessment in every contract.",
        "Qualify alternate suppliers for services supporting missions with downtime tolerance under 8 hours.",
        "Test backups and recovery procedures for every mission essential vendor twice a year.",
        "Inventory and remove any non Department network equipment from sensitive IT areas.",
    ]
    return {"results": d, "metrics": metrics, "findings": findings, "recommendations": recs, "deps": dep,
            "readiness": ready, "extra": {"Mission Continuity Readiness": ready}}


def uc5_visuals(out):
    d, dep, ready = out["results"], out["deps"], out["readiness"]
    c1, c2 = st.columns(2)
    grid = pd.crosstab(d["impact"], d["likelihood"]).reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5],
                                                             fill_value=0)
    risk_bg = np.array([[i * l for l in range(1, 6)] for i in [5, 4, 3, 2, 1]])
    fig = go.Figure(go.Heatmap(z=risk_bg, x=[f"L{i}" for i in range(1, 6)], y=[f"I{i}" for i in [5, 4, 3, 2, 1]],
                               colorscale=[[0, "#E3F2E5"], [0.35, "#FFF4D6"], [0.6, "#FDD9B5"], [1, "#F4B3BC"]],
                               showscale=False, text=grid.values, texttemplate="%{text} vendors",
                               hovertemplate="Likelihood %{x}, Impact %{y}<extra></extra>"))
    fig.update_layout(title="Vendor Risk Heatmap (Likelihood by Impact)", xaxis_title="Likelihood",
                      yaxis_title="Impact")
    fig.update_yaxes(autorange="reversed")
    c1.plotly_chart(blue_layout(fig), width="stretch")
    fig = px.bar(ready, x="readiness_score", y="mission", orientation="h", color="readiness_status",
                 color_discrete_map={"Ready": "#2E7D32", "Partially Ready": "#F2B705", "At Risk": "#B00020"},
                 title="Mission Continuity Readiness Score", range_x=[0, 100])
    c2.plotly_chart(blue_layout(fig), width="stretch")

    section("Disruption Scenario Simulation")
    s1, s2 = st.columns([1, 2])
    scen = s1.selectbox("Scenario type", list(SCENARIO_MULT), key="sc_type")
    default = d["vendor_id"].head(2).tolist()
    sel = s1.multiselect("Disrupted vendors", d["vendor_id"].tolist(), default=default, key="sc_vendors",
                         format_func=lambda v: f"{v} {d.loc[d['vendor_id'] == v, 'vendor_name'].iloc[0]}")
    impacted = dep[dep["vendor_id"].isin(sel)].copy()
    rows = []
    if not impacted.empty:
        impacted["downtime"] = (impacted["rto"] * np.where(impacted["alt"], 0.5, 1.0)
                                * np.where(impacted["backup"], 0.75, 1.25) * SCENARIO_MULT[scen])
        for m, g in impacted.groupby("mission"):
            mtd = MISSIONS.get(m, 72)
            dtm = round(g["downtime"].max(), 1)
            rows.append({"mission": m, "disrupted_vendors": ", ".join(g["vendor_id"]),
                         "estimated_downtime_hours": dtm, "max_tolerable_downtime_hours": mtd,
                         "mission_impact": "MTD Exceeded" if dtm > mtd else "Within Tolerance"})
    sim = pd.DataFrame(rows)
    out["simulation"] = sim

    G = nx.Graph()
    for _, r in dep.iterrows():
        G.add_edge(r["vendor_id"], r["mission"])
    pos = nx.spring_layout(G, seed=4, k=0.6)
    ex, ey = [], []
    for a, b in G.edges():
        ex += [pos[a][0], pos[b][0], None]
        ey += [pos[a][1], pos[b][1], None]
    fig = go.Figure(go.Scatter(x=ex, y=ey, mode="lines", line=dict(color="#C9D4EA", width=1), hoverinfo="none",
                               showlegend=False))
    imp_missions = set(sim["mission"]) if not sim.empty else set()
    exceeded = set(sim.loc[sim["mission_impact"] == "MTD Exceeded", "mission"]) if not sim.empty else set()
    for kind in ["vendor", "mission"]:
        nodes = [n for n in G.nodes() if (n in MISSIONS or n in set(dep["mission"])) == (kind == "mission")]
        colr = []
        for n_ in nodes:
            if kind == "vendor":
                colr.append("#B00020" if n_ in sel else "#9DB9F2")
            else:
                colr.append("#B00020" if n_ in exceeded else ("#E8710A" if n_ in imp_missions else BLUE))
        fig.add_trace(go.Scatter(
            x=[pos[n_][0] for n_ in nodes], y=[pos[n_][1] for n_ in nodes],
            mode="markers+text" if kind == "mission" else "markers",
            text=nodes, textposition="top center", hovertext=nodes, hoverinfo="text",
            marker=dict(size=22 if kind == "mission" else 11, color=colr,
                        symbol="square" if kind == "mission" else "circle", line=dict(width=1, color="white")),
            name="Mission function" if kind == "mission" else "Vendor"))
    fig.update_layout(title="Vendor to Mission Dependency Network (red equals disrupted or MTD exceeded)",
                      showlegend=True, xaxis=dict(visible=False), yaxis=dict(visible=False))
    s2.plotly_chart(blue_layout(fig, 440), width="stretch")
    if not sim.empty:
        st.dataframe(sim, width="stretch", hide_index=True)
    else:
        st.info("Select at least one vendor to simulate a disruption.")

    section("Vendor Risk Register")
    cols = ["vendor_id", "vendor_name", "service_type", "criticality", "data_access_level",
            "security_assessment_score", "product_end_of_life", "likelihood", "impact", "vendor_risk_score",
            "risk_rating", "remediation_status", "recommended_action"]
    st.dataframe(d[[c for c in cols if c in d.columns]], width="stretch", height=320, hide_index=True)


# ===========================================================================
# Use case catalog: explanations, formulas, fields, diagrams
# ===========================================================================
USE_CASES = [
    {
        "key": "uc1",
        "title": "Use Case 1: AI-Based Vulnerability & Enterprise Asset Risk Management",
        "short": "Asset and Vulnerability Management",
        "priority": "Very high priority",
        "gap": "Incomplete asset visibility, outdated hardware and software, and ineffective tracking and "
               "remediation of vulnerabilities.",
        "context": "GAO previously identified unsupported systems and weaknesses in asset inventory and vulnerability "
                   "monitoring at State. The FY2026 OIG audit also identified ineffective vulnerability remediation "
                   "processes. When the organization cannot see every asset, it cannot patch it, and unsupported "
                   "operating systems stay exposed to known exploits across worldwide posts.",
        "approach": [
            "Ingest the asset inventory with vulnerability scan results in CSV, Excel or JSON.",
            "Flag end of life operating systems, unpatched software and missing endpoint security controls.",
            "Combine CVSS severity, asset criticality, internet exposure, lifecycle status and vulnerability age into one risk score.",
            "Assign a remediation priority and a due date from the priority service level.",
            "Track every item as Open, Overdue or Resolved and recommend the specific fix.",
        ],
        "formula": (
            "S = CVSS score / 10                       (severity factor, 0 to 1)\n"
            "C = asset criticality / 5                 (criticality factor, 0.2 to 1)\n"
            "E = 1.0 if internet facing, else 0.4      (exposure factor)\n"
            "L = 1.0 if operating system is end of life, else 0   (lifecycle factor)\n"
            "A = minimum(days open / 90, 1)            (age factor)\n"
            "M = 1.0 if endpoint detection agent missing, else 0  (control gap factor)\n\n"
            "Risk Score = 100 x (0.35 S + 0.25 C + 0.15 E + 0.10 L + 0.10 A + 0.05 M)\n\n"
            "Priority:  Critical 65 to 100 (fix in 7 days)   High 55 to 64 (15 days)\n"
            "           Medium 45 to 54 (30 days)            Low below 45 (90 days)\n"
            "Overdue when days open is greater than the priority service level."
        ),
        "fields": [
            ("asset_id", "Text", "Yes", "Unique asset identifier", "Tracking"),
            ("hostname", "Text", "Yes", "System host name", "Reporting"),
            ("operating_system", "Text", "Yes", "Installed operating system and version", "L"),
            ("cvss_score", "Number 0 to 10", "Yes", "CVSS base score of the vulnerability", "S"),
            ("asset_criticality", "Integer 1 to 5", "Yes", "Mission importance of the asset", "C"),
            ("internet_facing", "Yes or No", "Yes", "Asset reachable from the internet", "E"),
            ("days_open", "Integer", "Yes", "Days since the vulnerability was found", "A and overdue"),
            ("os_end_of_life", "Yes or No", "No", "Operating system no longer supported", "L"),
            ("edr_installed", "Yes or No", "No", "Endpoint detection agent present", "M"),
            ("patch_available", "Yes or No", "No", "Vendor patch released", "Recommendation"),
            ("cve_id, software, bureau, location, asset_type, status", "Text", "No",
             "Context, grouping and tracking fields", "Dashboards"),
        ],
        "required": ["asset_id", "hostname", "operating_system", "cvss_score", "asset_criticality",
                     "internet_facing", "days_open"],
        "diagram": dot_flow(
            [("a", "Asset Inventory and\\nScan Results", "input"), ("b", "Validate and\\nNormalize Fields", "process"),
             ("c", "Lifecycle Check\\nEnd of Life OS", "process"), ("d", "Control Check\\nEDR and Patch", "process"),
             ("e", "Risk Score\\nS C E L A M", "process"), ("f", "Priority\\nThreshold", "decision"),
             ("g", "Critical or High\\n7 to 15 day SLA", "risk"), ("h", "Medium or Low\\n30 to 90 day SLA", "process"),
             ("i", "Remediation Tracker\\nOpen Overdue Resolved", "process"),
             ("j", "Dashboard and\\nReports", "output")],
            [("a", "b"), ("b", "c"), ("b", "d"), ("c", "e"), ("d", "e"), ("e", "f"), ("f", "g", "score 55 plus"),
             ("f", "h", "below 55"), ("g", "i"), ("h", "i"), ("i", "j")]),
        "synth": uc1_synth, "n_default": 150, "n_range": (50, 1000),
        "analyze": uc1_analyze, "visuals": uc1_visuals,
        "report_cols": ["asset_id", "hostname", "operating_system", "cvss_score", "risk_score", "priority",
                        "tracking_status", "recommended_action"],
    },
    {
        "key": "uc2",
        "title": "Use Case 2: Zero Trust Identity & Access Management (IAM)",
        "short": "Zero Trust and IAM",
        "priority": "Very high priority",
        "gap": "Excessive user privileges, inactive accounts, inconsistent access reviews, and potentially "
               "inappropriate access to sensitive information.",
        "context": "The State Department FY2026 OIG reporting identified identity and access management weaknesses. "
                   "OIG also reported risks involving generally accessible information in Microsoft 365 "
                   "collaboration environments. Over privileged and dormant accounts are a primary path for "
                   "attackers to reach sensitive diplomatic information.",
        "approach": [
            "Load user, role and permission records.",
            "Compare each user's assigned permissions to the permissions required by the job role.",
            "Flag inactive accounts, missing MFA, overdue access reviews and segregation of duties conflicts.",
            "Score access risk and simulate a Zero Trust decision for each access request context.",
            "Produce least privilege recommendations and a user access certification report.",
        ],
        "formula": (
            "I = 1 if last login days greater than 90, else 0     (inactive)\n"
            "X = count of assigned permissions not required by job role   (excess)\n"
            "D = count of segregation of duties conflict pairs held       (duties)\n"
            "F = 1 if MFA not enabled          R = 1 if access review older than 365 days\n"
            "P = 1 if account is privileged\n\n"
            "Access Risk Score = minimum(100, 25 I + 8 X + 20 D + 15 F + 10 R + 10 P)\n"
            "Risk Level: High 45 plus   Medium 20 to 44   Low below 20\n\n"
            "Zero Trust Score = 100 minus 30 (no MFA) minus 25 (non compliant device)\n"
            "                   minus location penalty (Domestic 0, Overseas Post 10, Unknown Network 35)\n"
            "                   minus sensitivity penalty (Low 0, Moderate 10, High 20) minus 15 (inactive)\n"
            "Decision: Allow 70 plus   Allow with Step Up MFA 50 to 69   Deny below 50\n\n"
            "Duties conflict pairs: Create Vendor with Approve Payment, Create Purchase Order with Approve Payment,\n"
            "Request Access with Approve Access, Develop Code with Deploy Production,\n"
            "Create User with Delete Audit Logs, Admin Servers with Delete Audit Logs."
        ),
        "fields": [
            ("user_id", "Text", "Yes", "Unique account identifier", "Tracking"),
            ("job_role", "Text", "Yes", "Job role used to look up required permissions", "X"),
            ("account_type", "Standard, Privileged or Service", "Yes", "Account class", "P"),
            ("last_login_days", "Integer", "Yes", "Days since last successful login", "I"),
            ("mfa_enabled", "Yes or No", "Yes", "Multifactor authentication enrolled", "F"),
            ("assigned_permissions", "Text list separated by semicolons", "Yes", "Entitlements held", "X and D"),
            ("required_permissions", "Text list", "No", "Overrides the built in role template", "X"),
            ("last_access_review_days", "Integer", "No", "Days since last certification", "R"),
            ("device_compliant", "Yes or No", "No", "Device meets security policy", "Zero Trust"),
            ("login_location", "Domestic, Overseas Post or Unknown Network", "No", "Request origin", "Zero Trust"),
            ("resource_sensitivity", "Low, Moderate or High", "No", "Sensitivity of requested data", "Zero Trust"),
        ],
        "required": ["user_id", "job_role", "account_type", "last_login_days", "mfa_enabled", "assigned_permissions"],
        "diagram": dot_flow(
            [("a", "User Role and\\nPermission Records", "input"), ("b", "Role Template\\nRequired Access", "process"),
             ("c", "Excess Privilege\\nCheck", "process"), ("d", "Duties Conflict\\nCheck", "process"),
             ("e", "Inactive and MFA\\nCheck", "process"), ("f", "Access Risk\\nScore", "process"),
             ("g", "Zero Trust Policy\\nEngine", "decision"), ("h", "Allow", "output"),
             ("i", "Step Up MFA", "process"), ("j", "Deny", "risk"),
             ("k", "Certification Report\\nCertify Modify Revoke", "output")],
            [("a", "b"), ("b", "c"), ("a", "d"), ("a", "e"), ("c", "f"), ("d", "f"), ("e", "f"), ("f", "g"),
             ("g", "h", "70 plus"), ("g", "i", "50 to 69"), ("g", "j", "below 50"), ("f", "k")]),
        "synth": uc2_synth, "n_default": 200, "n_range": (50, 2000),
        "analyze": uc2_analyze, "visuals": uc2_visuals,
        "report_cols": ["user_id", "job_role", "account_type", "access_risk_score", "risk_level",
                        "zero_trust_decision", "certification_action", "least_privilege_recommendation"],
    },
    {
        "key": "uc3",
        "title": "Use Case 3: Intelligent SIEM/SOAR & Cyber Incident Response",
        "short": "SIEM / SOAR Incident Response",
        "priority": "Very high priority",
        "gap": "Security events may be distributed across multiple systems, making it difficult to correlate "
               "events, identify suspicious behavior, and coordinate incident response.",
        "context": "GAO identified incomplete incident response processes and deficiencies in State's continuous "
                   "monitoring and supporting infrastructure. Without correlation, a failed login on a VPN, a large "
                   "download in an application and an outbound firewall transfer look like three unrelated events "
                   "instead of one account compromise.",
        "approach": [
            "Load firewall, authentication, endpoint and application logs into one timeline.",
            "Classify events with regular expressions when only free text messages exist.",
            "Run rule based detections for brute force, impossible travel, exfiltration, malware, port scans and off hours privileged use.",
            "Run an Isolation Forest model on per user behavior to find anomalies rules miss.",
            "Correlate indicators by user or IP into incidents, score severity, and attach the response playbook.",
        ],
        "formula": (
            "Detection rules\n"
            "  Brute Force Login            5 or more failures in 15 minutes          weight 30\n"
            "  Brute Force then Success     success within 30 minutes of failures     weight 20\n"
            "  Impossible Travel            successful logins from 2 countries within 2 hours   weight 35\n"
            "  Data Exfiltration            bytes out greater than threshold T        weight 50\n"
            "                               T = maximum(100, minimum(500 MB, mean + 3 standard deviations))\n"
            "  Malware Detected             endpoint malware alert                    weight 35\n"
            "  Command and Control Beacon   5 or more connections to one external IP in 60 minutes   weight 25\n"
            "  Port Scan                    20 or more denied connections from one IP weight 20\n"
            "  Off Hours Privileged Login   privileged login between 22:00 and 05:00  weight 15\n"
            "  Machine Learning Anomaly     Isolation Forest outlier on user behavior weight 10\n\n"
            "Incident Severity Score = minimum(100, sum of indicator weights + 10 x (distinct log sources minus 1))\n"
            "Severity: Critical 80 plus   High 60 to 79   Medium 40 to 59   Low below 40\n\n"
            "Isolation Forest features per user: event count, failures, distinct countries,\n"
            "distinct hosts, total MB sent, share of off hours activity (contamination 0.08)."
        ),
        "fields": [
            ("timestamp", "Date time", "Yes", "Event time", "Windows and timeline"),
            ("log_source", "Firewall, Authentication, Endpoint or Application", "Yes", "Originating system", "Correlation bonus"),
            ("user", "Text", "Yes", "Account name, or unknown", "Entity"),
            ("event_type", "Text", "Yes or message", "Login Success, Login Failure, Malware Detected, Connection Denied and others", "Rules"),
            ("message", "Text", "No", "Raw log text parsed with regex when event type missing", "Classification"),
            ("src_ip, dest_ip", "IP address", "No", "Source and destination", "Port scan and entity"),
            ("country", "Text", "No", "Geolocation of the login", "Impossible travel"),
            ("bytes_out_mb", "Number", "No", "Data sent outbound in MB", "Exfiltration"),
            ("privileged", "Yes or No", "No", "Privileged session", "Off hours rule"),
            ("host, status", "Text", "No", "Host name and outcome", "Evidence"),
        ],
        "required": ["timestamp", "log_source", "user"],
        "diagram": dot_flow(
            [("a", "Firewall Logs", "input"), ("b", "Authentication Logs", "input"), ("c", "Endpoint Logs", "input"),
             ("d", "Application Logs", "input"), ("e", "Normalize and\\nRegex Classify", "process"),
             ("f", "Rule Based\\nDetections", "process"), ("g", "Isolation Forest\\nBehavior Model", "process"),
             ("h", "Correlate by\\nUser or IP", "process"), ("i", "Severity\\nScore", "decision"),
             ("j", "SOAR Playbook\\nContain Eradicate Recover", "risk"), ("k", "Incident Timeline\\nand Report", "output")],
            [("a", "e"), ("b", "e"), ("c", "e"), ("d", "e"), ("e", "f"), ("e", "g"), ("f", "h"), ("g", "h"),
             ("h", "i"), ("i", "j", "Critical or High"), ("i", "k", "all incidents"), ("j", "k")]),
        "synth": uc3_synth, "n_default": 1200, "n_range": (300, 10000),
        "analyze": uc3_analyze, "visuals": uc3_visuals,
        "report_cols": ["incident_id", "entity", "severity", "severity_score", "indicators", "log_sources",
                        "recommended_playbook"],
    },
    {
        "key": "uc4",
        "title": "Use Case 4: Security Configuration, Compliance & Continuous Monitoring",
        "short": "Configuration and Compliance",
        "priority": "High priority",
        "gap": "Inconsistent security configurations across bureaus, systems and overseas posts; insufficient "
               "validation of changes; and incomplete security control monitoring.",
        "context": "The State Department OIG has identified deficiencies in configuration management and testing "
                   "changes before approval. GAO also reported challenges with IT oversight and communication between "
                   "central IT and bureaus. Configuration drift silently undoes security controls that were already "
                   "paid for.",
        "approach": [
            "Load system configuration exports in CSV, Excel or JSON.",
            "Compare every setting to the approved security baseline.",
            "Map each setting to its NIST SP 800-53 control and weight it by importance.",
            "Score compliance per system, bureau and enterprise, and simulate proposed changes before approval.",
            "Generate a corrective action plan with priorities and target dates.",
        ],
        "formula": (
            "Check result = Pass when the current value meets the baseline rule, else Fail\n\n"
            "Compliance Score = 100 x sum(weight x Pass) / sum(weight)\n"
            "Status: Compliant 90 plus   Partially Compliant 70 to 89   Non Compliant below 70\n\n"
            "Baseline rules (setting, NIST control, rule, weight)\n"
            "  password_min_length          IA-5   at least 14        2\n"
            "  mfa_required                 IA-2   Yes                3\n"
            "  audit_logging                AU-2   Enabled            3\n"
            "  encryption_at_rest           SC-28  Yes                3\n"
            "  tls_min_version              SC-8   at least 1.2       3\n"
            "  session_timeout_minutes      AC-12  at most 15         1\n"
            "  auto_patching                SI-2   Enabled            3\n"
            "  host_firewall                SC-7   Enabled            2\n"
            "  usb_storage_blocked          MP-7   Yes                1\n"
            "  login_banner                 AC-8   Yes                1\n"
            "  change_tested_before_approval CM-3  Yes                2\n\n"
            "Corrective action priority: weight 3 High (30 days), 2 Moderate (60 days), 1 Low (90 days)\n"
            "Change impact = Compliance after proposed change minus Compliance before change"
        ),
        "fields": [
            ("system_id", "Text", "Yes", "Unique system identifier", "Tracking"),
            ("bureau", "Text", "Yes", "Owning bureau", "Bureau dashboard"),
            ("system_name, location, system_type", "Text", "No", "Context fields", "Reporting"),
            ("password_min_length", "Integer", "Recommended", "Minimum password length", "IA-5"),
            ("mfa_required", "Yes or No", "Recommended", "MFA enforced", "IA-2"),
            ("audit_logging", "Enabled or Disabled", "Recommended", "Audit logging on", "AU-2"),
            ("encryption_at_rest", "Yes or No", "Recommended", "Data at rest encrypted", "SC-28"),
            ("tls_min_version", "Number", "Recommended", "Lowest TLS version accepted", "SC-8"),
            ("session_timeout_minutes", "Integer", "Recommended", "Idle session timeout", "AC-12"),
            ("auto_patching, host_firewall", "Enabled or Disabled", "Recommended", "Patching and firewall state", "SI-2, SC-7"),
            ("usb_storage_blocked, login_banner, change_tested_before_approval", "Yes or No", "Recommended",
             "Media, banner and change control", "MP-7, AC-8, CM-3"),
        ],
        "required": ["system_id", "bureau"],
        "diagram": dot_flow(
            [("a", "System Configuration\\nExports", "input"), ("b", "Approved Security\\nBaseline", "input"),
             ("c", "Parse CSV Excel\\nJSON", "process"), ("d", "Rule Engine\\nCompare Settings", "process"),
             ("e", "NIST SP 800-53\\nControl Mapping", "process"), ("f", "Weighted\\nCompliance Score", "process"),
             ("g", "Proposed Change\\nSimulator", "decision"), ("h", "Corrective Action\\nPlan", "risk"),
             ("i", "Bureau and Enterprise\\nDashboards", "output")],
            [("a", "c"), ("c", "d"), ("b", "d"), ("d", "e"), ("e", "f"), ("f", "g"), ("g", "f", "rescore"),
             ("f", "h", "failed checks"), ("f", "i"), ("h", "i")]),
        "synth": uc4_synth, "n_default": 60, "n_range": (20, 500),
        "analyze": uc4_analyze, "visuals": uc4_visuals,
        "report_cols": ["system_id", "system_name", "bureau", "compliance_score", "compliance_status",
                        "failed_count", "failed_controls"],
    },
    {
        "key": "uc5",
        "title": "Use Case 5: Third-Party Risk, Supply Chain Security & Mission Continuity",
        "short": "Supply Chain and Continuity",
        "priority": "High priority",
        "gap": "Risks from external vendors, unsupported technology, non-enterprise network devices, and inadequate "
               "contingency planning can affect sensitive information and overseas mission operations.",
        "context": "State OIG reporting has identified supply chain risk management and contingency planning "
                   "weaknesses. It has also reported concerns about non Department owned network equipment in "
                   "sensitive IT areas at an overseas mission. A single compromised or failed supplier can stop "
                   "consular services or diplomatic communications at many posts at once.",
        "approach": [
            "Load the vendor and technology inventory with assessment results.",
            "Score likelihood from assessment results, incidents, end of life products, missing SBOM and non Department equipment.",
            "Score impact from vendor criticality and data access level and plot the risk heatmap.",
            "Map vendors to mission functions in a dependency network.",
            "Simulate outages, compromised suppliers or network disruption and compare downtime to mission tolerance.",
        ],
        "formula": (
            "Likelihood raw = 0.35 x (1 minus assessment score / 100) + 0.15 x minimum(incidents / 3, 1)\n"
            "               + 0.15 x end of life + 0.10 x assessment older than 365 days\n"
            "               + 0.10 x no SBOM + 0.15 x non Department equipment\n"
            "Likelihood (1 to 5) = 1 + round(4 x Likelihood raw)\n"
            "Impact (1 to 5) = round(0.6 x criticality + 0.4 x data access value)\n"
            "                  data access value: None 1, Low 2, Moderate 3.5, High 5\n\n"
            "Vendor Risk Score = Likelihood x Impact   (1 to 25)\n"
            "Rating: Critical 12 plus   High 8 to 11   Medium 4 to 7   Low below 4\n\n"
            "Mission Readiness = average over dependent vendors of\n"
            "   100 x (0.4 x backup tested + 0.3 x alternate supplier + 0.3 x (recovery time at most MTD))\n"
            "Scenario downtime = recovery time x (0.5 if alternate supplier else 1)\n"
            "                    x (0.75 if backup tested else 1.25) x scenario factor\n"
            "Scenario factor: Vendor Outage 1.0, Network Disruption 1.5, Compromised Supplier 2.0\n"
            "Mission impact = MTD Exceeded when scenario downtime is greater than maximum tolerable downtime"
        ),
        "fields": [
            ("vendor_id, vendor_name", "Text", "Yes", "Vendor identity", "Tracking"),
            ("criticality", "Integer 1 to 5", "Yes", "Importance of the service", "Impact"),
            ("security_assessment_score", "Number 0 to 100", "Yes", "Latest assessment result", "Likelihood"),
            ("data_access_level", "None, Low, Moderate or High", "Yes", "Access to Department data", "Impact"),
            ("supported_missions", "Text list separated by semicolons", "Yes", "Mission functions supported", "Network and continuity"),
            ("incidents_last_12_months", "Integer", "No", "Security incidents reported", "Likelihood"),
            ("product_end_of_life, sbom_provided, non_department_equipment", "Yes or No", "No",
             "Product and equipment risk flags", "Likelihood"),
            ("days_since_assessment", "Integer", "No", "Assessment age", "Likelihood"),
            ("recovery_time_hours, backup_tested, alternate_supplier", "Number and Yes or No", "No",
             "Recovery capability", "Readiness and simulation"),
            ("service_type, remediation_status, open_findings", "Text and Integer", "No", "Tracking context", "Dashboards"),
        ],
        "required": ["vendor_id", "vendor_name", "criticality", "security_assessment_score", "data_access_level",
                     "supported_missions"],
        "diagram": dot_flow(
            [("a", "Vendor and Technology\\nInventory", "input"), ("b", "Likelihood\\nScoring", "process"),
             ("c", "Impact\\nScoring", "process"), ("d", "Risk Heatmap\\nL x I", "process"),
             ("e", "Vendor to Mission\\nDependency Graph", "process"), ("f", "Disruption\\nScenario", "decision"),
             ("g", "Downtime versus\\nMax Tolerable Downtime", "process"), ("h", "MTD Exceeded\\nContinuity Action", "risk"),
             ("i", "Vendor Risk Register\\nand Continuity Report", "output")],
            [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"), ("a", "e"), ("e", "f"), ("f", "g"),
             ("g", "h", "exceeded"), ("g", "i", "within tolerance"), ("d", "i"), ("h", "i")]),
        "synth": uc5_synth, "n_default": 40, "n_range": (10, 300),
        "analyze": uc5_analyze, "visuals": uc5_visuals,
        "report_cols": ["vendor_id", "vendor_name", "service_type", "likelihood", "impact", "vendor_risk_score",
                        "risk_rating", "recommended_action"],
    },
]


# ---------------------------------------------------------------------------
# Report builders: PDF, Word, Text, CSV
# ---------------------------------------------------------------------------
def report_content(uc, out, source_label):
    return {
        "title": uc["title"],
        "meta": f"Generated {dt.datetime.now():%Y-%m-%d %H:%M}   Data source: {source_label}",
        "sections": [
            ("Security Gap", [uc["gap"], uc["context"]]),
            ("How the Gap Is Handled", uc["approach"]),
            ("Key Metrics", [f"{k}: {v}" for k, v in out["metrics"].items()]),
            ("Key Findings", out["findings"]),
            ("Recommended Mitigations", out["recommendations"]),
        ],
        "formula": uc["formula"],
        "table": out["results"][[c for c in uc["report_cols"] if c in out["results"].columns]].head(25),
    }


def fmt_cell(v):
    if isinstance(v, float):
        return f"{v:.1f}"
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d %H:%M")
    return str(v)


def build_pdf(rc):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(letter), leftMargin=0.5 * inch, rightMargin=0.5 * inch,
                            topMargin=0.5 * inch, bottomMargin=0.5 * inch)
    ss = getSampleStyleSheet()
    blue = colors.HexColor(BLUE)
    h_app = ParagraphStyle("app", parent=ss["Title"], textColor=blue, fontSize=18, alignment=0, spaceAfter=2)
    h_sub = ParagraphStyle("sub", parent=ss["Normal"], textColor=blue, fontName="Helvetica-Bold", fontSize=11)
    h_uc = ParagraphStyle("uc", parent=ss["Heading2"], textColor=blue, fontSize=14, spaceBefore=10)
    h_sec = ParagraphStyle("sec", parent=ss["Heading3"], textColor=blue, fontSize=11.5, spaceBefore=8)
    body = ParagraphStyle("body", parent=ss["Normal"], fontSize=10.5, leading=14)
    mono = ParagraphStyle("mono", parent=ss["Code"], fontSize=8.3, leading=10.5, backColor=colors.HexColor(LIGHT_BLUE),
                          borderPadding=6)
    cell = ParagraphStyle("cell", parent=ss["Normal"], fontSize=7.6, leading=9.2)
    story = [Paragraph(APP_TITLE, h_app), Paragraph(escape(APP_SUBTITLE), h_sub),
             Paragraph(escape(rc["title"]), h_uc), Paragraph(escape(rc["meta"]), body)]
    for head, items in rc["sections"]:
        story.append(Paragraph(head, h_sec))
        for it in items:
            story.append(Paragraph(escape(str(it)), body))
    story.append(Paragraph("Formula and Scoring Method", h_sec))
    story.append(Paragraph(escape(rc["formula"]).replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;"), mono))
    story.append(Paragraph("Top Prioritized Results", h_sec))
    t = rc["table"]
    data = [[Paragraph(f"<b>{escape(c)}</b>", cell) for c in t.columns]]
    for _, r in t.iterrows():
        data.append([Paragraph(escape(fmt_cell(v)), cell) for v in r.values])
    widths = [10 * inch / len(t.columns)] * len(t.columns)
    if t.columns[-1] in ("recommended_action", "least_privilege_recommendation", "recommended_playbook", "failed_controls"):
        w = 10 * inch * 0.32
        widths = [(10 * inch - w) / (len(t.columns) - 1)] * (len(t.columns) - 1) + [w]
    tbl = Table(data, colWidths=widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(LIGHT_BLUE)),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C4DC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 8))
    story.append(Paragraph("Synthetic and unclassified demonstration output. Production use requires integration with "
                           "authorized enterprise security platforms.", body))
    doc.build(story)
    return buf.getvalue()


def build_docx(rc):
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, m, Inches(0.6))
    rgb = RGBColor(0x0B, 0x3D, 0x91)

    def para(txt, size=11, bold=False, color=None, font=None):
        p = doc.add_paragraph()
        r = p.add_run(txt)
        r.font.size = Pt(size)
        r.bold = bold
        if color:
            r.font.color.rgb = color
        if font:
            r.font.name = font
        return p

    para(APP_TITLE, 20, True, rgb)
    para(APP_SUBTITLE, 12, True, rgb)
    para(rc["title"], 15, True, rgb)
    para(rc["meta"], 10)
    for head, items in rc["sections"]:
        para(head, 13, True, rgb)
        for it in items:
            doc.add_paragraph(str(it), style="List Bullet")
    para("Formula and Scoring Method", 13, True, rgb)
    para(rc["formula"], 8.5, font="Consolas")
    para("Top Prioritized Results", 13, True, rgb)
    t = rc["table"]
    table = doc.add_table(rows=1, cols=len(t.columns))
    table.style = "Light Grid Accent 1"
    for i, c in enumerate(t.columns):
        table.rows[0].cells[i].text = c
    for _, r in t.iterrows():
        cells = table.add_row().cells
        for i, v in enumerate(r.values):
            cells[i].text = fmt_cell(v)
    for row in table.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8)
    para("Synthetic and unclassified demonstration output.", 9)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_text(rc, full_df):
    lines = [APP_TITLE, APP_SUBTITLE, "=" * 90, rc["title"], rc["meta"], ""]
    for head, items in rc["sections"]:
        lines += [head.upper(), "-" * len(head)]
        lines += [f"  {i + 1}. {it}" for i, it in enumerate(items)]
        lines.append("")
    lines += ["FORMULA AND SCORING METHOD", "-" * 26, rc["formula"], "", "TOP PRIORITIZED RESULTS", "-" * 23]
    lines.append(rc["table"].to_string(index=False, max_colwidth=60))
    lines += ["", f"Full result set: {len(full_df)} records (see CSV export).",
              "Synthetic and unclassified demonstration output."]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Page renderers
# ---------------------------------------------------------------------------
def render_header():
    st.markdown(f"<div class='knet-header'><div class='knet-title'>{APP_TITLE}</div>"
                f"<div class='knet-sub'>{APP_SUBTITLE}</div></div>", unsafe_allow_html=True)


def render_use_case(uc, source, uploaded, n, seed):
    st.markdown(f"<div class='uc-title'>{uc['title']}</div><span class='prio-tag'>{uc['priority']}</span>",
                unsafe_allow_html=True)

    df, source_label = None, ""
    if source == "Synthetic demonstration data":
        df = uc["synth"](n, seed)
        source_label = f"Synthetic demonstration data ({len(df)} records, seed {seed})"
    elif uploaded is not None:
        try:
            df = read_uploaded(uploaded)
            missing = [c for c in uc["required"] if c not in df.columns]
            if uc["key"] == "uc3" and "event_type" not in df.columns and "message" not in df.columns:
                missing.append("event_type or message")
            if missing:
                st.error("The uploaded file is missing required fields: " + ", ".join(missing) +
                         ". Download the template from the sidebar to see the expected layout.")
                df = None
            else:
                source_label = f"Uploaded file {uploaded.name} ({len(df)} records)"
        except Exception as e:
            st.error(f"Could not read the uploaded file: {e}")
            df = None

    out = None
    if df is not None:
        try:
            out = uc["analyze"](df)
        except Exception as e:
            st.error(f"Analysis failed on this data: {e}")

    tabs = st.tabs(["Gap Explanation", "Formula and Fields", "Handling Diagram", "Data and Analysis", "Export Results"])

    with tabs[0]:
        section("Security Gap")
        st.markdown(f"<div class='note-box'>{uc['gap']}</div>", unsafe_allow_html=True)
        section("Why It Matters")
        st.write(uc["context"])
        section("How the Application Handles This Gap")
        for i, step in enumerate(uc["approach"], 1):
            st.markdown(f"**Step {i}.** {step}")
        st.caption("These are potential security gaps based on common federal cybersecurity challenges and public "
                   "GAO and OIG reporting, not claims that each vulnerability currently exists.")

    with tabs[1]:
        section("Scoring Formula")
        st.markdown(f"<div class='formula-box'>{escape(uc['formula'])}</div>", unsafe_allow_html=True)
        section("Fields Used")
        fields = pd.DataFrame(uc["fields"], columns=["Field", "Data Type", "Required", "Description", "Used In"])
        st.dataframe(fields, width="stretch", hide_index=True)
        st.caption("Column names are matched without regard to case or spacing. Supported upload formats: CSV, "
                   "Excel and JSON.")

    with tabs[2]:
        section("Gap Handling Workflow")
        st.graphviz_chart(uc["diagram"], width="stretch")
        st.caption("Light blue folders are inputs, white boxes are processing steps, yellow diamonds are decision "
                   "points, red boxes are high risk paths and dark blue boxes are outputs.")

    with tabs[3]:
        if out is None:
            st.info("Select synthetic data or upload a valid file in the sidebar to run the analysis.")
        else:
            st.caption(source_label)
            metric_row(out["metrics"])
            section("Key Findings")
            for f in out["findings"]:
                st.markdown(f"- {f}")
            uc["visuals"](out)
            with st.expander("View input data"):
                st.dataframe(df, width="stretch", height=280, hide_index=True)

    with tabs[4]:
        if out is None:
            st.info("Run an analysis first. Exports become available once results exist.")
        else:
            section("Download Final Results")
            rc = report_content(uc, out, source_label)
            base = f"knet_{uc['key']}_{uc['short'].lower().replace(' ', '_').replace('/', '')}"
            c1, c2, c3, c4 = st.columns(4)
            c1.download_button("Download PDF Report", build_pdf(rc), f"{base}_report.pdf", "application/pdf",
                               width="stretch")
            c2.download_button("Download Word Report", build_docx(rc), f"{base}_report.docx",
                               "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                               width="stretch")
            c3.download_button("Download Text Report", build_text(rc, out["results"]).encode("utf-8"),
                               f"{base}_report.txt", "text/plain", width="stretch")
            c4.download_button("Download Results CSV", out["results"].to_csv(index=False).encode("utf-8"),
                               f"{base}_results.csv", "text/csv", width="stretch")
            if out.get("extra"):
                section("Additional Result Tables (CSV)")
                cols = st.columns(len(out["extra"]))
                for col, (name, tdf) in zip(cols, out["extra"].items()):
                    col.download_button(f"Download {name}", tdf.to_csv(index=False).encode("utf-8"),
                                        f"{base}_{name.lower().replace(' ', '_')}.csv", "text/csv",
                                        width="stretch", key=f"x_{uc['key']}_{name}")
            section("Report Preview")
            st.text(build_text(rc, out["results"])[:4000])


@st.cache_data(show_spinner=False)
def executive_summary():
    rows = []
    outs = {}
    for uc in USE_CASES:
        o = uc["analyze"](uc["synth"](uc["n_default"], {"uc1": 7, "uc2": 11, "uc3": 21, "uc4": 31, "uc5": 41}[uc["key"]]))
        outs[uc["key"]] = o
    r1, r2, r3, r4, r5 = (outs[k]["results"] for k in ["uc1", "uc2", "uc3", "uc4", "uc5"])
    rows = [
        ("Asset and Vulnerability", int(((r1["priority"] == "Critical") & (r1["tracking_status"] != "Resolved")).sum()),
         int((r1["tracking_status"] == "Resolved").sum()), int((r1["tracking_status"] == "Open").sum()),
         int((r1["tracking_status"] == "Overdue").sum())),
        ("Zero Trust and IAM", int((r2["risk_level"] == "High").sum()), int((r2["certification_action"] == "Certify").sum()),
         int((r2["certification_action"] == "Modify").sum()), int((r2["certification_action"] == "Revoke").sum())),
        ("SIEM SOAR Incidents", int(r3["severity"].isin(["Critical", "High"]).sum()), 0, int(len(r3)), 0),
        ("Configuration Compliance", int((r4["compliance_status"] == "Non Compliant").sum()),
         int((r4["compliance_status"] == "Compliant").sum()), int((r4["compliance_status"] == "Partially Compliant").sum()),
         int((r4["compliance_status"] == "Non Compliant").sum())),
        ("Supply Chain Continuity", int((r5["risk_rating"] == "Critical").sum()),
         int((r5["remediation_status"] == "Closed").sum()), int((r5["remediation_status"] == "In Progress").sum()),
         int((r5["remediation_status"] == "Open").sum())),
    ]
    summ = pd.DataFrame(rows, columns=["domain", "critical_risks", "resolved", "in_progress", "open_or_overdue"])
    return summ, outs


def render_overview():
    st.markdown("<div class='uc-title'>Enterprise Cybersecurity Analytics and Executive Risk Dashboard</div>",
                unsafe_allow_html=True)
    st.markdown("<div class='note-box'>AI Enabled Cybersecurity Risk Assessment and Mitigation Platform. Five integrated "
                "modules identify cybersecurity weaknesses, demonstrate mission impact, and provide an automated way "
                "to detect, assess, prioritize and mitigate them. Select a use case in the sidebar.</div>",
                unsafe_allow_html=True)
    summ, outs = executive_summary()
    m = st.columns(5)
    m[0].metric("Critical Vulnerabilities", f"{summ.loc[0, 'critical_risks']}")
    m[1].metric("High Risk Accounts", f"{summ.loc[1, 'critical_risks']}")
    m[2].metric("Critical or High Incidents", f"{summ.loc[2, 'critical_risks']}")
    m[3].metric("Non Compliant Systems", f"{summ.loc[3, 'critical_risks']}")
    m[4].metric("Critical Vendors", f"{summ.loc[4, 'critical_risks']}")

    c1, c2 = st.columns(2)
    fig = px.bar(summ, x="critical_risks", y="domain", orientation="h", title="Critical Risks by Domain",
                 color_discrete_sequence=["#B00020"], text="critical_risks")
    fig.update_yaxes(categoryorder="total ascending")
    c1.plotly_chart(blue_layout(fig), width="stretch")
    long = summ.melt(id_vars="domain", value_vars=["resolved", "in_progress", "open_or_overdue"],
                     var_name="status", value_name="count")
    long["status"] = long["status"].map({"resolved": "Resolved or Certified", "in_progress": "In Progress or Partial",
                                         "open_or_overdue": "Open, Overdue or Revoke"})
    fig = px.bar(long, x="count", y="domain", color="status", orientation="h", title="Remediation Status by Domain",
                 color_discrete_sequence=["#2E7D32", "#F2B705", "#B00020"])
    c2.plotly_chart(blue_layout(fig), width="stretch")

    c3, c4 = st.columns(2)
    ready = outs["uc5"]["readiness"]
    fig = px.bar(ready, x="readiness_score", y="mission", orientation="h", title="Mission Impact: Continuity Readiness",
                 color="readiness_status", range_x=[0, 100],
                 color_discrete_map={"Ready": "#2E7D32", "Partially Ready": "#F2B705", "At Risk": "#B00020"})
    c3.plotly_chart(blue_layout(fig), width="stretch")
    weeks = pd.date_range(end=pd.Timestamp(TODAY), periods=12, freq="W")
    rng = np.random.default_rng(5)
    base_score = outs["uc1"]["results"]["risk_score"].mean()
    trend = pd.DataFrame({"week": weeks, "Enterprise Risk Index": np.round(
        np.linspace(base_score + 12, base_score, 12) + rng.normal(0, 1.2, 12), 1)})
    fig = px.line(trend, x="week", y="Enterprise Risk Index", markers=True,
                  title="Risk Trend (simulated 12 week demonstration)", color_discrete_sequence=[BLUE])
    c4.plotly_chart(blue_layout(fig), width="stretch")

    section("Hub Architecture")
    arch = dot_flow(
        [("h", "KNet Cybersecurity\\nRisk Management Hub", "output"),
         ("u1", "01 Asset and\\nVulnerability Management", "process"), ("u2", "02 Zero Trust\\nand IAM", "process"),
         ("u3", "03 SIEM SOAR\\nIncident Response", "process"), ("u4", "04 Configuration\\nand Compliance", "process"),
         ("u5", "05 Supply Chain\\nand Continuity", "process"),
         ("an", "Enterprise Cybersecurity Analytics\\nRisk scoring, AI analytics, Threat correlation,\\nCompliance, Executive reporting", "input"),
         ("ex", "Executive Risk Dashboard\\nCritical risks, Remediation status,\\nMission impact, Risk trends", "output")],
        [("h", "u1"), ("h", "u2"), ("h", "u3"), ("h", "u4"), ("h", "u5"), ("u1", "an"), ("u2", "an"), ("u3", "an"),
         ("u4", "an"), ("u5", "an"), ("an", "ex")], rankdir="TB")
    st.graphviz_chart(arch, width="stretch")

    section("Recommended Build and Demonstration Order")
    st.dataframe(pd.DataFrame({
        "Priority": [1, 2, 3, 4, 5],
        "Application": [u["short"] for u in USE_CASES],
        "Demonstration Value": ["Very high", "Very high", "Very high", "High", "High"],
    }), width="stretch", hide_index=True)
    st.caption("All demonstration data is synthetic and unclassified. Do not upload actual Department systems data, "
               "classified information, credentials or sensitive operational details to this prototype. Production "
               "enforcement requires integration with authorized enterprise security platforms, access controls, audit "
               "logging and agency approved infrastructure.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    render_header()
    pages = ["Hub Overview and Executive Dashboard"] + [u["title"] for u in USE_CASES]
    with st.sidebar:
        st.markdown("<div class='sb-title'>Navigation</div>", unsafe_allow_html=True)
        page = st.radio("Select module", pages, label_visibility="collapsed")
        uc = next((u for u in USE_CASES if u["title"] == page), None)
        source, uploaded, n, seed = None, None, None, 7
        if uc:
            st.markdown("<div class='sb-title'>Data Source</div>", unsafe_allow_html=True)
            source = st.radio("Data source", ["Synthetic demonstration data", "Upload real data"],
                              label_visibility="collapsed", key=f"src_{uc['key']}")
            if source == "Synthetic demonstration data":
                lo, hi = uc["n_range"]
                n = st.slider("Number of synthetic records", lo, hi, uc["n_default"], key=f"n_{uc['key']}")
                seed = st.number_input("Random seed", 1, 9999, 7, key=f"seed_{uc['key']}")
            else:
                uploaded = st.file_uploader("Upload CSV, Excel or JSON", type=["csv", "xlsx", "xls", "json"],
                                            key=f"up_{uc['key']}")
            tmpl = uc["synth"](uc["n_default"], 7).head(10)
            st.download_button("Download input template (CSV)", tmpl.to_csv(index=False).encode("utf-8"),
                               f"knet_{uc['key']}_template.csv", "text/csv", width="stretch")
            st.download_button("Download full synthetic dataset", uc["synth"](uc["n_default"], 7).to_csv(index=False).encode("utf-8"),
                               f"knet_{uc['key']}_synthetic.csv", "text/csv", width="stretch")
        st.markdown("---")
        st.caption("Synthetic, unclassified prototype. Kalsnet (KNet) Consulting Group.")

    if uc is None:
        render_overview()
    else:
        render_use_case(uc, source, uploaded, n, int(seed))


main()