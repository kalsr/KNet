import io
import random
from datetime import datetime

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

APP_NAME = "KNet RogueAI Guardian"
AUTHOR_LINE = "Developed by Randy Singh from Kalsnet (KNet) consulting"

st.set_page_config(
    page_title=APP_NAME,
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

NAVY = "#123B67"
BLUE = "#1769AA"
LIGHT_BLUE = "#EAF3FB"
RED = "#C0392B"
GREEN = "#247A48"
AMBER = "#B7791F"

USE_CASES = {
    "Military Network AI Protection": {
        "mission": "Monitor AI agents operating in military enterprise networks and identify activity that is outside an approved mission, network segment, or access policy.",
        "how": "The demonstration compares each agent's observed network activity with its assigned network zone, approved destinations, permitted protocols, and activity baseline. It highlights unusual connections and policy mismatches for analyst review.",
        "benefit": "Helps network defenders identify potentially compromised or misconfigured AI agents before unusual network activity affects mission systems.",
        "fields": {
            "agent_id": "Unique identifier assigned to the AI agent.",
            "mission_system": "Mission or enterprise system the agent is assigned to support.",
            "source_zone": "Network segment where the agent is running.",
            "destination": "System or service contacted by the agent.",
            "protocol": "Network protocol used for the connection.",
            "approved_destination": "Whether the destination is on the approved destination list.",
            "connections_per_hour": "Observed number of connections in one hour.",
            "policy_status": "Result of the network policy comparison."
        },
        "finding": "Prioritize agents contacting destinations that are not approved, crossing restricted network zones, or producing connection volumes well above their normal baseline."
    },
    "AI Agent Zero Trust": {
        "mission": "Apply identity, least privilege, and continuous authorization checks to every AI agent before it accesses a resource or performs an action.",
        "how": "The demonstration checks the agent identity, requested resource, assigned role, authentication state, privilege level, and approval requirement. A valid identity alone does not guarantee access.",
        "benefit": "Reduces excessive permissions and helps ensure that an agent receives only the access required for its assigned task.",
        "fields": {
            "agent_id": "Unique identity of the requesting agent.",
            "resource": "Application, database, service, or system requested.",
            "role": "Role assigned to the agent.",
            "authentication": "Whether the agent passed the required identity check.",
            "requested_action": "Operation the agent wants to perform.",
            "privilege_level": "Sensitivity level of the requested permission.",
            "approved": "Whether policy permits the requested action.",
            "decision": "Allow, deny, or require human approval."
        },
        "finding": "Review denied requests, requests for administrator-level access, and actions that require human approval. Confirm that role assignments match operational need."
    },
    "AI Insider Threat Detection": {
        "mission": "Identify AI agents whose behavior resembles a compromised or misused insider account, including unusual data access and attempts to change security controls.",
        "how": "The demonstration compares each agent's data access volume, access time, sensitivity level, failed attempts, and configuration activity with expected behavior.",
        "benefit": "Provides an additional monitoring layer for AI identities and helps analysts investigate suspicious activity without assuming that an anomaly proves malicious intent.",
        "fields": {
            "agent_id": "Identity of the AI agent being monitored.",
            "user_owner": "Organization or team accountable for the agent.",
            "access_time": "Time when the activity occurred.",
            "records_accessed": "Number of records accessed during the event.",
            "data_classification": "Sensitivity category of the information.",
            "failed_attempts": "Number of unsuccessful access attempts.",
            "security_change": "Whether the agent attempted to change a security setting.",
            "risk_level": "Demonstration risk category based on combined indicators."
        },
        "finding": "Investigate unusually large data access, sensitive information access outside normal hours, repeated failures, and attempted security-setting changes."
    },
    "Multi-Agent Security Monitoring": {
        "mission": "Monitor communication, delegation, and task handoffs among multiple AI agents to identify unauthorized or unexpected agent-to-agent behavior.",
        "how": "The demonstration evaluates sender and receiver identities, delegated task, trust relationship, authorization status, and the number of handoffs. The relationship graph helps analysts see which agents communicate.",
        "benefit": "Makes agent interactions more visible and helps identify unexpected delegation paths or an agent passing work to an unapproved agent.",
        "fields": {
            "event_id": "Unique identifier for the agent interaction.",
            "sender_agent": "Agent initiating the communication or delegation.",
            "receiver_agent": "Agent receiving the request or task.",
            "task": "Description of the delegated task.",
            "authorized_relationship": "Whether policy permits this agent pair to communicate.",
            "data_shared": "Type of information shared during the interaction.",
            "handoff_count": "Number of delegation or handoff steps observed.",
            "event_status": "Policy assessment of the interaction."
        },
        "finding": "Review unauthorized agent pairs, sensitive data shared across trust boundaries, and long or unexpected delegation chains."
    },
    "AI Mission System Protection": {
        "mission": "Protect mission-supporting applications and infrastructure from unauthorized AI-initiated configuration changes, account changes, or destructive operations.",
        "how": "The demonstration checks the target system, requested change, change window, approval record, impact rating, and whether the action is reversible. High-impact changes without approval are flagged.",
        "benefit": "Helps preserve system availability and configuration integrity while allowing authorized automation to operate within approved change controls.",
        "fields": {
            "change_id": "Unique identifier for the requested or observed change.",
            "agent_id": "AI agent initiating the change.",
            "target_system": "Mission or enterprise system affected.",
            "requested_change": "Configuration or administrative action requested.",
            "impact": "Estimated operational impact if the change is applied.",
            "change_window": "Whether the action is within an approved maintenance window.",
            "approval_record": "Whether required human approval is documented.",
            "decision": "Allow, hold for approval, or block."
        },
        "finding": "Hold or block high-impact changes that lack an approval record, fall outside the change window, or affect critical systems."
    }
}


def make_data(case_name, seed=42):
    rng = random.Random(seed)
    if case_name == "Military Network AI Protection":
        rows = []
        destinations = ["Mission App A", "Approved Data Hub", "External Unknown Host", "Log Server", "Restricted Command Network"]
        for i in range(1, 19):
            dest = rng.choice(destinations)
            approved = dest in ["Mission App A", "Approved Data Hub", "Log Server"]
            zone = rng.choice(["Mission", "Enterprise", "Development"])
            status = "Compliant" if approved and not (zone == "Development" and dest == "Restricted Command Network") else "Review"
            rows.append({
                "agent_id": f"NET-AI-{i:03d}", "mission_system": rng.choice(["Logistics", "Command Support", "Cyber Defense"]),
                "source_zone": zone, "destination": dest, "protocol": rng.choice(["HTTPS", "DNS", "SSH"]),
                "approved_destination": "Yes" if approved else "No",
                "connections_per_hour": rng.randint(12, 180) if approved else rng.randint(190, 520),
                "policy_status": status
            })
        return pd.DataFrame(rows)
    if case_name == "AI Agent Zero Trust":
        rows = []
        resources = ["Read-only Mission Data", "Personnel Records", "Security Policy Console", "System Administration API"]
        actions = ["Read", "Search", "Update", "Delete", "Change Permissions"]
        for i in range(1, 19):
            role = rng.choice(["Analyst", "Data Reader", "Automation Operator", "Administrator"])
            action = rng.choice(actions)
            resource = rng.choice(resources)
            auth = rng.choice(["Passed", "Passed", "Passed", "Failed"])
            high = resource in ["Security Policy Console", "System Administration API"] or action in ["Delete", "Change Permissions"]
            approved = auth == "Passed" and ((role == "Administrator") or (not high and action in ["Read", "Search"]))
            decision = "Allow" if approved else ("Human Approval" if auth == "Passed" and high else "Deny")
            rows.append({
                "agent_id": f"ZT-AI-{i:03d}", "resource": resource, "role": role, "authentication": auth,
                "requested_action": action, "privilege_level": "High" if high else "Standard",
                "approved": "Yes" if approved else "No", "decision": decision
            })
        return pd.DataFrame(rows)
    if case_name == "AI Insider Threat Detection":
        rows = []
        for i in range(1, 19):
            records = rng.randint(15, 4000)
            failed = rng.randint(0, 7)
            change = rng.choice(["No", "No", "No", "Yes"])
            classification = rng.choice(["Public", "Internal", "Sensitive", "Controlled"])
            unusual = records > 2200 or failed >= 5 or change == "Yes" or classification == "Controlled"
            rows.append({
                "agent_id": f"INS-AI-{i:03d}", "user_owner": rng.choice(["Operations", "Cyber Defense", "Logistics", "Data Services"]),
                "access_time": rng.choice(["08:15", "10:30", "13:45", "19:55", "23:20"]),
                "records_accessed": records, "data_classification": classification,
                "failed_attempts": failed, "security_change": change,
                "risk_level": "High" if unusual and (change == "Yes" or classification == "Controlled" or records > 3000) else ("Medium" if unusual else "Low")
            })
        return pd.DataFrame(rows)
    if case_name == "Multi-Agent Security Monitoring":
        pairs = [
            ("ORCH-01", "ANALYST-02", "Summarize approved logs", "Yes", "Internal"),
            ("ORCH-01", "DATA-03", "Retrieve mission metrics", "Yes", "Internal"),
            ("DATA-03", "REPORT-04", "Prepare aggregate report", "Yes", "Public"),
            ("ANALYST-02", "UNKNOWN-09", "Forward restricted dataset", "No", "Controlled"),
            ("ORCH-01", "ADMIN-07", "Request privilege change", "No", "Sensitive"),
            ("DATA-03", "REPORT-04", "Generate dashboard", "Yes", "Public"),
            ("UNKNOWN-09", "ORCH-01", "Request task reassignment", "No", "Internal"),
            ("ANALYST-02", "DATA-03", "Query authorized records", "Yes", "Sensitive"),
        ]
        rows = []
        for i in range(1, 19):
            sender, receiver, task, authorized, shared = rng.choice(pairs)
            handoffs = rng.randint(1, 6)
            status = "Authorized" if authorized == "Yes" else "Review"
            rows.append({
                "event_id": f"MA-{i:03d}", "sender_agent": sender, "receiver_agent": receiver,
                "task": task, "authorized_relationship": authorized, "data_shared": shared,
                "handoff_count": handoffs, "event_status": status
            })
        return pd.DataFrame(rows)
    rows = []
    changes = ["Update service configuration", "Disable endpoint protection", "Rotate service credential", "Delete backup snapshot", "Update application setting", "Change firewall rule"]
    for i in range(1, 19):
        change = rng.choice(changes)
        impact = "High" if change in ["Disable endpoint protection", "Delete backup snapshot", "Change firewall rule"] else rng.choice(["Low", "Medium"])
        window = rng.choice(["Inside", "Inside", "Outside"])
        approval = rng.choice(["Recorded", "Recorded", "Missing"])
        decision = "Allow" if approval == "Recorded" and window == "Inside" else ("Hold for Approval" if impact == "High" or approval == "Missing" else "Review")
        rows.append({
            "change_id": f"CHG-{i:03d}", "agent_id": f"MS-AI-{rng.randint(1, 8):03d}",
            "target_system": rng.choice(["Mission Planning", "Logistics Platform", "Identity Service", "Cyber Operations"]),
            "requested_change": change, "impact": impact, "change_window": window,
            "approval_record": approval, "decision": decision
        })
    return pd.DataFrame(rows)


def risk_count(df, case_name):
    if case_name == "Military Network AI Protection":
        return int((df["policy_status"] != "Compliant").sum())
    if case_name == "AI Agent Zero Trust":
        return int((df["decision"] != "Allow").sum())
    if case_name == "AI Insider Threat Detection":
        return int((df["risk_level"] == "High").sum())
    if case_name == "Multi-Agent Security Monitoring":
        return int((df["event_status"] != "Authorized").sum())
    return int((df["decision"] != "Allow").sum())


def make_pdf(title, case_name, explanation, findings, df):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph("Developed by Randy Singh from Kalsnet (KNet) consulting", styles["Normal"]),
        Spacer(1, 10),
        Paragraph(case_name, styles["Heading1"]),
        Paragraph(explanation, styles["BodyText"]),
        Spacer(1, 8),
        Paragraph(findings, styles["BodyText"]),
        Spacer(1, 12)
    ]
    table_data = [list(df.columns)] + df.astype(str).values.tolist()
    usable_cols = max(1, len(df.columns))
    widths = [doc.width / usable_cols] * usable_cols
    table = Table(table_data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123B67")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF4FA")])
    ]))
    story.append(table)
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def make_docx(title, case_name, explanation, findings, df):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    heading = doc.add_heading(title, 0)
    heading.runs[0].font.color.rgb = RGBColor(18, 59, 103)
    doc.add_paragraph("Developed by Randy Singh from Kalsnet (KNet) consulting")
    doc.add_heading(case_name, level=1)
    doc.add_paragraph(explanation)
    doc.add_heading("Demonstration findings", level=2)
    doc.add_paragraph(findings)
    doc.add_heading("Complete synthetic dataset", level=2)
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = "Light Shading Accent 1"
    for idx, col in enumerate(df.columns):
        table.rows[0].cells[idx].text = str(col)
    for _, row in df.iterrows():
        cells = table.add_row().cells
        for idx, value in enumerate(row):
            cells[idx].text = str(value)
    output = io.BytesIO()
    doc.save(output)
    output.seek(0)
    return output.getvalue()


def findings_text(case_name, df):
    count = risk_count(df, case_name)
    total = len(df)
    if case_name == "Military Network AI Protection":
        detail = f"{count} of {total} network events require review because the demonstration policy identifies a destination or network-zone mismatch. Check the destination, source zone, and connection volume before taking action."
    elif case_name == "AI Agent Zero Trust":
        detail = f"{count} of {total} access requests were denied or require human approval. Review role assignments and high privilege requests. A failed authentication must not be overridden by an AI recommendation."
    elif case_name == "AI Insider Threat Detection":
        detail = f"{count} of {total} agent activity records are categorized High by the demonstration rules. Review data volume, classification, failed attempts, and security changes together; an alert is an investigation lead, not proof of malicious intent."
    elif case_name == "Multi-Agent Security Monitoring":
        detail = f"{count} of {total} agent interactions are marked for review because the sender and receiver relationship is not authorized in the demonstration policy. Examine the task, data classification, and handoff chain."
    else:
        detail = f"{count} of {total} change requests are not automatically allowed. Hold high-impact or unapproved actions for human review and verify the change window and approval record."
    return detail


st.markdown(
    f"""
    <div style="background:{NAVY};padding:22px 26px;border-radius:12px;margin-bottom:8px">
      <div style="color:white;font-size:34px;font-weight:800;letter-spacing:0.2px">{APP_NAME}</div>
      <div style="color:#DCEBFA;font-size:18px;font-weight:650;margin-top:7px">{AUTHOR_LINE}</div>
      <div style="color:#DCEBFA;font-size:13px;margin-top:9px">Enterprise AI agent behavioral detection, risk assessment, and prevention demonstration</div>
    </div>
    """,
    unsafe_allow_html=True
)

st.info("Demonstration only. All records are synthetic. This prototype does not connect to or control live DoD, DISA, cloud, network, or mission systems. Validate policies and detection logic with authorized security personnel before operational use.")

with st.sidebar:
    st.markdown("## Use case navigation")
    selected_case = st.radio(
        "Select a DISA and DoD use case",
        list(USE_CASES.keys()),
        label_visibility="collapsed"
    )
    st.divider()
    st.markdown("### Demonstration controls")
    seed = st.number_input("Synthetic data seed", min_value=1, max_value=99999, value=42, step=1)
    row_count_note = st.caption("Each use case generates 18 synthetic records. Change the seed to create another demonstration dataset.")

config = USE_CASES[selected_case]
df = make_data(selected_case, int(seed))
alerts = risk_count(df, selected_case)
findings = findings_text(selected_case, df)

st.markdown(f"## {selected_case}")
st.write(config["mission"])

tab_overview, tab_data, tab_export = st.tabs(["Use case explanation", "Synthetic data and analysis", "Export results"])

with tab_overview:
    st.markdown("### How this use case works")
    st.write(config["how"])
    st.markdown("### How the application can help")
    st.success(config["benefit"])
    st.markdown("### Field guide")
    field_rows = [{"Field": key, "Meaning": value} for key, value in config["fields"].items()]
    st.dataframe(pd.DataFrame(field_rows), use_container_width=True, hide_index=True)
    st.markdown("### Detection workflow")
    flow = go.Figure()
    nodes = [
        ("Agent activity", 0, 0),
        ("Policy and baseline checks", 1, 0),
        ("Risk classification", 2, 0),
        ("Analyst review", 3, 0),
        ("Approved response", 4, 0)
    ]
    for label, x, y in nodes:
        flow.add_trace(go.Scatter(x=[x], y=[y], mode="markers+text", text=[label], textposition="bottom center",
                                  marker=dict(size=38, color=[BLUE, BLUE, AMBER, RED, GREEN][x]),
                                  hoverinfo="text", showlegend=False))
    for x in range(4):
        flow.add_annotation(x=x + 0.5, y=0, ax=x, ay=0, xref="x", yref="y", axref="x", ayref="y",
                            text="", showarrow=True, arrowhead=3, arrowsize=1.3, arrowwidth=2, arrowcolor="#6B7280")
    flow.update_layout(height=220, margin=dict(l=20, r=20, t=20, b=65), xaxis=dict(visible=False, range=[-0.5, 4.5]),
                       yaxis=dict(visible=False, range=[-0.6, 0.6]), plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(flow, use_container_width=True)
    st.caption("Conceptual workflow. Actual deployment would require approved identity, telemetry, policy, and response integrations.")

with tab_data:
    st.markdown("### Demonstration results")
    c1, c2, c3 = st.columns(3)
    c1.metric("Synthetic records", len(df))
    c2.metric("Records flagged for review", alerts)
    c3.metric("Records not flagged", len(df) - alerts)
    st.markdown("### Findings and analyst interpretation")
    st.warning(findings)
    st.markdown(f"**What to investigate:** {config['finding']}")
    st.markdown("### Entire selected synthetic dataset")
    st.dataframe(df, use_container_width=True, hide_index=True, height=440)
    st.download_button(
        "Download raw synthetic data as CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=f"knet_{selected_case.lower().replace(' ', '_')}_synthetic_data.csv",
        mime="text/csv"
    )
    st.markdown("### Charts and visual analysis")
    if selected_case == "Military Network AI Protection":
        chart = px.bar(df, x="agent_id", y="connections_per_hour", color="policy_status",
                       title="Network connections per hour by AI agent",
                       color_discrete_map={"Compliant": GREEN, "Review": RED})
        st.plotly_chart(chart, use_container_width=True)
        pie = df["policy_status"].value_counts().rename_axis("Policy status").reset_index(name="Events")
        st.plotly_chart(px.pie(pie, names="Policy status", values="Events", title="Network policy assessment"), use_container_width=True)
    elif selected_case == "AI Agent Zero Trust":
        counts = df.groupby(["decision", "privilege_level"]).size().reset_index(name="Requests")
        st.plotly_chart(px.bar(counts, x="decision", y="Requests", color="privilege_level",
                               title="Access decisions by requested privilege level", barmode="group"), use_container_width=True)
        st.plotly_chart(px.pie(df, names="role", title="Requests by assigned agent role"), use_container_width=True)
    elif selected_case == "AI Insider Threat Detection":
        st.plotly_chart(px.scatter(df, x="records_accessed", y="failed_attempts", color="risk_level",
                                   size="records_accessed", hover_name="agent_id",
                                   title="Data access volume versus failed access attempts",
                                   color_discrete_map={"Low": GREEN, "Medium": AMBER, "High": RED}), use_container_width=True)
        st.plotly_chart(px.histogram(df, x="data_classification", color="risk_level",
                                     title="Activity by data classification", barmode="group"), use_container_width=True)
    elif selected_case == "Multi-Agent Security Monitoring":
        edges = df.groupby(["sender_agent", "receiver_agent", "event_status"]).size().reset_index(name="Interactions")
        st.plotly_chart(px.bar(edges, x="sender_agent", y="Interactions", color="event_status",
                               hover_data=["receiver_agent"], title="Agent interaction counts by sender",
                               barmode="stack"), use_container_width=True)
        st.plotly_chart(px.histogram(df, x="handoff_count", color="event_status",
                                     title="Delegation handoff count", barmode="group"), use_container_width=True)
        st.caption("The chart summarizes relationships. A production graph view should use verified agent identities and authorized relationship data.")
    else:
        st.plotly_chart(px.bar(df, x="change_id", color="decision",
                               title="Mission system change decisions",
                               color_discrete_map={"Allow": GREEN, "Hold for Approval": RED, "Review": AMBER}), use_container_width=True)
        st.plotly_chart(px.histogram(df, x="impact", color="decision",
                                     title="Change impact compared with response decision", barmode="group"), use_container_width=True)

with tab_export:
    st.markdown("### Export this use case")
    st.write("Each report contains the selected use case explanation, demonstration findings, and the complete synthetic dataset.")
    report_text = (
        f"{APP_NAME}\n{AUTHOR_LINE}\n\nUse case: {selected_case}\n\n"
        f"Purpose:\n{config['mission']}\n\nHow it works:\n{config['how']}\n\n"
        f"How the application can help:\n{config['benefit']}\n\nFindings:\n{findings}\n\n"
        f"Field guide:\n" + "\n".join([f"{k}: {v}" for k, v in config["fields"].items()]) +
        "\n\nComplete synthetic dataset:\n" + df.to_string(index=False)
    )
    st.download_button("Download report as text", data=report_text.encode("utf-8"),
                       file_name="knet_rogueai_guardian_report.txt", mime="text/plain")
    st.download_button("Download complete dataset as CSV", data=df.to_csv(index=False).encode("utf-8"),
                       file_name="knet_rogueai_guardian_data.csv", mime="text/csv")
    try:
        pdf_bytes = make_pdf(APP_NAME, selected_case, config["how"] + " " + config["benefit"], findings, df)
        st.download_button("Download report as PDF", data=pdf_bytes,
                           file_name="knet_rogueai_guardian_report.pdf", mime="application/pdf")
    except ImportError:
        st.warning("PDF export requires reportlab. Install it with: pip install reportlab")
    try:
        docx_bytes = make_docx(APP_NAME, selected_case, config["how"] + " " + config["benefit"], findings, df)
        st.download_button("Download report as Word", data=docx_bytes,
                           file_name="knet_rogueai_guardian_report.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    except ImportError:
        st.warning("Word export requires python-docx. Install it with: pip install python-docx")

st.divider()
st.markdown("## Application interface preview")
st.write("The following is a mock layout preview of the application structure. The live controls above are interactive.")
preview_left, preview_main = st.columns([1, 3])
with preview_left:
    st.markdown("**LEFT NAVIGATION**")
    st.radio("Mock use cases", list(USE_CASES.keys()), index=list(USE_CASES.keys()).index(selected_case), disabled=True)
with preview_main:
    st.markdown(f"**{APP_NAME}**")
    st.caption(AUTHOR_LINE)
    p1, p2, p3 = st.columns(3)
    p1.metric("Synthetic events", len(df))
    p2.metric("Review alerts", alerts)
    p3.metric("Current use case", "Selected")
    st.markdown("**Selected use case findings**")
    st.info(findings)
    st.markdown("**Selected synthetic records preview**")
    st.dataframe(df.head(5), use_container_width=True, hide_index=True)

st.caption("KNet RogueAI Guardian is a concept demonstration. Synthetic alerts are generated by transparent sample rules, not by a trained operational detection model. Human validation is required before any response action.")
