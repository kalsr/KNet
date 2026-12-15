# Passport and Immigration Cyber Attack Evaluation Centre.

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
from functools import partial
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import requests
import streamlit as st
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

APP_TITLE = "Passport and Immigration Cyber Attack Evaluation Centre"

st.set_page_config(page_title=APP_TITLE, layout="wide")

LEVELS = ["Critical", "High", "Medium", "Low"]
COLOURS = ["#b71c1c", "#ef6c00", "#f9a825", "#2e7d32"]
BLUE = "#0b3d91"
YES_NO = ["Yes", "No"]
# Column names that would mean personal data is being uploaded
BLOCKED_WORDS = ["passport number", "full name", "first name", "last name",
                 "birth", "fingerprint", "photo", "address", "email", "phone"]


# ---------------------------------------------------------------- recent cyber attack
ATTACK_SUMMARY = (
    "In December 2026 security researcher Eaton Zveare reported flaws in the online passport, visa "
    "and border systems of Nigeria, Ethiopia, Ghana, Zambia, Sri Lanka and Fiji. He presented the "
    "findings at Black Hat Europe on 10 December 2026 and said the flaws had since been fixed.")
ATTACK_CAUTION = (
    "Record counts and impact come mainly from the researcher and have not all been independently "
    "verified. Nigeria has confirmed a breach and said it happened in 2025. It is not known whether "
    "others copied data. News reviewed on 14 December 2026. This list does not update itself.")

NEWS = [
    ("TechCrunch, 10 Dec 2026. Immigration systems exposed passports and travel data",
     "https://techcrunch.com/2026/12/10/government-immigration-systems-around-the-world-exposed-millions-of-peoples-passports-and-travel-data/"),
    ("ABC News (AP), 11 Dec 2026. VIP passports exposed through immigration database",
     "https://abcnews.com/Technology/wireStory/hacker-exposed-vips-passports-probing-weaknesses-immigration-database-138850629"),
    ("Euronews, 11 Dec 2026. Immigration systems in six countries",
     "https://www.euronews.com/2026/12/11/hacker-claims-to-have-breached-immigration-systems-in-six-countries"),
    ("CNBC, 11 Dec 2026. Border cybersecurity flaws exposed passport data",
     "https://www.cnbc.com/2026/12/11/passport-data-cyber-hack-altman-gates-royals.html"),
    ("Al Jazeera, 12 Dec 2026. Who was affected and what are the risks",
     "https://www.aljazeera.com/news/2026/12/12/harry-meghan-altman-what-we-know-about-the-global-passport-data-exposure"),
    ("Dark Reading. Technical account of the access control flaws",),
