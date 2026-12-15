


# KNet CyberShield: Maryland Unemployment Attack Defense - single-file Streamlit application with eight defensive cyber use cases.

# Developed by Randy Singh from Kalsnet (KNet) consulting.

import hashlib
import heapq
import hmac
import io
import json
import math
import os
import re
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from matplotlib.figure import Figure
from sklearn.ensemble import IsolationForest

APP_NAME = "KNet CyberShield: Maryland Unemployment Attack Defense"
DISCLAIMER = "Independent consulting application. Not affiliated with or endorsed by the State of Maryland."
CREDIT = "Developed by Randy Singh from Kalsnet (KNet) consulting"
BLUE = "#0047AB"
VERSION = "1.0"
AS_OF = pd.Timestamp("2026-12-07 12:00:00")  # fixed clock so synthetic data is reproducible
BANDS = ["Critical", "High", "Medium", "Low"]
BAND_COLORS = {"Critical": "#B00020", "High": "#E8710A", "Medium": "#E3B505", "Low": "#2E7D32"}


def band(score: pd.Series) -> pd.Series:
    return pd.Series(
        np.select([score >= 80, score >= 60, score >= 35], BANDS[:3], default="Low"), index=score.index
    )


def clip01(x):
    return np.clip(x, 0, 1)


def anomaly_score(features: pd.DataFrame) -> pd.Series:
    """Isolation Forest anomaly score scaled to 0-100. Returns zeros below 50 rows."""
    if len(features) < 50:
        return pd.Series(0.0, index=features.index)
    model = IsolationForest(n_estimators=100, random_state=7)
    raw = -model.fit(features).score_samples(features)
    lo, hi = np.percentile(raw, [50, 99.5])
    return pd.Series(100 * clip01((raw - lo) / max(hi - lo, 1e-9)), index=features.index)


def times(rng, n, days=7):
    offs = np.sort(rng.integers(0, days * 86400, n))
    return (AS_OF - pd.Timedelta(days=days)) + pd.to_timedelta(offs, unit="s")


def pick(rng, items, n, p=None):
    return rng.choice(np.array(items, dtype=object), n, p=p)


def ids(prefix, n):
    return [f"{prefix}-{i:06d}" for i in range(1, n + 1)]


def doc_ip(rng, n):
    """IP addresses from ranges reserved for documentation (never real hosts)."""
    nets = pick(rng, ["192.0.2", "198.51.100", "203.0.113"], n)
    return [f"{a}.{b}" for a, b in zip(nets, rng.integers(1, 255, n))]


# --------------------------------------------------------------------------------------
# Field dictionary helpers.  kind: id | time | str | num | flag
# --------------------------------------------------------------------------------------
def F(name, kind, meaning, relevance, lo=None, hi=None):
    return dict(name=name, kind=kind, meaning=meaning, relevance=relevance, lo=lo, hi=hi)


# --------------------------------------------------------------------------------------
# UC-01 Account takeover
# --------------------------------------------------------------------------------------
def gen_uc01(n, rng):
    atk = rng.random(n) < 0.08

    def mix(normal, bad):
        return np.where(atk, bad, normal)

    return pd.DataFrame({
        "event_id": ids("LOG", n),
        "timestamp": times(rng, n),
        "user_id": [f"USR-{i:05d}" for i in rng.integers(1, max(n // 3, 20), n)],
        "role": pick(rng, ["claimant", "employer", "staff", "admin"], n, [0.75, 0.15, 0.08, 0.02]),
        "source_ip": doc_ip(rng, n),
        "distance_km": mix(rng.exponential(25, n), rng.uniform(100, 9000, n)).round(1),
        "hours_since_last": mix(rng.uniform(4, 160, n), rng.uniform(0.2, 12, n)).round(2),
        "new_device": mix(rng.random(n) < 0.05, rng.random(n) < 0.85).astype(int),
        "failed_logins_1h": mix(rng.poisson(0.4, n), rng.poisson(7, n)),
        "mfa_passed": mix(rng.random(n) < 0.97, rng.random(n) < 0.45).astype(int),
        "bank_account_changed": mix(rng.random(n) < 0.015, rng.random(n) < 0.7).astype(int),
        "contact_changed": mix(rng.random(n) < 0.02, rng.random(n) < 0.6).astype(int),
        "payment_amount": mix(rng.uniform(0, 450, n), rng.uniform(300, 4300, n)).round(2),
        "sim_attack": atk.astype(int),
    })


def score_uc01(df, ctx):
    d = df.copy()
    d["speed_kmh"] = d.distance_km / d.hours_since_last.clip(lower=0.1)
    d["S_travel"] = clip01(d.speed_kmh / 900)
    d["S_fail"] = clip01(d.failed_logins_1h / 10)
    d["S_device"] = d.new_device
    d["S_mfa"] = 1 - d.mfa_passed
    d["S_change"] = 0.7 * d.bank_account_changed + 0.3 * d.contact_changed
    d["S_pay"] = clip01(d.payment_amount / 5000) * d.bank_account_changed
    d["rule_score"] = 100 * (0.20 * d.S_travel + 0.15 * d.S_fail + 0.15 * d.S_device
                             + 0.15 * d.S_mfa + 0.25 * d.S_change + 0.10 * d.S_pay)
    d["ml_score"] = anomaly_score(d[["speed_kmh", "failed_logins_1h", "new_device", "mfa_passed",
                                     "bank_account_changed", "contact_changed", "payment_amount"]])
    blended = 0.7 * d.rule_score + 0.3 * d.ml_score
    hard = (d.bank_account_changed == 1) & (d.new_device == 1) & (d.mfa_passed == 0)
    d["risk_score"] = np.where(hard, np.maximum(blended, 85), blended)
    d["recommended_action"] = np.select(
        [d.risk_score >= 80, d.risk_score >= 60, d.risk_score >= 35],
        ["Hold payment, lock account, verify identity out of band",
         "Hold payment change and require phishing-resistant MFA",
         "Step-up MFA and notify account owner"], "Allow and monitor")
    return d


# --------------------------------------------------------------------------------------
# UC-02 API abuse
# --------------------------------------------------------------------------------------
def gen_uc02(n, rng):
    atk = rng.random(n) < 0.07

    def mix(a, b):
        return np.where(atk, b, a)

    limit = pick(rng, [60, 120, 300], n).astype(int)
    return pd.DataFrame({
        "window_id": ids("API", n),
        "timestamp": times(rng, n),
        "client_id": [f"CLI-{i:04d}" for i in rng.integers(1, max(n // 15, 15), n)],
        "endpoint": pick(rng, ["/claims", "/claimants/{id}", "/payments", "/bank-accounts", "/status"], n),
        "source_ip": doc_ip(rng, n),
        "requests_per_min": mix(limit * rng.uniform(0.05, 0.9, n), limit * rng.uniform(1.5, 8, n)).round(0),
        "rate_limit": limit,
        "error_rate": mix(rng.beta(1, 40, n), rng.beta(5, 12, n)).round(3),
        "auth_failures": mix(rng.poisson(0.2, n), rng.poisson(12, n)),
        "forbidden_object_requests": mix(rng.poisson(0.05, n), rng.poisson(7, n)),
        "records_returned": mix(rng.poisson(25, n), rng.integers(200, 5000, n)),
        "token_valid": mix(rng.random(n) < 0.995, rng.random(n) < 0.7).astype(int),
        "sensitive_endpoint": 0,
        "sim_attack": atk.astype(int),
    }).assign(sensitive_endpoint=lambda d: d.endpoint.isin(["/claimants/{id}", "/bank-accounts", "/payments"]).astype(int))


def score_uc02(df, ctx):
    d = df.copy()
    med = d.records_returned.median()
    mad = (d.records_returned - med).abs().median()
    d["records_z"] = (d.records_returned - med) / max(1.4826 * mad, 1.0)
    d["S_rate"] = clip01((d.requests_per_min / d.rate_limit.clip(lower=1) - 1) / 4)
    d["S_auth"] = clip01(d.auth_failures / 20)
    d["S_object"] = clip01(d.forbidden_object_requests / 10)
    d["S_extract"] = clip01(d.records_z / 10)
    d["S_error"] = clip01(d.error_rate / 0.5)
    d["S_token"] = 1 - d.token_valid
    d["rule_score"] = np.minimum(100, 100 * (0.20 * d.S_rate + 0.20 * d.S_auth + 0.20 * d.S_object
                                             + 0.25 * d.S_extract + 0.05 * d.S_error + 0.10 * d.S_token)
                                 * np.where(d.sensitive_endpoint == 1, 1.15, 1.0))
    d["ml_score"] = anomaly_score(d[["requests_per_min", "error_rate", "auth_failures",
                                     "forbidden_object_requests", "records_returned"]])
    blended = 0.7 * d.rule_score + 0.3 * d.ml_score
    hard = (d.token_valid == 0) & (d.records_returned > 0)
    d["risk_score"] = np.where(hard, np.maximum(blended, 85), blended)
    d["recommended_action"] = np.select(
        [d.risk_score >= 80, d.risk_score >= 60, d.risk_score >= 35],
        ["Revoke token, block client at gateway, review returned records",
         "Throttle client and require re-authentication",
         "Lower rate limit and watch"], "Allow")
    return d


# --------------------------------------------------------------------------------------
# UC-03 Attack paths
# --------------------------------------------------------------------------------------
LAYERS = ["internet", "ip", "user", "device", "api", "server", "database", "transaction"]


def gen_uc03(n, rng):
    per = max(4, int(math.sqrt(n)))
    nodes = {"internet": ["Internet"]}
    for layer in LAYERS[1:]:
        count = min(per, 6) if layer in ("database", "transaction") else per
        nodes[layer] = [f"{layer.upper()}-{i:03d}" for i in range(1, count + 1)]
    crit = {x: int(rng.integers(3, 6)) if l in ("database", "transaction") else int(rng.integers(1, 4))
            for l, xs in nodes.items() for x in xs}
    verbs = ["reaches", "authenticates", "uses", "calls", "runs on", "queries", "writes"]
    rows = []
    for i in range(n):
        k = i % 7  # walk the layers evenly so every hop has edges
        s = nodes[LAYERS[k]][int(rng.integers(len(nodes[LAYERS[k]])))]
        t = nodes[LAYERS[k + 1]][int(rng.integers(len(nodes[LAYERS[k + 1]])))]
        rows.append((s, LAYERS[k], t, LAYERS[k + 1], verbs[k], round(float(rng.beta(2, 5)), 3),
                     round(float(rng.uniform(0.2, 0.9)), 2), crit[t]))
    d = pd.DataFrame(rows, columns=["source", "source_type", "target", "target_type", "relation",
                                    "exploit_probability", "control_strength", "target_criticality"])
    d.insert(0, "edge_id", ids("EDG", n))
    d["sim_attack"] = 0
    # one deliberately weak chain so the demo has a known answer
    for k in range(min(7, n)):
        d.loc[k, ["source", "target", "exploit_probability", "control_strength", "target_criticality", "sim_attack"]] = [
            nodes[LAYERS[k]][0], nodes[LAYERS[k + 1]][0], 0.95, 0.05, 5 if k >= 5 else 3, 1]
    return d


def score_uc03(df, ctx):
    d = df.copy()
    d["p_effective"] = (d.exploit_probability * (1 - d.control_strength)).clip(1e-6, 1)
    d["path_cost"] = -np.log(d.p_effective)
    d["risk_score"] = 100 * d.p_effective * d.target_criticality / 5
    d["recommended_action"] = np.select(
        [d.risk_score >= 80, d.risk_score >= 60, d.risk_score >= 35],
        ["Break this link now: segment, remove privilege, add MFA",
         "Strengthen control this sprint", "Schedule hardening"], "Monitor")
    return d


def attack_paths(d, limit=15):
    """Most likely path from any internet node to each critical asset (criticality >= 4)."""
    g = nx.DiGraph()
    for r in d.itertuples():
        if not g.has_edge(r.source, r.target) or g[r.source][r.target]["cost"] > r.path_cost:
            g.add_edge(r.source, r.target, cost=r.path_cost, p=r.p_effective)
    entries = sorted(set(d.loc[d.source_type.str.lower() == "internet", "source"]))
    crit = d[d.target_criticality >= 4].groupby("target").target_criticality.max().to_dict()
    out = []
    if entries and crit:
        _, paths = nx.multi_source_dijkstra(g, set(entries), weight="cost")
        for target, c in crit.items():
            if target in paths and len(paths[target]) > 1:
                p = paths[target]
                prob = math.prod(g[a][b]["p"] for a, b in zip(p, p[1:]))
                out.append(dict(target=target, hops=len(p) - 1, probability=prob, criticality=int(c),
                                path_risk=100 * prob * c / 5, path=" -> ".join(p)))
    cols = ["target", "hops", "probability", "criticality", "path_risk", "path"]
    paths_df = pd.DataFrame(out, columns=cols).sort_values("path_risk", ascending=False).head(limit)
    weight = {}
    for r in paths_df.itertuples():
        nodes = r.path.split(" -> ")
        for a, b in zip(nodes, nodes[1:]):
            weight[f"{a} -> {b}"] = weight.get(f"{a} -> {b}", 0) + r.path_risk
    chokes = pd.DataFrame(sorted(weight.items(), key=lambda kv: -kv[1])[:10], columns=["link", "risk_carried"])
    return paths_df.reset_index(drop=True), chokes


# --------------------------------------------------------------------------------------
# UC-04 Zero Trust
# --------------------------------------------------------------------------------------
def gen_uc04(n, rng):
    atk = rng.random(n) < 0.1

    def mix(a, b):
        return np.where(atk, b, a)

    role_level = rng.integers(1, 5, n)
    return pd.DataFrame({
        "access_id": ids("ACC", n),
        "timestamp": times(rng, n),
        "user_id": [f"EMP-{i:04d}" for i in rng.integers(1, max(n // 5, 20), n)],
        "resource": pick(rng, ["Case notes", "Claimant PII", "Payment engine", "Bank data", "Admin console", "Reports"], n),
        "sensitivity": rng.integers(1, 6, n),
        "identity_assurance": mix(rng.uniform(0.75, 1, n), rng.uniform(0.1, 0.7, n)).round(2),
        "device_compliant": mix(rng.random(n) < 0.96, rng.random(n) < 0.4).astype(int),
        "patch_age_days": mix(rng.integers(0, 30, n), rng.integers(20, 200, n)),
        "location_risk": mix(rng.beta(1, 12, n), rng.beta(6, 3, n)).round(2),
        "behaviour_risk": mix(rng.beta(1, 12, n), rng.beta(6, 3, n)).round(2),
        "session_age_min": mix(rng.integers(1, 240, n), rng.integers(100, 700, n)),
        "privilege_requested": np.where(atk & (rng.random(n) < 0.5), role_level + 1, role_level),
        "role_privilege": role_level,
        "sim_attack": atk.astype(int),
    })


def score_uc04(df, ctx):
    d = df.copy()
    d["T_identity"] = d.identity_assurance
    d["T_device"] = 0.6 * d.device_compliant + 0.4 * clip01(1 - d.patch_age_days / 90)
    d["T_location"] = 1 - d.location_risk
    d["T_behaviour"] = 1 - d.behaviour_risk
    d["T_session"] = clip01(1 - d.session_age_min / 480)
    d["trust_score"] = 100 * (0.30 * d.T_identity + 0.25 * d.T_device + 0.15 * d.T_location
                              + 0.15 * d.T_behaviour + 0.15 * d.T_session)
    d["required_trust"] = 40 + 10 * d.sensitivity
    over = d.privilege_requested > d.role_privilege
    bad_dev = (d.device_compliant == 0) & (d.sensitivity >= 4)
    d["decision"] = np.select(
        [over | bad_dev, d.trust_score >= d.required_trust, d.trust_score >= d.required_trust - 15],
        ["Deny", "Allow", "Step-up MFA"], "Deny")
    base = 100 - d.trust_score
    d["risk_score"] = np.where(over | bad_dev, np.maximum(base, 80), base)
    d["recommended_action"] = np.select(
        [over, bad_dev, d.decision == "Allow", d.decision == "Step-up MFA"],
        ["Deny: privilege exceeds role", "Deny: non-compliant device on sensitive resource",
         "Allow and re-verify continuously", "Challenge with phishing-resistant MFA"],
        "Deny: trust below requirement")
    return d


# --------------------------------------------------------------------------------------
# UC-05 SIEM / SOAR
# --------------------------------------------------------------------------------------
PLAYBOOK = {
    "failed_login_burst": "Block source IPs and force password reset",
    "mfa_fatigue": "Revoke sessions and re-enroll MFA",
    "bank_detail_change": "Freeze payment changes and verify with claimant",
    "api_mass_read": "Revoke API token and throttle client",
    "privilege_escalation": "Disable account and review admin group membership",
    "malware_detected": "Isolate host and capture forensic image",
    "data_egress": "Block destination and isolate source host",
}


def gen_uc05(n, rng):
    atk = rng.random(n) < 0.12
    types = list(PLAYBOOK)
    hosts = [f"HOST-{i:03d}" for i in range(1, max(n // 8, 20) + 1)]
    hot = hosts[: max(len(hosts) // 15, 3)]
    ts = times(rng, n)
    entity = np.where(atk, pick(rng, hot, n), pick(rng, hosts, n))
    d = pd.DataFrame({
        "event_id": ids("EVT", n),
        "timestamp": ts,
        "entity": entity,
        "source_system": pick(rng, ["IdP", "API gateway", "EDR", "Firewall", "Application"], n),
        "event_type": pick(rng, types, n),
        "severity": np.where(atk, rng.integers(3, 6, n), pick(rng, [1, 2, 3], n, [0.55, 0.35, 0.1])).astype(int),
        "confidence": np.where(atk, rng.uniform(0.6, 1, n), rng.uniform(0.1, 0.6, n)).round(2),
        "asset_criticality": rng.integers(1, 6, n),
        "sim_attack": atk.astype(int),
    })
    # cluster simulated attack events in time so they correlate
    for h in hot:
        m = d.index[(d.entity == h) & (d.sim_attack == 1)]
        if len(m):
            start = AS_OF - pd.Timedelta(hours=int(rng.integers(5, 120)))
            d.loc[m, "timestamp"] = start + pd.to_timedelta(rng.integers(0, 2700, len(m)), unit="s")
    return d.sort_values("timestamp").reset_index(drop=True)


def score_uc05(df, ctx):
    d = df.sort_values(["entity", "timestamp"]).copy()
    window = pd.Timedelta(minutes=ctx.get("window_min", 60))
    new = (d.entity != d.entity.shift()) | (d.timestamp.diff() > window)
    d["incident_id"] = [f"INC-{i:05d}" for i in new.cumsum()]
    d["weighted_severity"] = d.severity * d.confidence
    agg = d.groupby("incident_id").agg(
        max_weighted=("weighted_severity", "max"), types=("event_type", "nunique"),
        sources=("source_system", "nunique"), crit=("asset_criticality", "max"), events=("event_id", "count"))
    agg["risk_score"] = np.minimum(100, agg.max_weighted / 5 * 50 + 10 * (agg.types - 1)
                                   + 5 * (agg.sources - 1) + 4 * agg.crit)
    d = d.join(agg, on="incident_id")
    d["recommended_action"] = np.where(d.risk_score >= 60, d.event_type.map(PLAYBOOK).fillna("Investigate"),
                                       "Triage in queue")
    return d


def incidents(d):
    return (d.groupby("incident_id")
            .agg(entity=("entity", "first"), start=("timestamp", "min"), events=("event_id", "count"),
                 event_types=("event_type", lambda s: ", ".join(sorted(set(map(str, s))))),
                 risk_score=("risk_score", "first"),
                 actions=("recommended_action", lambda s: "; ".join(sorted(set(s)))))
            .sort_values("risk_score", ascending=False).reset_index())


# --------------------------------------------------------------------------------------
# UC-06 Recovery
# --------------------------------------------------------------------------------------
STATUSES = ["Not started", "In progress", "Restored", "Validated"]


def gen_uc06(n, rng):
    names = ["Identity provider", "Claims intake", "Weekly certification", "Payment engine", "Claimant portal",
             "Employer portal", "Document store", "Call center CRM", "Fraud screening", "Reporting"]
    rows = []
    for i in range(n):
        tier = int(rng.choice([1, 2, 3], p=[0.25, 0.4, 0.35]))
        dep = f"SVC-{int(rng.integers(max(1, i - 8), i + 1)):06d}" if i and rng.random() < 0.35 else ""
        rows.append((f"SVC-{i+1:06d}", f"{names[i % 10]} {i//10+1:03d}", tier, int(rng.integers(50, 16001)),
                     int(rng.random() < 0.35), int(rng.choice([4, 8, 24, 72])), int(rng.integers(1, 120)),
                     AS_OF - pd.Timedelta(days=3) - pd.Timedelta(hours=int(rng.integers(-24, 168))),
                     int(rng.random() < 0.96), int(rng.random() < 0.93), int(rng.random() < 0.85), dep,
                     str(rng.choice(STATUSES, p=[0.5, 0.25, 0.15, 0.10]))))
    return pd.DataFrame(rows, columns=["service_id", "service_name", "tier", "people_affected", "payment_critical",
                                       "rto_hours", "downtime_hours", "backup_time", "hash_match", "malware_clean",
                                       "restore_tested", "depends_on", "status"]).assign(sim_attack=0)


def recovery_order(d):
    """Priority-first topological order. A dependency inherits the urgency of what depends on it."""
    ids_ = list(d.service_id)
    known = set(ids_)
    deps = {s: [x.strip() for x in str(v).split(";") if x.strip() in known and x.strip() != s]
            for s, v in zip(d.service_id, d.depends_on.fillna(""))}
    g = nx.DiGraph()
    g.add_nodes_from(ids_)
    g.add_edges_from((p, s) for s, ps in deps.items() for p in ps)
    own = dict(zip(d.service_id, d.priority))
    cond = nx.condensation(g)  # tolerates circular dependencies in real data
    eff = {}
    for c in reversed(list(nx.topological_sort(cond))):
        eff[c] = max([own[m] for m in cond.nodes[c]["members"]] + [eff[x] for x in cond.successors(c)])
    indeg = {c: cond.in_degree(c) for c in cond}
    heap = [(-eff[c], min(cond.nodes[c]["members"]), c) for c in cond if indeg[c] == 0]
    heapq.heapify(heap)
    order, k = {}, 1
    while heap:
        _, _, c = heapq.heappop(heap)
        for m in sorted(cond.nodes[c]["members"], key=lambda s: -own[s]):
            order[m] = k
            k += 1
        for x in cond.successors(c):
            indeg[x] -= 1
            if indeg[x] == 0:
                heapq.heappush(heap, (-eff[x], min(cond.nodes[x]["members"]), x))
    return order


def score_uc06(df, ctx):
    d = df.copy()
    compromise = pd.Timestamp(ctx.get("compromise_time", AS_OF - pd.Timedelta(days=3)))
    d["before_compromise"] = (d.backup_time < compromise).astype(int)
    d["backup_clean"] = (d.hash_match * d.malware_clean * d.restore_tested * d.before_compromise).astype(int)
    d["data_loss_hours"] = ((compromise - d.backup_time).dt.total_seconds() / 3600).clip(lower=0)
    d["priority"] = 100 * (0.35 * (4 - d.tier) / 3 + 0.25 * clip01(d.people_affected / 16000)
                           + 0.20 * d.payment_critical + 0.20 * clip01(d.downtime_hours / d.rto_hours.clip(lower=1)))
    order = recovery_order(d)
    d["restore_order"] = d.service_id.map(order)
    d["risk_score"] = d.priority
    done = d.status.isin(["Restored", "Validated"])
    d["recommended_action"] = np.select(
        [done & (d.status == "Validated"), done, d.backup_clean == 0],
        ["Complete", "Run validation tests, then mark Validated",
         "BLOCKED: find an earlier clean backup or rebuild"], "Restore from validated backup in listed order")
    return d


def checklist(row):
    return pd.DataFrame({"step": [
        "Confirm attacker access is removed from this service", "Verify backup checksum",
        "Malware-scan the backup in an isolated network", "Confirm backup predates compromise",
        "Restore into clean environment", "Rotate all credentials, keys and tokens",
        "Run functional and data-integrity tests", "Owner sign-off and enable monitoring"],
        "done": [False, bool(row.hash_match), bool(row.malware_clean), bool(row.before_compromise),
                 False, False, False, False]})


# --------------------------------------------------------------------------------------
# UC-07 Threat intelligence
# --------------------------------------------------------------------------------------
BEHAVIOURS = ["many_logins", "new_device", "phish_lure", "valid_credentials", "exploit_request",
              "bulk_download", "outbound_transfer", "file_encryption"]
TECHNIQUES = {
    "T1110.004 Credential Stuffing": {"many_logins", "new_device"},
    "T1566 Phishing": {"phish_lure", "valid_credentials"},
    "T1078 Valid Accounts": {"valid_credentials", "new_device"},
    "T1190 Exploit Public-Facing Application": {"exploit_request", "bulk_download"},
    "T1041 Exfiltration Over C2 Channel": {"bulk_download", "outbound_transfer"},
    "T1486 Data Encrypted for Impact": {"file_encryption", "outbound_transfer"},
}


def gen_uc07(n, rng):
    profiles = list(TECHNIQUES.values())
    rows = []
    for i in range(n):
        prof = profiles[int(rng.choice(6, p=[0.3, 0.2, 0.18, 0.16, 0.1, 0.06]))]
        flags = [int((b in prof and rng.random() < 0.85) or rng.random() < 0.05) for b in BEHAVIOURS]
        kind = str(rng.choice(["ip", "domain", "file_hash", "email"]))
        value = {"ip": doc_ip(rng, 1)[0], "domain": f"threat{i}.example.com",
                 "file_hash": hashlib.sha256(f"synthetic{i}".encode()).hexdigest(),
                 "email": f"lure{i}@example.net"}[kind]
        age = int(min(rng.exponential(14), 60))
        rows.append([f"IOC-{i+1:06d}", AS_OF - pd.Timedelta(days=age + int(rng.integers(0, 10))), kind, value,
                     str(rng.choice(["ISAC feed", "Internal SOC", "Vendor feed", "Open source"])),
                     round(float(rng.uniform(0.3, 1)), 2), int(rng.poisson(5)) + 1, age] + flags)
    cols = ["indicator_id", "first_seen", "indicator_type", "indicator_value", "source", "source_reliability",
            "sightings", "days_since_seen"] + BEHAVIOURS
    return pd.DataFrame(rows, columns=cols).assign(sim_attack=0)


def score_uc07(df, ctx):
    d = df.copy()
    obs = d[BEHAVIOURS].to_numpy(dtype=float)
    prof = np.array([[1.0 if b in s else 0.0 for b in BEHAVIOURS] for s in TECHNIQUES.values()])
    inter = obs @ prof.T
    union = obs.sum(1)[:, None] + prof.sum(1)[None, :] - inter
    jac = inter / np.maximum(union, 1)
    d["technique"] = np.where(jac.max(1) > 0, np.array(list(TECHNIQUES))[jac.argmax(1)], "Unclassified")
    d["match"] = jac.max(1)
    d["confidence"] = (d.source_reliability * (1 - np.exp(-d.sightings / 5))
                       * np.power(0.5, d.days_since_seen / 14))
    d["risk_score"] = 100 * (0.6 * d.confidence + 0.4 * d["match"])
    d["recommended_action"] = np.select(
        [d.risk_score >= 80, d.risk_score >= 60, d.risk_score >= 35],
        ["Block indicator and hunt for past sightings", "Add to detection rules and hunt",
         "Watchlist"], "Retain for context")
    return d


def forecast(d):
    """Least-squares trend on weekly counts of each technique, projected one week ahead."""
    week = ((AS_OF - d.first_seen).dt.days // 7).clip(lower=0)
    rows = []
    for tech, g in d.groupby("technique"):
        counts = week[g.index].value_counts()
        series = np.array([counts.get(w, 0) for w in (3, 2, 1, 0)], dtype=float)  # oldest -> newest
        slope, intercept = np.polyfit(np.arange(4), series, 1)
        rows.append(dict(technique=tech, week_minus_3=series[0], week_minus_2=series[1], week_minus_1=series[2],
                         latest_week=series[3], slope=round(slope, 2),
                         next_week_forecast=round(max(0.0, intercept + slope * 4), 1)))
    return pd.DataFrame(rows).sort_values("next_week_forecast", ascending=False)


# --------------------------------------------------------------------------------------
# UC-08 Enterprise risk
# --------------------------------------------------------------------------------------
SLA_DAYS = {"Critical": 7, "High": 30, "Medium": 90, "Low": 180}


def gen_uc08(n, rng):
    kinds = ["Claims DB", "Payment API", "Claimant portal", "Admin server", "File share", "Laptop"]
    asset = pick(rng, kinds, n)
    return pd.DataFrame({
        "finding_id": ids("FND", n),
        "asset": [f"{a} {i:02d}" for a, i in zip(asset, rng.integers(1, 9, n))],
        "vulnerability": [f"SYN-VULN-{i:04d}" for i in rng.integers(1, 400, n)],
        "cvss": rng.uniform(2, 10, n).round(1),
        "epss": rng.beta(1, 6, n).round(3),
        "known_exploited": (rng.random(n) < 0.08).astype(int),
        "internet_facing": (rng.random(n) < 0.3).astype(int),
        "asset_criticality": rng.integers(1, 6, n),
        "control_effectiveness": rng.uniform(0, 0.9, n).round(2),
        "days_open": rng.integers(0, 200, n),
        "sim_attack": 0,
    })


def score_uc08(df, ctx):
    d = df.copy()
    base = 0.5 * d.epss + 0.3 * d.known_exploited + 0.2 * d.cvss / 10
    d["likelihood"] = clip01(base * np.where(d.internet_facing == 1, 1.25, 1.0)) * (1 - 0.5 * d.control_effectiveness)
    d["impact"] = d.asset_criticality / 5 * d.cvss / 10
    d["risk_score"] = 100 * np.sqrt(d.likelihood * d.impact)
    d["sla_days"] = band(d.risk_score).map(SLA_DAYS)
    d["overdue"] = (d.days_open > d.sla_days).astype(int)
    d["recommended_action"] = [f"Remediate within {s} days" + (" (OVERDUE - escalate)" if o else "")
                               for s, o in zip(d.sla_days, d.overdue)]
    return d


# --------------------------------------------------------------------------------------
# Use case catalogue
# --------------------------------------------------------------------------------------
def dot(edges, highlight=()):
    lines = ['digraph G { rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" '
             'fillcolor="#E8F0FE" color="#0047AB" fontname="Helvetica"]; edge [color="#555555" fontname="Helvetica"];']
    for h in highlight:
        lines.append(f'"{h}" [fillcolor="#FDE7E9" color="#B00020"];')
    lines += [f'"{a}" -> "{b}";' for a, b in edges]
    return "\n".join(lines) + "}"


def chain(*steps):
    return list(zip(steps, steps[1:]))


FLAG = "1 = yes, 0 = no"

UC = {
    "UC-01": dict(
        title="AI Account Takeover Detection", gen=gen_uc01, score=score_uc01, key="event_id",
        what="Scores each login or account change for signs that someone other than the owner is in control, "
             "using weighted rules plus an Isolation Forest machine-learning anomaly model.",
        prevents="Stops payment redirection by holding risky bank-detail changes before money leaves. "
                 "Stolen or stuffed passwords show up as impossible travel, new devices and failed-login bursts.",
        maryland="Protects claimant accounts and weekly benefit payments when a portal reopens.",
        benefits=["Fewer redirected benefit payments", "Real claimants are challenged only when risk is high",
                  "Investigators get a ranked queue with reasons"],
        diagram=dot(chain("Login or account change", "Signals: travel, device, MFA, failures", "Rules + Isolation Forest",
                          "Risk score 0-100", "Hold payment / step-up MFA", "Analyst review"), ["Hold payment / step-up MFA"]),
        fields=[
            F("event_id", "id", "Unique id of the login event", "Ties alerts and audit entries to one record"),
            F("timestamp", "time", "When the event happened", "Orders activity and supports investigation"),
            F("user_id", "id", "Account identifier", "Groups behaviour by account"),
            F("role", "str", "claimant, employer, staff or admin", "Privileged roles deserve faster review"),
            F("source_ip", "id", "Network address of the request", "Used to block or correlate sources"),
            F("distance_km", "num", "Distance from previous login location", "Numerator of travel speed", 0, 40100),
            F("hours_since_last", "num", "Hours since previous login", "Denominator of travel speed", 0, 100000),
            F("new_device", "flag", FLAG + " (device never seen)", "Attackers usually arrive on new devices", 0, 1),
            F("failed_logins_1h", "num", "Failed logins in the last hour", "Password guessing and stuffing", 0, 1e6),
            F("mfa_passed", "flag", FLAG, "Failed MFA is a strong warning", 0, 1),
            F("bank_account_changed", "flag", FLAG, "The main route to steal payments", 0, 1),
            F("contact_changed", "flag", FLAG + " (email or phone)", "Attackers silence owner notifications", 0, 1),
            F("payment_amount", "num", "Pending payment in US dollars", "Money at risk", 0, 1e9)],
        formulas=[
            ("Travel speed (km/h)", r"v=\dfrac{distance\_km}{\max(hours,0.1)}", "A speed faster than an airliner means two people are using one account. The 0.1 floor avoids divide-by-zero."),
            ("Signal scaling", r"S_{travel}=\min(v/900,1),\ S_{fail}=\min(f/10,1),\ S_{change}=0.7\,bank+0.3\,contact,\ S_{pay}=\min(amt/5000,1)\cdot bank", "Puts every signal on a 0-1 scale so they can be added. Payment counts only when the bank account changed."),
            ("Rule score", r"R=100(0.20S_{travel}+0.15S_{fail}+0.15S_{device}+0.15S_{mfa}+0.25S_{change}+0.10S_{pay})", "Weights sum to 1. Account change carries most weight because it moves money."),
            ("Final risk", r"Risk=0.7R+0.3A;\ \ Risk\ge85\ \text{if bank changed, new device and MFA failed}", "A is the Isolation Forest score (unusualness, 0-100). Rules dominate so results stay explainable.")],
        worked=["speed_kmh", "S_travel", "S_fail", "S_device", "S_mfa", "S_change", "S_pay", "rule_score", "ml_score", "risk_score"]),
    "UC-02": dict(
        title="API Security & Abuse Detection", gen=gen_uc02, score=score_uc02, key="window_id",
        what="Examines one-minute windows of API traffic per client for flooding, credential abuse, access to "
             "other people's records and bulk extraction.",
        prevents="Catches automated tools that harvest claimant data through legitimate-looking API calls, "
                 "so tokens can be revoked before large volumes leave.",
        maryland="Unemployment portals expose claimant and payment APIs that automated attackers can probe at speed.",
        benefits=["Limits size of a data breach", "Protects availability for real users",
                  "Shows which endpoints need stronger authorization"],
        diagram=dot(chain("API client", "API gateway logs", "Rate / auth / object / volume checks", "Risk score",
                          "Throttle or revoke token", "SOC ticket"), ["Throttle or revoke token"]),
        fields=[
            F("window_id", "id", "Unique id of the traffic window", "Record key"),
            F("timestamp", "time", "Start of window", "Timeline"),
            F("client_id", "id", "API key or application", "Who to throttle or revoke"),
            F("endpoint", "str", "API path called", "Shows what data was targeted"),
            F("source_ip", "id", "Calling address", "Blocking and correlation"),
            F("requests_per_min", "num", "Requests in the minute", "Flooding and scraping", 0, 1e9),
            F("rate_limit", "num", "Allowed requests per minute", "Baseline for the client", 1, 1e9),
            F("error_rate", "num", "Fraction of failed responses (0-1)", "Probing causes errors", 0, 1),
            F("auth_failures", "num", "Rejected authentications", "Credential guessing", 0, 1e9),
            F("forbidden_object_requests", "num", "Requests for records the caller does not own", "Broken object-level authorization attempts", 0, 1e9),
            F("records_returned", "num", "Records sent back", "Size of possible data extraction", 0, 1e12),
            F("token_valid", "flag", FLAG, "Invalid token with data returned is a serious defect", 0, 1),
            F("sensitive_endpoint", "flag", FLAG, "Raises weight for PII and payment data", 0, 1)],
        formulas=[
            ("Robust z-score of records", r"z=\dfrac{x-median}{1.4826\cdot MAD}", "MAD is the median absolute deviation. Unlike mean and standard deviation, attackers' huge values do not distort the baseline."),
            ("Signal scaling", r"S_{rate}=\min\left(\tfrac{rpm/limit-1}{4},1\right),\ S_{auth}=\tfrac{a}{20},\ S_{obj}=\tfrac{o}{10},\ S_{extract}=\tfrac{z}{10},\ S_{err}=\tfrac{e}{0.5}\ (each\ 0..1)", "Each signal is zero in normal use and reaches 1 at a clearly abusive level."),
            ("Rule score", r"R=\min(100,\ 100\,m\,(0.20S_{rate}+0.20S_{auth}+0.20S_{obj}+0.25S_{extract}+0.05S_{err}+0.10S_{token}))", "m = 1.15 for sensitive endpoints, else 1. Extraction weighs most because it is the harm."),
            ("Final risk", r"Risk=0.7R+0.3A;\ \ Risk\ge85\ \text{if token invalid and records returned}", "A is the Isolation Forest score.")],
        worked=["records_z", "S_rate", "S_auth", "S_object", "S_extract", "S_error", "S_token", "rule_score", "ml_score", "risk_score"]),
    "UC-03": dict(
        title="Graph-Based Attack Path Analysis", gen=gen_uc03, score=score_uc03, key="edge_id",
        what="Builds a directed graph of IPs, users, devices, APIs, servers, databases and transactions, then finds "
             "the most likely route from the internet to each critical asset.",
        prevents="Shows which single links, if broken, remove the most risk, so defenders act before an attacker "
                 "walks the path.",
        maryland="Reveals how a portal account or vendor component could lead to claimant data or payments.",
        benefits=["Targets limited budget at chokepoints", "Makes lateral movement visible to leadership",
                  "Supports network segmentation planning"],
        diagram=dot(chain("Internet", "IP", "User", "Device", "API", "Server", "Database", "Transaction"), ["Database", "Transaction"]),
        fields=[
            F("edge_id", "id", "Unique id of the relationship", "Record key"),
            F("source", "id", "Starting node", "Where the step begins"),
            F("source_type", "str", "internet, ip, user, device, api, server or database", "'internet' marks entry points"),
            F("target", "id", "Ending node", "Where the step leads"),
            F("target_type", "str", "Type of the target", "Helps interpret the hop"),
            F("relation", "str", "How the nodes connect", "Explains the technique"),
            F("exploit_probability", "num", "Estimated chance the step can be abused (0-1)", "Base likelihood", 0, 1),
            F("control_strength", "num", "How well controls block it (0-1)", "Reduces likelihood", 0, 1),
            F("target_criticality", "num", "Business value of target, 1-5", "4 and 5 are treated as crown jewels", 1, 5)],
        formulas=[
            ("Effective probability", r"p=exploit\_probability\times(1-control\_strength)", "A strong control shrinks the chance that a weakness is usable."),
            ("Path cost", r"c=-\ln p", "Turns multiplying probabilities into adding costs, so Dijkstra's shortest path is the most likely attack path."),
            ("Path probability and risk", r"P=\prod_i p_i,\qquad PathRisk=100\cdot P\cdot criticality/5", "Every hop must succeed, so longer paths are less likely."),
            ("Edge risk", r"Risk=100\cdot p\cdot criticality/5", "Ranks individual links. Chokepoint value is the sum of path risk carried by a link.")],
        worked=["p_effective", "path_cost", "risk_score"]),
    "UC-04": dict(
        title="Zero Trust Continuous Verification", gen=gen_uc04, score=score_uc04, key="access_id",
        what="Re-checks identity, device, location, behaviour, session age and privilege on every request for a "
             "sensitive resource, then allows, challenges or denies.",
        prevents="A stolen password or hijacked session is not enough: the device, context and privilege must also pass.",
        maryland="Guards staff and vendor access to claimant data and the payment engine.",
        benefits=["Smaller blast radius from stolen credentials", "Least-privilege enforcement",
                  "Clear decision record for auditors"],
        diagram=dot(chain("Access request", "Identity", "Device", "Context + behaviour", "Policy engine", "Allow / MFA / Deny", "Protected resource"), ["Policy engine"]),
        fields=[
            F("access_id", "id", "Unique request id", "Record key"),
            F("timestamp", "time", "Request time", "Audit timeline"),
            F("user_id", "id", "Person or service", "Accountability"),
            F("resource", "str", "What is requested", "Context for the decision"),
            F("sensitivity", "num", "1 (public) to 5 (most sensitive)", "Sets the trust required", 1, 5),
            F("identity_assurance", "num", "Strength of authentication (0-1)", "Passkey is high, password only is low", 0, 1),
            F("device_compliant", "flag", FLAG, "Unmanaged devices cannot be trusted", 0, 1),
            F("patch_age_days", "num", "Days since last patch", "Old patches mean exploitable devices", 0, 100000),
            F("location_risk", "num", "Risk of network or location (0-1)", "Unusual places lower trust", 0, 1),
            F("behaviour_risk", "num", "Deviation from normal behaviour (0-1)", "Detects hijacked sessions", 0, 1),
            F("session_age_min", "num", "Minutes since authentication", "Old sessions must re-verify", 0, 1e7),
            F("privilege_requested", "num", "Access level asked for", "Compared with role", 0, 100),
            F("role_privilege", "num", "Level the role allows", "Least privilege limit", 0, 100)],
        formulas=[
            ("Device trust", r"T_d=0.6\cdot compliant+0.4\cdot\max(0,1-patch\_days/90)", "Compliance matters most; patch freshness fades to zero at 90 days."),
            ("Trust score", r"T=100(0.30I+0.25T_d+0.15(1-loc)+0.15(1-beh)+0.15\max(0,1-age/480))", "Identity and device carry most weight. Sessions fade out after 8 hours."),
            ("Required trust", r"T_{req}=40+10\cdot sensitivity", "More sensitive data needs more trust (50 to 90)."),
            ("Decision", r"Deny\ if\ privilege>role\ or\ (noncompliant\wedge sens\ge4);\ Allow\ if\ T\ge T_{req};\ MFA\ if\ T\ge T_{req}-15;\ else\ Deny", "Hard rules cannot be out-scored. Risk = 100 - T (at least 80 on a hard deny).")],
        worked=["T_identity", "T_device", "T_location", "T_behaviour", "T_session", "trust_score", "required_trust", "decision", "risk_score"]),
    "UC-05": dict(
        title="SIEM/SOAR Intelligent Incident Response", gen=gen_uc05, score=score_uc05, key="event_id",
        what="Groups related alerts on the same host or account into incidents, scores them and proposes a "
             "containment playbook that an analyst must approve.",
        prevents="Connects weak signals that look harmless alone and shortens the time from detection to containment.",
        maryland="Gives one picture across identity, API, endpoint and firewall tools during a fast-moving attack.",
        benefits=["Less alert fatigue", "Faster, consistent containment", "Human approval prevents harmful automation"],
        diagram=dot(chain("Alerts from tools", "Correlate by entity + time", "Score incident", "Recommend playbook", "Analyst approval", "Ticket to response team"), ["Analyst approval"]),
        fields=[
            F("event_id", "id", "Alert id", "Record key"),
            F("timestamp", "time", "Alert time", "Used for the correlation window"),
            F("entity", "id", "Host or account affected", "Correlation key"),
            F("source_system", "str", "Tool that raised it", "Agreement between tools raises confidence"),
            F("event_type", "str", ", ".join(PLAYBOOK), "Selects the playbook"),
            F("severity", "num", "1-5", "Potential damage", 1, 5),
            F("confidence", "num", "Chance the alert is real (0-1)", "Discounts noisy tools", 0, 1),
            F("asset_criticality", "num", "1-5", "Business importance", 1, 5)],
        formulas=[
            ("Correlation", r"same\ entity\ \wedge\ \Delta t\le window \Rightarrow same\ incident", "An attacker's steps cluster in time on the same target."),
            ("Weighted severity", r"w=severity\times confidence", "A severe but doubtful alert counts less."),
            ("Incident score", r"Risk=\min\left(100,\ \tfrac{\max w}{5}50+10(types-1)+5(sources-1)+4\cdot criticality\right)", "More distinct techniques and more independent tools mean a likelier real incident.")],
        worked=["incident_id", "weighted_severity", "events", "max_weighted", "types", "sources", "crit", "risk_score"]),
    "UC-06": dict(
        title="Automated Recovery Orchestration", gen=gen_uc06, score=score_uc06, key="service_id",
        what="Validates backups, orders services for restoration by priority and dependency, generates checklists "
             "and tracks progress.",
        prevents="Prevents re-infection from restoring a compromised backup and shortens outages.",
        maryland="Plans the safe return of an offline benefits portal, payment-critical services first.",
        benefits=["Shorter disruption for claimants", "No restore from unverified backups", "Shared live status for leadership"],
        diagram=dot(chain("Backups", "Checksum + malware scan + restore test + date", "Priority + dependencies", "Ordered checklist", "Restore", "Validate + monitor"), ["Checksum + malware scan + restore test + date"]),
        fields=[
            F("service_id", "id", "Service key", "Record key"),
            F("service_name", "str", "Business service", "Readable name"),
            F("tier", "num", "1 (vital) to 3", "Business importance", 1, 3),
            F("people_affected", "num", "People depending on the service", "Public impact", 0, 1e9),
            F("payment_critical", "flag", FLAG, "Benefit payments depend on it", 0, 1),
            F("rto_hours", "num", "Recovery time objective", "Target maximum outage", 1, 1e6),
            F("downtime_hours", "num", "Hours already down", "Urgency", 0, 1e6),
            F("backup_time", "time", "When the candidate backup was taken", "Must predate compromise"),
            F("hash_match", "flag", FLAG + " (checksum equals record)", "Detects tampering", 0, 1),
            F("malware_clean", "flag", FLAG + " (scan found nothing)", "Avoids re-infection", 0, 1),
            F("restore_tested", "flag", FLAG, "Proves the backup actually works", 0, 1),
            F("depends_on", "str", "Service ids required first, ';' separated", "Controls order"),
            F("status", "str", ", ".join(STATUSES), "Tracks progress")],
        formulas=[
            ("Clean backup", r"Clean=hash\times scan\times tested\times[backup<compromise]", "All four must pass; any zero blocks the restore."),
            ("Priority", r"P=100\left(0.35\tfrac{4-tier}{3}+0.25\min(\tfrac{people}{16000},1)+0.20\,pay+0.20\min(\tfrac{down}{RTO},1)\right)", "Balances importance, public impact, payments and missed targets."),
            ("Restore order", r"P^{eff}_s=\max(P_s,\ P^{eff}_{dependents})", "Topological sort: prerequisites first, most urgent first among those ready."),
            ("Progress and data loss", r"Progress=\tfrac{\sum P_{restored}}{\sum P},\qquad Loss_h=t_{compromise}-t_{backup}", "Weighted progress reflects value restored, not just a count.")],
        worked=["before_compromise", "backup_clean", "data_loss_hours", "priority", "restore_order", "risk_score"]),
    "UC-07": dict(
        title="AI Threat Intelligence & Prediction", gen=gen_uc07, score=score_uc07, key="indicator_id",
        what="Rates threat indicators by reliability, frequency and freshness, matches observed behaviour to MITRE "
             "ATT&CK techniques and projects next week's volume.",
        prevents="Lets teams block and hunt for likely techniques before they succeed.",
        maryland="With many states hit in one week, shared indicators can give early warning.",
        benefits=["Prioritized blocking list", "Common language through ATT&CK", "Early sign of rising techniques"],
        diagram=dot(chain("Threat feeds + SOC", "Confidence decay", "Behaviour match to ATT&CK", "Trend forecast", "Block / hunt"), ["Behaviour match to ATT&CK"]),
        fields=[
            F("indicator_id", "id", "Record key", "Traceability"),
            F("first_seen", "time", "First observation", "Feeds weekly trend"),
            F("indicator_type", "str", "ip, domain, file_hash, email", "Decides where to block"),
            F("indicator_value", "str", "The indicator itself (synthetic ones are reserved or fake)", "What to hunt for"),
            F("source", "str", "Feed name", "Provenance"),
            F("source_reliability", "num", "Trust in the source (0-1)", "Weights the claim", 0, 1),
            F("sightings", "num", "Times observed", "Corroboration", 0, 1e9),
            F("days_since_seen", "num", "Age of last sighting", "Old indicators go stale", 0, 1e5)]
        + [F(b, "flag", FLAG, "Behaviour used for technique matching", 0, 1) for b in BEHAVIOURS],
        formulas=[
            ("Confidence", r"C=reliability\times(1-e^{-sightings/5})\times 0.5^{days/14}", "Repeated sightings raise confidence with diminishing returns; it halves every 14 days."),
            ("Technique match (Jaccard)", r"J=\dfrac{|observed\cap technique|}{|observed\cup technique|}", "Penalizes both missing and extra behaviours."),
            ("Threat score", r"Risk=100(0.6C+0.4J_{max})", "Trust in the indicator matters more than the pattern."),
            ("Forecast", r"\hat y_{next}=\max(0,\ a+b\cdot 4)", "Least-squares line through the last four weekly counts. A simple trend, not a guarantee.")],
        worked=["technique", "match", "confidence", "risk_score"]),
    "UC-08": dict(
        title="Enterprise Cyber Risk Assessment", gen=gen_uc08, score=score_uc08, key="finding_id",
        what="Scores vulnerabilities by likelihood and business impact, sets remediation deadlines and produces an "
             "executive report.",
        prevents="Fixes the weaknesses attackers are most likely to use on the assets that matter most.",
        maryland="Supports an after-action plan and funding requests with evidence.",
        benefits=["Defensible remediation priorities", "Overdue items are visible", "Board-ready reporting"],
        diagram=dot(chain("Scanner + asset inventory", "Likelihood", "Impact", "Risk score + SLA", "Remediation plan", "Executive report"), ["Risk score + SLA"]),
        fields=[
            F("finding_id", "id", "Record key", "Traceability"),
            F("asset", "str", "Affected system", "Owner assignment"),
            F("vulnerability", "str", "CVE or scanner id (SYN- ids are fictional)", "What to fix"),
            F("cvss", "num", "Technical severity 0-10", "Damage potential", 0, 10),
            F("epss", "num", "Probability of exploitation in 30 days (0-1)", "Likelihood", 0, 1),
            F("known_exploited", "flag", FLAG + " (e.g. on CISA KEV list)", "Attackers already use it", 0, 1),
            F("internet_facing", "flag", FLAG, "Reachable by anyone", 0, 1),
            F("asset_criticality", "num", "1-5", "Business value", 1, 5),
            F("control_effectiveness", "num", "Compensating controls (0-1)", "Lowers likelihood", 0, 1),
            F("days_open", "num", "Days since found", "SLA tracking", 0, 1e6)],
        formulas=[
            ("Likelihood", r"L=\min(1,(0.5EPSS+0.3KEV+0.2\tfrac{CVSS}{10})\,x)\,(1-0.5\,control)", "x = 1.25 if internet facing. Controls can at most halve likelihood because controls fail."),
            ("Impact", r"I=\dfrac{criticality}{5}\times\dfrac{CVSS}{10}", "Severe flaws on vital assets hurt most."),
            ("Risk", r"Risk=100\sqrt{L\times I}", "Geometric mean: both must be high for a high score."),
            ("Remediation SLA", r"Critical\ 7d,\ High\ 30d,\ Medium\ 90d,\ Low\ 180d;\ \ overdue=days\_open>SLA", "Example policy. Set it to your agency's standard.")],
        worked=["likelihood", "impact", "risk_score", "sla_days", "overdue"]),
}


# --------------------------------------------------------------------------------------
# Data handling, security helpers
# --------------------------------------------------------------------------------------
def make_data(code, n, seed):
    return UC[code]["gen"](int(n), np.random.default_rng([int(seed), int(code[-2:])]))


def validate(code, raw):
    """Check an uploaded or queried table against the schema. Returns (clean rows, problems)."""
    fields = UC[code]["fields"]
    raw = raw.rename(columns=lambda c: str(c).strip())
    missing = [f["name"] for f in fields if f["name"] not in raw.columns]
    if missing:
        return None, [f"Missing columns: {', '.join(missing)}"]
    d = raw[[f["name"] for f in fields]].copy()  # unknown columns are dropped (data minimisation)
    bad = pd.Series(False, index=d.index)
    problems = []
    for f in fields:
        c = f["name"]
        if f["kind"] in ("num", "flag"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
            wrong = d[c].isna() | ~np.isfinite(d[c].fillna(0))
            if f["lo"] is not None:
                wrong |= (d[c] < f["lo"]) | (d[c] > f["hi"])
            if f["kind"] == "flag":
                wrong |= ~d[c].isin([0, 1])
        elif f["kind"] == "time":
            d[c] = pd.to_datetime(d[c], errors="coerce", utc=True, format="mixed").dt.tz_localize(None)
            wrong = d[c].isna()
        else:
            d[c] = d[c].fillna("").astype(str).str.slice(0, 300)
            wrong = (d[c] == "") & (c != "depends_on")
        if wrong.any():
            problems.append(f"{c}: {int(wrong.sum())} invalid value(s)")
        bad |= wrong
    key = UC[code]["key"]
    dup = d[key].duplicated()
    if dup.any():
        problems.append(f"{key}: {int(dup.sum())} duplicate id(s)")
    d = d[~(bad | dup)].reset_index(drop=True)
    for f in fields:
        if f["kind"] == "flag" and len(d):
            d[f["name"]] = d[f["name"]].astype(int)
    return d, problems


PSEUDONYM_COLS = {"user_id", "source_ip", "client_id"}


def pseudonymize(d, key: str):
    """Replace personal identifiers with keyed HMAC tokens (same input gives same token)."""
    d = d.copy()
    for c in PSEUDONYM_COLS & set(d.columns):
        d[c] = d[c].astype(str).map(
            lambda v: "p_" + hmac.new(key.encode(), v.encode(), hashlib.sha256).hexdigest()[:16])
    if {"source_type", "target_type"} <= set(d.columns):
        for c, t in (("source", "source_type"), ("target", "target_type")):
            m = d[t].str.lower().isin(["user", "ip"])
            d.loc[m, c] = d.loc[m, c].map(
                lambda v: "p_" + hmac.new(key.encode(), str(v).encode(), hashlib.sha256).hexdigest()[:16])
    return d


def audit(user, action, detail):
    """Append a hash-chained audit entry. Editing any earlier line breaks the chain."""
    path = os.getenv("KNET_AUDIT_FILE", "knet_audit.jsonl")
    prev = "0" * 64
    if os.path.exists(path):
        with open(path, "rb") as fh:
            lines = fh.read().splitlines()
        if lines:
            prev = json.loads(lines[-1])["hash"]
    entry = dict(time=datetime.now(timezone.utc).isoformat(timespec="seconds"), user=user, action=action,
                 detail=detail, prev=prev)
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def verify_audit(path):
    prev = "0" * 64
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            e = json.loads(line)
            h = e.pop("hash")
            if e["prev"] != prev or hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest() != h:
                return False
            prev = h
    return True


# --------------------------------------------------------------------------------------
# Reports and exports
# --------------------------------------------------------------------------------------
def safe_csv(df) -> bytes:
    """CSV with spreadsheet formula injection neutralised."""
    d = df.copy()
    for c in d.columns:
        if not pd.api.types.is_numeric_dtype(d[c]) and not pd.api.types.is_datetime64_any_dtype(d[c]):
            d[c] = d[c].astype(str).map(lambda v: "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v)
    return d.to_csv(index=False).encode("utf-8-sig")


def clean_text(v):
    if isinstance(v, float):
        v = f"{v:,.3f}".rstrip("0").rstrip(".")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v))


def summary_stats(code, d):
    base = [("Records analysed", f"{len(d):,}")]
    counts = band(d.risk_score).value_counts()
    base += [(f"{b} risk records", f"{int(counts.get(b, 0)):,}") for b in BANDS]
    if code == "UC-01":
        base.append(("Payments in records scoring 60+", f"${d.loc[d.risk_score >= 60, 'payment_amount'].sum():,.0f}"))
    if code == "UC-02":
        base.append(("Records returned in windows scoring 60+", f"{int(d.loc[d.risk_score >= 60, 'records_returned'].sum()):,}"))
    if code == "UC-04":
        base += [(f"Decision: {k}", f"{v:,}") for k, v in d.decision.value_counts().items()]
    if code == "UC-05":
        inc = incidents(d)
        base += [("Incidents", f"{len(inc):,}"), ("Incidents scoring 60+", f"{int((inc.risk_score >= 60).sum()):,}")]
    if code == "UC-06":
        done = d.status.isin(["Restored", "Validated"])
        base += [("Weighted recovery progress", f"{100 * d.priority[done].sum() / max(d.priority.sum(), 1e-9):.1f}%"),
                 ("Services blocked by unclean backup", f"{int(((d.backup_clean == 0) & ~done).sum()):,}")]
    if code == "UC-08":
        base.append(("Overdue findings", f"{int(d.overdue.sum()):,}"))
    return base


def detection_quality(d):
    truth = d.sim_attack == 1
    pred = d.risk_score >= 60
    tp, fp, fn = int((truth & pred).sum()), int((~truth & pred).sum()), int((truth & ~pred).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return dict(tp=tp, fp=fp, fn=fn, precision=precision, recall=recall)


def top_table(code, d, rows):
    key = UC[code]["key"]
    if code == "UC-05":
        t = incidents(d)[["incident_id", "entity", "events", "risk_score", "actions"]]
    else:
        extra = {"UC-01": ["user_id"], "UC-02": ["client_id", "endpoint"], "UC-03": ["source", "target"],
                 "UC-04": ["user_id", "resource", "decision"], "UC-06": ["service_name", "restore_order", "status"],
                 "UC-07": ["indicator_type", "technique"], "UC-08": ["asset", "vulnerability"]}[code]
        t = d.sort_values("restore_order" if code == "UC-06" else "risk_score", ascending=code == "UC-06")
        t = t[[key] + extra + ["risk_score", "recommended_action"]]
    return t.head(rows).round({"risk_score": 1})


def report_sections(code, d, meta, rows):
    u = UC[code]
    return [
        ("Purpose", [u["what"], "How it helps: " + u["prevents"], "Relevance: " + u["maryland"]]),
        ("Data source", [meta]),
        ("Key results", [f"{k}: {v}" for k, v in summary_stats(code, d)]),
        ("Real-world benefits", u["benefits"]),
        ("Formulas", [f"{n}: {plain(f)} - {why}" for n, f, why in u["formulas"]]),
        ("Field dictionary", [f"{f['name']}: {f['meaning']}. {f['relevance']}." for f in u["fields"]]),
        ("Limitations", ["Weights and thresholds are starting points and must be calibrated on your own data.",
                         "Recommendations require human review. No action is executed by this application."]),
    ], top_table(code, d, rows)


def plain(latex):
    s = re.sub(r"\\d?t?frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", latex)
    for a, b in [("\\dfrac", ""), ("\\tfrac", ""), ("\\cdot", "*"), ("\\times", "x"), ("\\min", "min"),
                 ("\\max", "max"), ("\\ge", ">="), ("\\le", "<="), ("\\wedge", "and"), ("\\cap", "AND"),
                 ("\\cup", "OR"), ("\\prod_i", "product of"), ("\\sum", "sum"), ("\\sqrt", "sqrt"), ("\\ln", "ln"),
                 ("\\Delta", "delta"), ("\\Rightarrow", "=>"), ("\\left", ""), ("\\right", ""), ("\\text", ""),
                 ("\\hat", ""), ("\\qquad", "; "), ("\\ ", " "), ("\\,", " "), ("\\_", "_"), ("{", "("), ("}", ")"),
                 ("\\", "")]:
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def chart_png(d) -> bytes:
    counts = band(d.risk_score).value_counts().reindex(BANDS, fill_value=0)
    fig = Figure(figsize=(8, 3), dpi=150)
    ax = fig.subplots()
    bars = ax.bar(BANDS, counts.values, color=[BAND_COLORS[b] for b in BANDS])
    ax.bar_label(bars)
    ax.set_title("Records by risk band")
    ax.spines[["top", "right"]].set_visible(False)
    ax.margins(y=0.15)
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png")
    return buf.getvalue()


def to_txt(code, d, meta, rows) -> bytes:
    sections, table = report_sections(code, d, meta, rows)
    out = [APP_NAME, CREDIT, DISCLAIMER, f"{code} {UC[code]['title']}", "=" * 78]
    for head, lines in sections:
        out += ["", head.upper(), "-" * len(head)] + [f"* {line}" for line in lines]
    out += ["", f"TOP {len(table)} RESULTS", "-" * 14]
    for i, r in enumerate(table.to_dict("records"), 1):
        out.append(f"{i}. " + " | ".join(f"{k}={clean_text(v)}" for k, v in r.items()))
    return clean_text("\n".join(out)).encode("utf-8")


def to_docx(code, d, meta, rows) -> bytes:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.shared import Inches, Pt, RGBColor

    sections, table = report_sections(code, d, meta, rows)
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    sec.left_margin = sec.right_margin = Inches(0.7)
    doc.styles["Normal"].font.size = Pt(10)
    for text, size in ((APP_NAME, 26), (CREDIT, 16)):
        run = doc.add_paragraph().add_run(text)
        run.bold, run.font.size, run.font.color.rgb = True, Pt(size), RGBColor(0x00, 0x47, 0xAB)
    doc.add_paragraph(DISCLAIMER)
    doc.add_heading(f"{code} {UC[code]['title']}", level=1)
    for head, lines in sections:
        doc.add_heading(head, level=2)
        for line in lines:
            doc.add_paragraph(clean_text(line), style="List Bullet")
        if head == "Key results":
            doc.add_picture(io.BytesIO(chart_png(d)), width=Inches(7.5))
    doc.add_heading(f"Top {len(table)} results", level=2)
    t = doc.add_table(rows=1, cols=len(table.columns))
    t.style = "Light Grid Accent 1"
    for cell, col in zip(t.rows[0].cells, table.columns):
        cell.text = col
    for rec in table.itertuples(index=False):
        for cell, v in zip(t.add_row().cells, rec):
            cell.text = clean_text(v)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def to_pdf(code, d, meta, rows) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

    sections, table = report_sections(code, d, meta, rows)
    css = getSampleStyleSheet()
    blue = colors.HexColor(BLUE)
    big = ParagraphStyle("big", parent=css["Title"], textColor=blue, fontSize=26, leading=30)
    sub = ParagraphStyle("sub", parent=css["Title"], textColor=blue, fontSize=15, leading=19)
    cell = ParagraphStyle("cell", parent=css["BodyText"], fontSize=7, leading=8.5)
    P = lambda s, st_=css["BodyText"]: Paragraph(escape(clean_text(s)), st_)
    story = [P(APP_NAME, big), P(CREDIT, sub), P(DISCLAIMER), P(f"{code} {UC[code]['title']}", css["Heading1"])]
    for head, lines in sections:
        story.append(P(head, css["Heading2"]))
        story += [P("• " + line) for line in lines]
        if head == "Key results":
            story += [Spacer(1, 8), Image(io.BytesIO(chart_png(d)), width=7 * inch, height=2.625 * inch)]
    story.append(P(f"Top {len(table)} results", css["Heading2"]))
    weights = [3.2 if c in ("recommended_action", "actions") else 1 for c in table.columns]
    widths = [9.8 * inch * w / sum(weights) for w in weights]
    data = [[P(c, cell) for c in table.columns]] + [[P(v, cell) for v in r] for r in table.itertuples(index=False)]
    tbl = LongTable(data, colWidths=widths, repeatRows=1)
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8F0FE"))]))
    story.append(tbl)

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.6 * inch, 0.4 * inch, f"{APP_NAME} | Confidential - handle per data policy")
        canvas.drawRightString(10.4 * inch, 0.4 * inch, f"Page {doc.page}")

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=landscape(letter), leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                      title=f"{APP_NAME} {code}", author="Randy Singh, KNet consulting").build(
        story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


# --------------------------------------------------------------------------------------
# Production mode: authentication and data sources
# --------------------------------------------------------------------------------------
def csv_env(name):
    return {x.strip().lower() for x in os.getenv(name, "").split(",") if x.strip()}


def production_user():
    """Return (user, is_approver) or stop the app. Production is closed unless deliberately configured."""
    if os.getenv("KNET_ALLOW_PRODUCTION") != "1":
        st.error("Production mode is disabled on this installation.")
        st.info("An administrator enables it by setting KNET_ALLOW_PRODUCTION=1 and configuring sign-in. "
                "See 'Production Setup' in the left menu.")
        st.stop()
    local = st.get_option("server.address") in ("localhost", "127.0.0.1")
    if os.getenv("KNET_LOCAL_TEST") == "1" and local:
        st.warning("LOCAL TEST: sign-in is bypassed because the server only listens on this computer. "
                   "Never use this with real personal data.")
        return "local-tester", True
    try:
        if not st.user.is_logged_in:
            st.info("Sign in with your organization account to use production data.")
            st.button("Sign in", on_click=st.login, type="primary")
            st.stop()
        email = str(st.user.get("email", "")).lower()
    except Exception:  # no [auth] section configured
        st.error("Sign-in is not configured. Add an [auth] section to .streamlit/secrets.toml.")
        st.stop()
    approvers = csv_env("KNET_APPROVERS")
    if email not in csv_env("KNET_ALLOWED_USERS") | approvers:
        st.error("Your account is not authorized for this application.")
        st.stop()
    st.sidebar.button("Sign out", on_click=st.logout)
    return email, email in approvers


def production_data(code, user):
    key = os.getenv("KNET_PSEUDONYM_KEY", "")
    if len(key) < 32:
        st.error("Set KNET_PSEUDONYM_KEY (32+ random characters) before loading real data.")
        st.stop()
    st.subheader("Load real data")
    fields = [f["name"] for f in UC[code]["fields"]]
    st.download_button("Download CSV template", ",".join(fields) + "\n", f"{code}_template.csv", "text/csv",
                       on_click="ignore")
    source = st.radio("Source", ["CSV upload", "Read-only database"], horizontal=True)
    raw = None
    if source == "CSV upload":
        up = st.file_uploader("CSV file (max 100,000 rows)", type=["csv"], key=f"up_{code}")
        if up is not None:
            try:
                raw = pd.read_csv(up, nrows=100_001)
            except Exception as exc:
                st.error(f"Could not read the file as CSV ({type(exc).__name__}).")
                st.stop()
    else:
        suffix = code.replace("-", "")
        url, query = os.getenv("KNET_DB_URL", ""), os.getenv(f"KNET_QUERY_{suffix}", "")
        st.caption(f"Connection and query come from server settings KNET_DB_URL and KNET_QUERY_{suffix}. "
                   "Users cannot type SQL here.")
        if not (url and query):
            st.info("Database source is not configured for this use case.")
        elif st.button("Run configured query"):
            try:
                from sqlalchemy import create_engine, text
                engine = create_engine(url)
                with engine.connect() as conn:
                    chunks = pd.read_sql_query(text(query), conn, chunksize=100_001)
                    st.session_state[f"db_{code}"] = next(iter(chunks))
                engine.dispose()
            except Exception as exc:  # never echo connection details to the screen
                st.error(f"Database read failed ({type(exc).__name__}). Check server logs and settings.")
        raw = st.session_state.get(f"db_{code}")
    if raw is None:
        st.stop()
    if len(raw) > 100_000:
        st.error("More than 100,000 rows. Narrow the extract.")
        st.stop()
    d, problems = validate(code, raw)
    for p in problems:
        st.warning(p)
    if d is None or d.empty:
        st.error("No valid rows to analyse.")
        st.stop()
    d = pseudonymize(d, key)
    d["sim_attack"] = 0
    digest = hashlib.sha256(pd.util.hash_pandas_object(d, index=False).values.tobytes()).hexdigest()[:12]
    if st.session_state.get("last_load") != (code, digest):
        audit(user, "load_data", f"{code} rows={len(d)} rejected={len(raw) - len(d)} digest={digest}")
        st.session_state["last_load"] = (code, digest)
    st.success(f"{len(d):,} valid rows loaded ({len(raw) - len(d):,} rejected). Identifiers are pseudonymized.")
    return d


# --------------------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------------------
def header():
    st.markdown(
        f"""<div style="border-bottom:4px solid {BLUE};margin-bottom:1rem;padding-bottom:.6rem;">
        <div style="color:{BLUE};font-size:2.7rem;font-weight:800;line-height:1.15;">&#128737; {APP_NAME}</div>
        <div style="color:{BLUE};font-size:1.9rem;font-weight:700;">{CREDIT}</div>
        <div style="font-size:.85rem;opacity:.75;">{DISCLAIMER}</div></div>""",
        unsafe_allow_html=True)


@st.cache_data(show_spinner="Generating and scoring synthetic data...", max_entries=24)
def demo_results(code, n, seed, window_min, compromise):
    return UC[code]["score"](make_data(code, n, seed), dict(window_min=window_min, compromise_time=compromise))


def tab_overview(code):
    u = UC[code]
    a, b = st.columns(2)
    with a:
        st.markdown("#### What this use case is")
        st.write(u["what"])
        st.markdown("#### How it helps prevent a cyber attack")
        st.write(u["prevents"])
    with b:
        st.markdown("#### Real-world benefits")
        st.markdown("\n".join(f"- {x}" for x in u["benefits"]))
        st.markdown("#### Relevance to the Maryland incident")
        st.info(u["maryland"])
    st.markdown("#### Concept diagram")
    st.graphviz_chart(u["diagram"], width="stretch")


def tab_data(code, d, demo):
    u = UC[code]
    raw_cols = [f["name"] for f in u["fields"]]
    st.markdown(f"#### {'Entire synthetic' if demo else 'Loaded'} dataset: {len(d):,} records")
    st.caption("Scroll to see every row. Click a column header to sort; use the table toolbar to search.")
    cols = raw_cols + (["sim_attack"] if demo and code in ("UC-01", "UC-02", "UC-03", "UC-04", "UC-05") else [])
    st.dataframe(d[cols].sort_values(u["key"]), hide_index=True, width="stretch", height=420)
    if "sim_attack" in cols:
        st.caption("sim_attack marks records the generator deliberately made hostile. Scoring never reads it.")
    st.markdown("#### Record inspector")
    rid = st.selectbox("Choose a record", d.sort_values("risk_score", ascending=False)[u["key"]].head(2000),
                       key=f"rec_{code}", help="Listed highest risk first (top 2,000).")
    row = d[d[u["key"]] == rid].iloc[0]
    st.metric("Risk score", f"{row.risk_score:.1f} / 100", band(pd.Series([row.risk_score])).iloc[0], delta_color="off")
    st.table(pd.DataFrame([{"Field": f["name"], "Value": clean_text(row[f["name"]]), "Meaning": f["meaning"],
                            "Relevance to this record": f["relevance"]} for f in u["fields"]]).set_index("Field"))
    st.success(f"Recommended action: {row.recommended_action}")


def tab_formulas(code, d):
    u = UC[code]
    st.markdown("#### Field dictionary")
    st.table(pd.DataFrame([{"Field": f["name"], "Type": f["kind"], "Meaning": f["meaning"],
                            "Why it matters": f["relevance"]} for f in u["fields"]]).set_index("Field"))
    st.markdown("#### Formulas: how and why")
    for name, latex, why in u["formulas"]:
        st.markdown(f"**{name}**")
        st.latex(latex)
        st.caption(why)
    st.markdown("Risk bands: **Critical** 80+, **High** 60-79, **Medium** 35-59, **Low** below 35.")
    st.markdown("#### Worked example with real numbers")
    rid = st.selectbox("Record", d.sort_values("risk_score", ascending=False)[u["key"]].head(200), key=f"ex_{code}")
    row = d[d[u["key"]] == rid].iloc[0]
    st.table(pd.DataFrame({"Step": u["worked"], "Computed value": [clean_text(row[c]) for c in u["worked"]]}).set_index("Step"))


def chart(fig, key):
    fig.update_layout(margin=dict(l=10, r=10, t=50, b=10))
    st.plotly_chart(fig, width="stretch", key=key)


def tab_analysis(code, d, demo, user, approver):
    stats = summary_stats(code, d)
    for start in range(0, len(stats), 4):
        for col, (k, v) in zip(st.columns(4), stats[start:start + 4]):
            col.metric(k, v)
    if demo and code in ("UC-01", "UC-02", "UC-04", "UC-05"):
        q = detection_quality(d)
        st.info(f"Test against simulated attacks (score 60+): precision {q['precision']:.0%}, recall {q['recall']:.0%}, "
                f"false alarms {q['fp']}, missed {q['fn']}. Synthetic attacks are easier than real ones, "
                "so this checks the software, not real-world accuracy.")
    a, b = st.columns(2)
    counts = band(d.risk_score).value_counts().reindex(BANDS, fill_value=0).rename_axis("band").reset_index(name="records")
    with a:
        chart(px.bar(counts, x="band", y="records", color="band", color_discrete_map=BAND_COLORS,
                     title="Records by risk band", text="records"), f"{code}_bands")
    with b:
        chart(px.histogram(d, x="risk_score", nbins=40, title="Risk score distribution",
                           color_discrete_sequence=[BLUE]), f"{code}_hist")
    plot = d.sample(min(len(d), 3000), random_state=1).assign(band=lambda x: band(x.risk_score))
    scatter = dict(color="band", color_discrete_map=BAND_COLORS, category_orders={"band": BANDS})
    if code == "UC-01":
        chart(px.scatter(plot, x="speed_kmh", y="payment_amount", log_x=False, title="Travel speed vs payment at risk",
                         hover_data=["event_id"], **scatter), "c1")
    elif code == "UC-02":
        chart(px.scatter(plot, x="requests_per_min", y="records_returned", title="Request rate vs records returned",
                         hover_data=["window_id", "endpoint"], **scatter), "c2")
    elif code == "UC-03":
        paths, chokes = attack_paths(d)
        if paths.empty:
            st.warning("No path from an 'internet' node to an asset with criticality 4 or 5.")
        else:
            st.markdown("#### Most likely attack paths")
            st.dataframe(paths, hide_index=True, width="stretch")
            top = paths.path.head(3).str.split(" -> ")
            edges = list(dict.fromkeys(e for p in top for e in zip(p, p[1:])))
            esc = lambda s: str(s).replace("\\", "").replace('"', "'")
            edges = [(esc(x), esc(y)) for x, y in edges]
            st.markdown("#### Graph of the top three paths")
            st.graphviz_chart(dot(edges, [esc(t) for t in paths.target.head(3)]), width="stretch")
            chart(px.bar(chokes, x="risk_carried", y="link", orientation="h", title="Chokepoints: fix these first",
                         color_discrete_sequence=["#B00020"]).update_yaxes(autorange="reversed"), "c3")
    elif code == "UC-04":
        chart(px.scatter(plot, x="sensitivity", y="trust_score", color="decision", title="Trust score vs sensitivity",
                         color_discrete_map={"Allow": "#2E7D32", "Step-up MFA": "#E3B505", "Deny": "#B00020"}), "c4")
    elif code == "UC-05":
        inc = incidents(d)
        chart(px.scatter(inc.head(1500), x="start", y="risk_score", size="events", hover_data=["incident_id", "entity"],
                         title="Incident timeline", color_discrete_sequence=[BLUE]), "c5")
        approval_panel(inc, demo, user, approver)
    elif code == "UC-06":
        recovery_panel(d)
    elif code == "UC-07":
        t = d.technique.value_counts().rename_axis("technique").reset_index(name="indicators")
        chart(px.bar(t, x="indicators", y="technique", orientation="h", title="ATT&CK technique matches",
                     color_discrete_sequence=[BLUE]), "c7a")
        fc = forecast(d)
        long = fc.melt("technique", ["week_minus_3", "week_minus_2", "week_minus_1", "latest_week",
                                     "next_week_forecast"], "week", "indicators")
        chart(px.line(long, x="week", y="indicators", color="technique", markers=True,
                      title="Weekly trend and next-week forecast"), "c7b")
        st.dataframe(fc, hide_index=True, width="stretch")
    elif code == "UC-08":
        lk = pd.cut(d.likelihood, [-0.01, .1, .2, .35, .55, 1], labels=["1 rare", "2 low", "3 possible", "4 likely", "5 very likely"])
        heat = pd.crosstab(d.asset_criticality, lk, dropna=False).sort_index(ascending=False)
        chart(px.imshow(heat.values, x=list(heat.columns), y=[str(i) for i in heat.index], text_auto=True,
                        color_continuous_scale="Reds", title="Heat map: criticality vs likelihood",
                        labels=dict(x="Likelihood", y="Asset criticality")), "c8a")
        assets = d.groupby("asset").risk_score.max().nlargest(10).reset_index()
        chart(px.bar(assets, x="risk_score", y="asset", orientation="h", title="Highest-risk assets",
                     color_discrete_sequence=["#B00020"]).update_yaxes(autorange="reversed"), "c8b")
    st.markdown("#### Priority results and recommended actions")
    st.dataframe(top_table(code, d, 200), hide_index=True, width="stretch")


def approval_panel(inc, demo, user, approver):
    st.markdown("#### Analyst approval of containment")
    open_ = inc[inc.risk_score >= 60]
    if open_.empty:
        st.write("No incident scores 60 or higher.")
        return
    iid = st.selectbox("Incident", open_.incident_id.head(500), key="inc_pick")
    row = open_[open_.incident_id == iid].iloc[0]
    st.write(f"**{row.entity}** | score **{row.risk_score:.0f}** | {row.events} events | {row.event_types}")
    st.warning(f"Proposed: {row.actions}")
    note = st.text_input("Analyst note (required)", key="inc_note", max_chars=300)
    if not approver:
        st.info("Your account can view but not approve. Approvers are listed in KNET_APPROVERS.")
    a, b = st.columns(2)
    verdict = None
    if a.button("Approve recommendation", type="primary", disabled=not approver):
        verdict = "approved"
    if b.button("Reject", disabled=not approver):
        verdict = "rejected"
    log = st.session_state.setdefault("decisions", [])
    if verdict and not note.strip():
        st.error("Enter a note before deciding.")
    elif verdict:
        entry = dict(incident=iid, entity=row.entity, decision=verdict, by=user, note=note.strip(), action=row.actions)
        if not demo:
            audit(user, "incident_" + verdict, json.dumps(entry))
        log.append(entry)
        st.success(f"Recorded: {iid} {verdict}. Nothing was executed; send the ticket to your response team.")
    if log:
        df = pd.DataFrame(log)
        st.dataframe(df, hide_index=True, width="stretch")
        st.download_button("Download decision ticket (CSV)", safe_csv(df), "containment_decisions.csv", "text/csv",
                           on_click="ignore")


def recovery_panel(d):
    st.markdown("#### Restoration tracker")
    by = d.groupby(["tier", "status"]).size().reset_index(name="services")
    chart(px.bar(by, x="tier", y="services", color="status", title="Status by tier",
                 category_orders={"status": STATUSES}), "c6")
    st.markdown("#### Recovery checklist")
    ordered = d.sort_values("restore_order")
    sid = st.selectbox("Service (in restore order)", ordered.service_id.head(500), key="svc_pick",
                       format_func=lambda s: f"{int(d.loc[d.service_id == s, 'restore_order'].iloc[0])}. "
                                             f"{d.loc[d.service_id == s, 'service_name'].iloc[0]} ({s})")
    row = d[d.service_id == sid].iloc[0]
    if not row.backup_clean:
        st.error("Backup is NOT clean. Do not restore it. Choose an earlier backup or rebuild.")
    edited = st.data_editor(checklist(row), hide_index=True, width="stretch", disabled=["step"], key=f"chk_{sid}")
    st.progress(float(edited.done.mean()), text=f"{int(edited.done.sum())} of {len(edited)} steps done")
    st.download_button("Download this checklist (CSV)", safe_csv(edited.assign(service=sid)), f"checklist_{sid}.csv",
                       "text/csv", on_click="ignore")
    st.caption("Checklist ticks last for this browser session. Download to keep them.")


def tab_export(code, d, meta, user, demo):
    st.markdown("#### Download results")
    limit = min(len(d), 1000)
    options = sorted({x for x in (10, 25, 50, 100, 250, 500, 1000) if x <= limit} | {limit})
    rows = st.select_slider("Top results to include in PDF, Word and Text", options,
                            value=25 if 25 in options else options[-1], key=f"rows_{code}")
    st.caption("CSV always contains every record with all calculated columns.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    log = (lambda kind: None) if demo else (lambda kind: audit(user, "export", f"{code} {kind}"))

    def lazy(kind, fn):
        def build():
            log(kind)
            return fn()
        return build

    name = f"KNet_{code}_{stamp}"
    specs = [
        ("PDF report", "pdf", "application/pdf", lambda: to_pdf(code, d, meta, rows)),
        ("Word report", "docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         lambda: to_docx(code, d, meta, rows)),
        ("CSV (all data)", "csv", "text/csv", lambda: safe_csv(d)),
        ("Text report", "txt", "text/plain", lambda: to_txt(code, d, meta, rows)),
    ]
    for col, (label, ext, mime, fn) in zip(st.columns(4), specs):
        col.download_button(label, lazy(ext, fn), f"{name}.{ext}", mime, on_click="ignore",
                            width="stretch", key=f"dl_{code}_{ext}")


def page_home():
    st.markdown("### Eight defensive modules for public-sector benefit systems")
    st.info("**Context (public reporting, early December 2026):** AI-driven attacks disrupted unemployment systems in "
            "multiple states. Maryland took its BEACON portal offline on December 8 and the governor declared a state "
            "of emergency on December 11. The attack method has not been published, so these modules cover likely "
            "attack routes and recovery needs. They are not a confirmed fix for that incident.")
    st.markdown("[Maryland Matters: state of emergency declared]"
                "(https://marylandmatters.org/2026/12/11/moore-declares-state-of-emergency-following-ai-attack-on-unemployment-insurance-site/)")
    st.markdown("#### How the modules fit together")
    st.graphviz_chart(dot(
        [("Prevent: UC-04 Zero Trust", "Detect: UC-01 / UC-02"), ("Anticipate: UC-07 / UC-03 / UC-08", "Prevent: UC-04 Zero Trust"),
         ("Detect: UC-01 / UC-02", "Respond: UC-05"), ("Respond: UC-05", "Recover: UC-06"),
         ("Recover: UC-06", "Anticipate: UC-07 / UC-03 / UC-08")]), width="stretch")
    st.table(pd.DataFrame([{"Use case": c, "Name": u["title"], "What it does": u["what"]} for c, u in UC.items()]).set_index("Use case"))
    st.markdown("#### Screen layout")
    st.code("""+----------------------+------------------------------------------------------------+
| LEFT SIDEBAR         |  KNet CyberShield: Maryland Unemployment Attack Defense    |
|  Use case menu       |  Developed by Randy Singh from Kalsnet (KNet) consulting   |
|   Home               +------------------------------------------------------------+
|   UC-01 ... UC-08    | [Overview] [Data] [Fields & Formulas] [Analysis] [Export]  |
|   Production Setup   |                                                            |
|  Mode: Demo / Prod   |  explanation, diagram, full dataset, record inspector,     |
|  Records slider      |  formulas, charts, actions, approvals, checklists          |
|  Random seed         |  [PDF]  [Word]  [CSV]  [Text]                              |
+----------------------+------------------------------------------------------------+""", language=None)


def page_setup():
    st.markdown("### Running safely in Production mode")
    st.warning("This is a decision-support application, not a certified security product. Before real data: security "
               "review, penetration test, privacy assessment and calibration of weights on your own history.")
    st.markdown("#### Reference architecture (on-premises or private cloud)")
    st.graphviz_chart(dot([("Source systems (IdP, gateway, SIEM, scanner, backup)", "Scheduled extract / read-only replica"),
                           ("Scheduled extract / read-only replica", "KNet app (private network)"),
                           ("Users + MFA", "TLS reverse proxy / VPN"), ("TLS reverse proxy / VPN", "KNet app (private network)"),
                           ("KNet app (private network)", "Audit log to SIEM"),
                           ("KNet app (private network)", "Human-approved tickets")], ["KNet app (private network)"]), width="stretch")
    a, b = st.columns(2)
    with a:
        st.markdown("""#### On-premises
1. Dedicated hardened VM inside the agency network.
2. Run as a non-admin service account.
3. TLS reverse proxy (nginx or IIS); never expose port 8501 to the internet.
4. Sign-in through your identity provider (OIDC) with MFA.
5. Read-only database account on a replica or view.
6. Secrets in a vault, not in code.""")
    with b:
        st.markdown("""#### Cloud
1. Government-authorized region (for example AWS GovCloud or Azure Government) as your policy requires.
2. Private subnet, private database endpoint, web application firewall.
3. Managed identity and secrets manager.
4. Encryption at rest and in transit; central logging.
5. Confirm FedRAMP / StateRAMP and data-residency duties with your compliance team.""")
    st.markdown("#### Server settings")
    st.code("""KNET_ALLOW_PRODUCTION=1
KNET_ALLOWED_USERS=analyst@agency.example,auditor@agency.example
KNET_APPROVERS=lead@agency.example
KNET_PSEUDONYM_KEY=<32+ random characters from your vault>
KNET_AUDIT_FILE=/var/log/knet/audit.jsonl
KNET_DB_URL=<read-only SQLAlchemy URL, driver installed separately>
KNET_QUERY_UC01=SELECT ... FROM reporting.login_events_view WHERE ...

# .streamlit/secrets.toml  (needs: pip install "streamlit[auth]")
[auth]
redirect_uri = "https://knet.agency.example/oauth2callback"
cookie_secret = "<random>"
client_id = "<from identity provider>"
client_secret = "<from identity provider>"
server_metadata_url = "https://<idp>/.well-known/openid-configuration"
""", language="ini")
    st.markdown("""#### Rollout in stages
1. **Demo** with synthetic data: train analysts.
2. **Shadow**: real extracts, scores compared with analyst findings, no actions.
3. **Calibrate**: adjust weights and thresholds; measure false alarms and missed cases, including for different claimant groups.
4. **Assist**: analysts act on recommendations through existing tools.
5. Keep a human in the loop. Do not deny benefits on a score alone.""")


def main():
    st.set_page_config(page_title=APP_NAME, page_icon=":shield:", layout="wide", initial_sidebar_state="expanded")
    header()
    sb = st.sidebar
    sb.title("Use cases")
    pages = ["Home"] + [f"{c}  {u['title']}" for c, u in UC.items()] + ["Production Setup"]
    page = sb.radio("Select", pages, key="page", label_visibility="collapsed")
    sb.divider()
    mode = sb.radio("Mode", ["Demo (synthetic data)", "Production (real data)"], key="mode")
    demo = mode.startswith("Demo")
    code = page[:5] if page.startswith("UC-") else None
    n, seed, window_min, compromise = 500, 42, 60, AS_OF - pd.Timedelta(days=3)
    if demo:
        n = sb.select_slider("Synthetic records", [100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000],
                             value=500, key="n")
        seed = sb.number_input("Random seed", 0, 99999, 42, key="seed", help="Same seed gives the same data.")
    if code == "UC-05":
        window_min = sb.slider("Correlation window (minutes)", 5, 240, 60, 5)
    if code == "UC-06":
        day = sb.date_input("Estimated compromise date (start of day)",
                            (AS_OF - pd.Timedelta(days=3)).date() if demo else datetime.now().date())
        compromise = pd.Timestamp(day)
    sb.caption(f"Version {VERSION}. Recommends only; never changes external systems.")

    if page == "Home":
        page_home()
        return
    if page == "Production Setup":
        page_setup()
        return

    st.subheader(f"{code}: {UC[code]['title']}")
    if demo:
        user, approver = "demo-analyst", True
        st.caption("DEMO MODE: every record is synthetic.")
        d = demo_results(code, n, seed, window_min, compromise)
        meta = f"SYNTHETIC demo data, {len(d):,} records, seed {seed}."
    else:
        user, approver = production_user()
        loaded = production_data(code, user)
        d = UC[code]["score"](loaded, dict(window_min=window_min, compromise_time=compromise))
        meta = f"Production data, {len(d):,} records, identifiers pseudonymized, prepared by {user}."

    t1, t2, t3, t4, t5 = st.tabs(["Overview", "Data", "Fields & Formulas", "Analysis & Charts", "Export"])
    with t1:
        tab_overview(code)
    with t2:
        tab_data(code, d, demo)
    with t3:
        tab_formulas(code, d)
    with t4:
        tab_analysis(code, d, demo, user, approver)
    with t5:
        tab_export(code, d, meta, user, demo)


if __name__ == "__main__":
    main()