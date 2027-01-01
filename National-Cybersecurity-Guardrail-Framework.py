

# National Cybersecurity Guardrail Framework
# Developed by Randy Singh from Kalsnet (KNet) Consulting


# WHAT IT DOES
    # Covers 60 attack categories and 288 guardrails. Starts with synthetic (made up)
    # data, accepts real data in CSV or Excel, scores risk, tests controls against
    # evidence files, and writes reports in PDF, Word, Text and CSV.

# IMPORTANT
    # All sample organizations, people, assets and events are made up.
    # Scores are planning estimates. They are not an official audit, authorization
    # or certification by any government agency.
    # Uploaded files are held in memory for the session. This program does not
    # write them to disk or send them to any outside service.


import html
import io
import textwrap
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

TITLE = "National Cybersecurity Guardrail Framework"
BYLINE = "Developed by Randy Singh from Kalsnet (KNet) Consulting"
BLUE = "#1f5fd6"
DISCLAIMER = ("Scores are planning estimates based on the data supplied. They are not an official audit, "
              "authorization or certification by any government agency.")

# ---------------------------------------------------------------------------
# PART 1. FRAMEWORK CONTENT
# ---------------------------------------------------------------------------

SECTIONS = {
    1: "Critical infrastructure and national security protection",
    2: "Software, AI, identity and data protection",
    3: "Transportation, communications and industrial protection",
    4: "Network, endpoint and access protection",
    5: "AI, data and emerging technology protection",
}

PRINCIPLES = {
    "Prevent": ("Stop unauthorized access before an attack occurs.", "Lock the doors."),
    "Detect": ("Identify suspicious activities as early as possible.", "Install the alarm."),
    "Contain": ("Prevent an attack from spreading.", "Close the fire doors."),
    "Respond": ("Automate or coordinate appropriate defensive actions.", "Call the fire brigade and follow the plan."),
    "Recover": ("Restore trusted systems, data and services.", "Rebuild from the safe copy."),
    "Verify": ("Continuously test that security controls actually work.", "Test the alarm every month."),
}

ZT_PILLARS = {
    "User": "Who is asking? Prove it every time.",
    "Device": "Is the computer or phone known and healthy?",
    "Application and Workload": "Is the software itself safe and allowed?",
    "Data": "Is the information labeled, locked and watched?",
    "Network and Environment": "Is the network split into small, separate zones?",
    "Automation and Orchestration": "Can we react fast and the same way each time?",
    "Visibility and Analytics": "Can we see what is happening?",
}

# Each guardrail belongs to one theme. A theme holds the plain explanation once.
# key: (title, principle, zero trust pillar, CSF 2.0 function, NIST SP 800-53 controls,
#       plain meaning, [steps], how to prove it works)
SUP = "Supporting practice"
THEMES = {
    "INV": ("Know what you own", "Prevent", "Device", "Identify", ["CM-8", "PM-5"],
            "Keep a full list of every device, system and program. You cannot protect what you do not know about.",
            ["List every system, device and program in one place.", "Write down who owns each one and what depends on it.",
             "Update the list automatically every week."],
            "Pick 25 devices found on the network and check that all 25 are on the list."),
    "SEG": ("Split the network into zones", "Contain", "Network and Environment", "Protect", ["SC-7", "AC-4"],
            "Put walls between networks so a break-in in one area cannot walk into the next.",
            ["Draw the zones and decide which may talk to each other.", "Block everything between zones except what is needed.",
             "Keep industrial equipment away from office networks and the internet."],
            "From an office computer, try to reach a protected system. The attempt must be blocked and recorded."),
    "MON": ("Watch for unusual activity", "Detect", "Visibility and Analytics", "Detect", ["SI-4", "AU-6"],
            "Collect activity records and have someone alerted when something looks wrong.",
            ["Send logs from key systems to one monitoring tool.", "Learn what normal looks like, then set alerts for what is not.",
             "Name the person who must answer each alert."],
            "Trigger a harmless test alert and time how long it takes for a person to respond."),
    "CFG": ("Watch for changed settings", "Detect", "Visibility and Analytics", "Detect", ["CM-3", "CM-6", "SI-7"],
            "Get an alert when someone changes an important setting without approval.",
            ["Save a copy of the approved settings.", "Compare live settings with the approved copy every day.",
             "Alert and undo any change that has no approval."],
            "Make one unapproved test change and check that an alert appears."),
    "RED": ("Have a second way to operate", "Recover", SUP, "Protect", ["CP-8", "CP-9", "SC-36"],
            "Keep a spare path, supplier or system ready so one failure does not stop everything.",
            ["Find the single points that would stop the service.", "Set up a second independent option for each.",
             "Practice switching to it."],
            "Turn off the main path in a planned test and confirm the spare takes over."),
    "REC": ("Have a written recovery and manual plan", "Recover", SUP, "Recover", ["CP-2", "CP-10"],
            "Know exactly how to keep working, even by hand, while systems are down.",
            ["Write step by step instructions for working without the system.", "Print copies and store them where staff can reach them.",
             "Set the longest time each service may be down."],
            "Run the service by hand for a short planned period and record what went wrong."),
    "MFA": ("Use two or more proofs at sign in", "Prevent", "User", "Protect", ["IA-2", "IA-5"],
            "A password alone is not enough. Ask for a second proof, best of all a security key that cannot be tricked.",
            ["Turn on multifactor sign in for administrators first.", "Extend it to every user and remote connection.",
             "Move to security keys or passkeys, which fake sites cannot steal."],
            "Export the account list and confirm that 100 percent have multifactor turned on."),
    "ACC": ("Give people only the access they need", "Prevent", "User", "Protect", ["AC-3", "AC-6", "AC-2"],
            "Each person gets the smallest set of permissions that lets them do their job.",
            ["List who can reach each sensitive system.", "Remove access that the job does not need.",
             "Review the list every three months."],
            "Sign in as an ordinary user and try to open restricted data. It must be refused."),
    "PAM": ("Guard the master keys", "Prevent", "User", "Protect", ["AC-6", "AC-2", "IA-5"],
            "Administrator accounts can change anything, so lock them up, lend them out briefly and record their use.",
            ["Find every administrator account.", "Store their passwords in a secure vault and change them often.",
             "Give administrator rights for a limited time only."],
            "Check that no administrator account is shared, unused for 90 days or kept outside the vault."),
    "ENC": ("Scramble the data", "Prevent", "Data", "Protect", ["SC-8", "SC-13", "SC-28"],
            "Encryption turns data into nonsense for anyone without the key, both in storage and while traveling.",
            ["Turn on encryption for stored data and for all connections.", "Keep the keys separate from the data.",
             "Reject old, weak or invalid connections and certificates."],
            "Inspect a stored file and a network connection to confirm neither can be read without the key."),
    "BKP": ("Keep safe copies", "Recover", "Data", "Protect", ["CP-9", "CP-6"],
            "Keep copies that attackers cannot change or delete, including one that is not connected to the network.",
            ["Back up important systems every day.", "Keep at least one copy offline and one that cannot be altered.",
             "Use separate sign in details for the backup system."],
            "Restore a real system from backup and confirm the data is complete."),
    "EDR": ("Put a guard on every computer", "Detect", "Device", "Detect", ["SI-3", "SI-4"],
            "Endpoint detection and response is software that watches each computer and can stop bad behavior.",
            ["Install it on all servers and computers.", "Turn on blocking, not just alerting.", "Have trained staff review the alerts."],
            "Run a safe test file that mimics an attack and confirm it is blocked."),
    "PAT": ("Fix known flaws and retire old systems", "Prevent", "Device", "Protect", ["SI-2", "RA-5", "SA-22"],
            "Install updates that close known holes. Replace equipment that no longer gets updates.",
            ["Scan for missing updates every week.", "Fix flaws that attackers are already using first.",
             "Replace or isolate anything too old to update. Test updates before using them on industrial equipment."],
            "Scan again after updating and confirm that the flaw is gone."),
    "ALW": ("Only run approved programs", "Prevent", "Application and Workload", "Protect", ["CM-7", "CM-11"],
            "Make a list of approved programs and block everything else.",
            ["List the programs each team needs.", "Block all others, starting with the most important servers.",
             "Set up a quick way to approve new programs."],
            "Try to run a harmless unapproved program. It must be blocked."),
    "VEN": ("Check and limit your suppliers", "Prevent", SUP, "Govern", ["SR-6", "SA-9", "SR-3"],
            "Suppliers can be a side door. Check their security and limit what they can reach.",
            ["List all suppliers that touch your systems or data.", "Ask for proof of their security before giving access.",
             "Give access only when needed and turn it off afterward."],
            "Pick five suppliers and confirm that each has a current review and no unused access."),
    "SBM": ("Know and check what is inside the product", "Verify", "Application and Workload", "Identify", ["SR-4", "SI-7", "CM-14"],
            "Get an ingredient list for software and check its digital seal before using it.",
            ["Ask suppliers for a software bill of materials, which is the ingredient list.", "Check the digital signature before installing.",
             "Compare the ingredient list with known flaws."],
            "Change one test file and confirm that the signature check rejects it."),
    "TIN": ("Learn from warnings", "Detect", "Visibility and Analytics", "Identify", ["PM-16", "SI-5", "RA-3"],
            "Receive warnings from trusted groups and act on the ones that affect you.",
            ["Join the information sharing group for your industry.", "Sign up for CISA and supplier alerts.",
             "Name someone to check each alert against your system list."],
            "Take last month's alerts and show what was done about each one."),
    "HUM": ("Keep a person in charge", "Prevent", "Automation and Orchestration", "Govern", ["AC-3", "AC-5", "CA-6"],
            "An automated tool may suggest a big action, but a person must approve it.",
            ["List the actions that could cause real harm.", "Require a named person to approve each one.",
             "Show the approver the reasons and sources."],
            "Ask the tool to do a high impact test action. It must stop and wait for a person."),
    "AID": ("Use AI to help spot attacks", "Detect", "Visibility and Analytics", "Detect", ["SI-4", "AU-6"],
            "AI can search huge amounts of activity faster than people. People still decide.",
            ["Turn on the AI detection features in tools you already own.", "Measure missed attacks and false alarms.",
             "Have a person review what it finds."],
            "Send safe examples of attacks and count how many are caught."),
    "VER": ("Check through a second channel", "Prevent", "User", "Protect", ["IA-12", "AC-5", "IA-2"],
            "If someone asks for money, access or secrets, confirm through a different, known contact method.",
            ["Write down which requests need a second check.", "Call back on a number you already have, never the one in the message.",
             "Require two people for large payments."],
            "Send a pretend urgent request and confirm that staff call back before acting."),
    "TRN": ("Teach people what to look for", "Prevent", SUP, "Protect", ["AT-2", "AT-3"],
            "Short, regular practice helps people notice tricks and report them.",
            ["Give short training several times a year.", "Send safe practice messages.",
             "Thank people who report. Do not shame people who click."],
            "Track how many people report the practice message and how quickly."),
    "EML": ("Prove that email is genuine", "Prevent", "Application and Workload", "Protect", ["SI-8", "SC-7"],
            "SPF, DKIM and DMARC are settings that help other mail systems reject messages that fake your address.",
            ["List every service that sends email for you.", "Turn on SPF and DKIM for each.",
             "Move DMARC step by step from monitoring to reject."],
            "Send a faked test message that uses your address and confirm it is rejected."),
    "LOG": ("Protect the activity records", "Detect", "Visibility and Analytics", "Protect", ["AU-9", "AU-8", "AU-12"],
            "Logs are the security camera recordings. Store them where nobody can quietly delete them.",
            ["Send a copy of all logs to a separate protected store.", "Let almost nobody delete logs.",
             "Keep all system clocks set to the same time."],
            "Try to delete a log as an administrator. It must fail and raise an alert."),
    "DLP": ("Stop data from leaking out", "Detect", "Data", "Protect", ["AC-4", "SC-7", "SI-4"],
            "Data loss prevention tools notice and block sensitive information leaving the organization.",
            ["Decide which data must never leave.", "Watch email, cloud storage and USB drives for it.",
             "Block large or unusual transfers until reviewed."],
            "Try to send a fake record marked sensitive to an outside address. It must be blocked."),
    "DIN": ("Check that data was not changed", "Verify", "Data", "Protect", ["SI-7", "SI-10", "AU-10"],
            "Use checks that reveal if records, messages or readings were altered.",
            ["Keep a trusted reference copy or fingerprint of important data.", "Compare the live data with it regularly.",
             "Record who changed what and when."],
            "Change one test record and confirm that the check finds it."),
    "PUB": ("Speak with one trusted voice", "Respond", SUP, "Respond", ["IR-7", "CP-2"],
            "Give people one official place for true information and answer false claims quickly.",
            ["Publish the official websites and accounts.", "Prepare messages before a crisis.",
             "Agree who speaks and who approves."],
            "Run a practice event and time how long an official statement takes."),
    "TST": ("Test your security", "Verify", "Visibility and Analytics", "Identify", ["CA-2", "CA-7", "CA-8", "RA-5"],
            "Do not assume that protection works. Check it on a schedule.",
            ["Set a test date for every important control.", "Use testers who did not build the control.",
             "Track each problem until it is fixed and tested again."],
            "Show the latest test report and proof that each serious finding was closed."),
    "IRP": ("Know what to do when it happens", "Respond", "Automation and Orchestration", "Respond", ["IR-4", "IR-6", "IR-8"],
            "Have a written plan that says who does what, who to call and what to save as evidence.",
            ["Write a one page plan for each major attack.", "List phone numbers for legal, leadership, police and suppliers.",
             "Automate the safe first steps."],
            "Run a practice event and check that every person knew their job."),
    "DOS": ("Filter floods of fake traffic", "Contain", "Network and Environment", "Protect", ["SC-5", "SC-7"],
            "Use a service that absorbs or blocks floods so real visitors can still get in.",
            ["Put public services behind a flood protection provider.", "Limit how many requests one source can send.",
             "Keep the provider emergency number handy."],
            "Run a planned load test with your provider and confirm the service stays up."),
    "DNS": ("Protect the internet address book", "Prevent", "Network and Environment", "Protect", ["SC-20", "SC-21", "SC-22"],
            "DNS turns names into addresses. Protect it so nobody sends your visitors to a fake site.",
            ["Lock the accounts that control your domain names.", "Use trusted DNS servers that block known bad sites.",
             "Use DNSSEC, a digital seal for addresses, where it fits."],
            "Ask for a known test bad address and confirm it is blocked."),
    "API": ("Guard the doors between programs", "Prevent", "Application and Workload", "Protect", ["IA-9", "AC-3", "SI-10", "SC-5"],
            "Programs must show proof, stay within limits and send only valid data.",
            ["List all connection points, including forgotten ones.", "Require identity and permission for every request.",
             "Check the input and limit the speed of requests."],
            "Send a request without permission and one with bad data. Both must be refused."),
    "HRD": ("Set systems up safely", "Prevent", "Device", "Protect", ["CM-6", "CM-7", "CM-2"],
            "Turn off what is not needed and change unsafe starting settings.",
            ["Use a published secure setup guide.", "Change all default passwords and remove unused features.",
             "Check every system against the guide."],
            "Scan a system against the guide and review every difference."),
    "MDM": ("Manage work phones and tablets", "Prevent", "Device", "Protect", ["AC-19", "CM-6", "SC-28"],
            "Use one tool that enforces screen locks and encryption and can erase a lost device.",
            ["Enroll every device that is used for work.", "Require a screen lock, encryption and updates.",
             "Block unsafe devices and erase lost ones."],
            "Mark a test phone as lost and confirm that it is erased."),
    "CLS": ("Label sensitive information", "Prevent", "Data", "Identify", ["RA-2", "AC-16", "MP-3"],
            "Labels tell people and tools which information needs the most care.",
            ["Choose a few simple labels.", "Label the most sensitive information first.", "Connect the labels to access rules."],
            "Pick 20 sensitive files and check that all have the right label."),
    "OFF": ("Cut off a threat quickly", "Contain", "Automation and Orchestration", "Respond", ["IR-4", "AC-2", "AC-12"],
            "Be able to disable an account, a computer or an AI helper within minutes.",
            ["Write the steps to disable an account or isolate a device.", "Allow on-duty staff to act without waiting.",
             "Automate it for clear cases."],
            "Time how long it takes to cut off a test account and a test computer."),
    "SAF": ("Keep safety separate", "Contain", "Network and Environment", "Protect", ["SC-3", "CP-12", "CP-2"],
            "The systems and people that prevent physical harm must work even if the computers are hacked.",
            ["Keep safety equipment separate from other networks.", "Check readings by an independent method.",
             "Train staff to take over by hand."],
            "With experts present, confirm that safety functions work while the main system is off."),
    "GOV": ("Follow the required rules", "Verify", SUP, "Govern", ["PM-9", "CA-6", "PL-2"],
            "Know which security rules apply to you and keep proof that you meet them.",
            ["List the rules and contracts that apply.", "Match each rule to a control and an owner.",
             "Keep the proof in one place."],
            "Pick five requirements and produce the proof for each within one day."),
    "POS": ("Double check location and time", "Verify", SUP, "Protect", ["SC-45", "SI-10", "CP-8"],
            "Never trust one signal. Compare it with a second independent source.",
            ["Find every system that depends on GPS location or time.", "Add a second independent source.",
             "Warn the operator when the sources disagree."],
            "Feed in a wrong test position and confirm that the system notices."),
    "RPT": ("Make it easy to speak up", "Detect", SUP, "Detect", ["IR-6", "PM-12"],
            "People need a safe and simple way to report something strange.",
            ["Set up one phone number or button.", "Allow private reporting and protect people who report.",
             "Reply to every report."],
            "Send a test report and measure the time to reply."),
    "SOD": ("Split risky jobs between two people", "Prevent", "User", "Protect", ["AC-5"],
            "No single person should be able to start and approve a sensitive action.",
            ["List the sensitive actions.", "Assign different people to request and approve.",
             "Make the system enforce it."],
            "Try to approve your own test request. It must be refused."),
    "INS": ("Look for risks from inside", "Detect", SUP, "Detect", ["PM-12", "PS-3", "AT-2"],
            "Fair and lawful checks help find misuse of trusted access.",
            ["Agree the rules with legal, privacy and personnel teams.", "Check people in sensitive roles as the law allows.",
             "Remove access on the day someone leaves."],
            "Compare the list of people who left with active accounts. There must be no match."),
    "ZTA": ("Trust nothing by default", "Prevent", "Network and Environment", "Protect", ["AC-3", "AC-6", "IA-2", "SC-7"],
            "Check the person, device and situation on every request, even inside your own network.",
            ["Start with the most important application.", "Check identity and device health for every connection.",
             "Block or ask for more proof when something looks risky."],
            "Connect with a correct password from an unapproved device. It must be blocked."),
    "RMT": ("Make remote access safe", "Prevent", "Network and Environment", "Protect", ["AC-17", "MA-4"],
            "Connections from outside must go through one guarded entrance.",
            ["Close direct connections from the internet.", "Use one guarded gateway with multifactor sign in.",
             "Record and time limit each session."],
            "Scan from the internet and confirm that no control system can be seen."),
    "EXR": ("Practice recovery", "Verify", SUP, "Recover", ["CP-4", "IR-3", "CP-3"],
            "A plan that was never practiced is only a hope.",
            ["Choose a realistic story.", "Restore real systems in a safe test area.", "Write down lessons and fix them."],
            "Compare the real recovery time with the target time."),
    "AIV": ("Check what goes into AI", "Prevent", "Data", "Protect", ["SI-10", "SI-7", "SR-4"],
            "AI believes what it reads. Check the source and content before it learns or answers.",
            ["Accept data only from approved sources.", "Record where each item came from and who changed it.",
             "Scan for hidden instructions and odd values."],
            "Insert a harmless false document and confirm that it is caught."),
}

# Each entry: number, name, section, starter likelihood, starter impact, MITRE techniques,
#             plain meaning, everyday comparison, [(theme, guardrail text)]
# The likelihood and impact numbers are illustrative starting values. Replace them with your own.
ATTACKS = [
    (1, "Critical Infrastructure Attacks", 1, 4, 5, ["T1190", "T1133", "T0883"],
     "Someone attacks the computers that run services everyone depends on, such as power, water and hospitals.",
     "Like a burglar who goes for the main switch of a whole town instead of one house.",
     [
         ("INV", "Maintain a complete inventory of critical assets and dependencies."),
         ("SEG", "Segment critical networks from corporate and public networks."),
         ("MON", "Continuously monitor network traffic and system configurations."),
         ("REC", "Establish redundant operations and tested recovery plans."),
     ]),
    (2, "Power Grid Attacks", 1, 3, 5, ["T0831", "T0826", "T0822"],
     "Someone breaks into the computers that control electricity, to cut it off or damage equipment.",
     "Like a stranger getting a key to the fuse box of an entire city.",
     [
         ("SEG", "Isolate operational technology (OT) from business IT networks."),
         ("MFA", "Enforce multifactor authentication for administrators."),
         ("CFG", "Monitor unauthorized changes to grid configurations."),
         ("REC", "Maintain backup control systems and emergency operating procedures."),
     ]),
    (3, "Water Supply Attacks", 1, 3, 5, ["T0836", "T0831", "T0886"],
     "Someone tampers with the computers that treat and deliver drinking water.",
     "Like a stranger changing the settings on your home water filter while you sleep.",
     [
         ("SEG", "Protect water treatment control systems with network segmentation."),
         ("ACC", "Restrict access to authorized personnel."),
         ("MON", "Monitor abnormal sensor readings and configuration changes."),
         ("SAF", "Independently verify water quality and maintain manual fallback procedures."),
     ]),
    (4, "Financial System Attacks", 1, 4, 5, ["T1565", "T1657", "T1078"],
     "Someone attacks the systems that move and record money for the whole economy.",
     "Like someone altering the ledger that every bank relies on.",
     [
         ("VER", "Enforce strong identity verification and transaction authorization."),
         ("MON", "Monitor unusual transactions in real time."),
         ("ENC", "Encrypt sensitive financial information."),
         ("REC", "Maintain transaction reconciliation and disaster recovery capabilities."),
     ]),
    (5, "Banking and Payment Fraud", 1, 5, 4, ["T1657", "T1111", "T1566"],
     "Criminals trick people or systems into sending money to the wrong place.",
     "Like a thief who copies your signature on a check.",
     [
         ("MFA", "Apply multifactor authentication and transaction limits."),
         ("MON", "Detect unusual payment patterns using behavioral analytics."),
         ("VER", "Require additional verification for high-value transactions."),
         ("IRP", "Establish rapid fraud reporting and transaction reversal procedures."),
     ]),
    (6, "Healthcare System Attacks", 1, 5, 5, ["T1486", "T1078", "T1213"],
     "Someone blocks or steals hospital computer systems and patient records.",
     "Like locking the medical chart room while the doctors need it.",
     [
         ("ACC", "Implement role-based access control for medical systems."),
         ("ENC", "Encrypt electronic health records."),
         ("BKP", "Maintain offline and immutable backups."),
         ("MON", "Monitor unauthorized access to patient records."),
         ("REC", "Maintain downtime procedures for patient care."),
     ]),
    (7, "Government Network Intrusions", 1, 4, 4, ["T1190", "T1078", "T1021"],
     "Someone sneaks into government computer networks to spy, steal or disrupt.",
     "Like an intruder wearing a fake visitor badge in a government building.",
     [
         ("ZTA", "Implement Zero Trust Network Access."),
         ("MFA", "Require multifactor authentication and least-privilege access."),
         ("MON", "Continuously monitor endpoint and network activities."),
         ("TST", "Conduct vulnerability assessments and security audits."),
     ]),
    (8, "Department of Defense Network Attacks", 1, 4, 5, ["T1078", "T1190", "T1041"],
     "Someone targets the networks used by the military for daily work and missions.",
     "Like a spy trying every door on a military base.",
     [
         ("GOV", "Enforce DoD security requirements and applicable security authorization controls."),
         ("ACC", "Implement strong identity and access management."),
         ("MON", "Monitor sensitive networks using SIEM and endpoint detection."),
         ("SEG", "Protect classified and unclassified environments through appropriate separation."),
         ("TST", "Conduct continuous security assessments."),
     ]),
    (9, "Military Command and Control Attacks", 1, 3, 5, ["T1557", "T1565", "T1498"],
     "Someone interferes with how commanders send orders and receive information.",
     "Like someone swapping the messages between a coach and the players.",
     [
         ("ACC", "Protect command systems through strict access controls."),
         ("RED", "Maintain redundant and authenticated communication channels."),
         ("DIN", "Validate the integrity and authenticity of operational information."),
         ("RED", "Establish secure fallback communication procedures."),
     ]),
    (10, "Satellite Communication Attacks", 1, 2, 4, ["T1557", "T1040", "T1498"],
     "Someone listens to, blocks or fakes signals between satellites and the ground.",
     "Like someone talking over your walkie-talkie while pretending to be your friend.",
     [
         ("ACC", "Authenticate satellite communications and ground-system access."),
         ("ENC", "Encrypt communications."),
         ("MON", "Monitor unusual access and communication anomalies."),
         ("RED", "Maintain redundant communication capabilities."),
     ]),
    (11, "GPS and Navigation Attacks", 1, 3, 4, [],
     "Someone blocks or fakes location and time signals, so vehicles and systems are misled.",
     "Like someone turning the road signs around so you drive the wrong way.",
     [
         ("POS", "Use multiple independent positioning sources where possible."),
         ("MON", "Monitor inconsistencies in positioning and timing information."),
         ("POS", "Validate navigation data before operational use."),
         ("RED", "Maintain alternative navigation and timing capabilities."),
     ]),
    (12, "Telecommunications Attacks", 1, 4, 4, ["T1498", "T1040", "T1602"],
     "Someone attacks phone and data networks to listen in or cut service.",
     "Like tapping or cutting the phone lines of a whole region.",
     [
         ("SEG", "Implement network segmentation and continuous monitoring."),
         ("PAM", "Protect network management interfaces."),
         ("RED", "Maintain redundant communication infrastructure."),
         ("MON", "Monitor unusual traffic and service degradation."),
     ]),
    (13, "Internet Infrastructure Attacks", 1, 3, 4, ["T1498", "T1584.002"],
     "Someone attacks the shared plumbing of the internet, such as address lookup and routing.",
     "Like blocking highways and swapping street names at the same time.",
     [
         ("DOS", "Implement DDoS protection and traffic filtering."),
         ("DNS", "Secure DNS infrastructure."),
         ("RED", "Maintain redundant internet connections."),
         ("CFG", "Monitor network routing and infrastructure changes."),
     ]),
    (14, "Ransomware Attacks", 1, 5, 5, ["T1486", "T1490", "T1489"],
     "Criminals lock your files and demand money to unlock them.",
     "Like a thief who changes your locks and sells you the new key.",
     [
         ("BKP", "Maintain immutable and offline backups."),
         ("EDR", "Use endpoint detection and response (EDR)."),
         ("PAM", "Restrict unnecessary administrative privileges."),
         ("PAT", "Patch vulnerable systems."),
         ("EXR", "Conduct regular ransomware recovery exercises."),
     ]),
    (15, "Destructive Malware Attacks", 1, 3, 5, ["T1485", "T1561", "T1495"],
     "Harmful software is used to wipe or break computers, with no way to buy them back.",
     "Like a fire in the filing room instead of a lock on the door.",
     [
         ("ALW", "Deploy application allowlisting and endpoint protection."),
         ("ALW", "Restrict execution of unauthorized software."),
         ("CFG", "Monitor suspicious system modifications."),
         ("BKP", "Maintain isolated, verified backups."),
         ("EXR", "Test restoration procedures regularly."),
     ]),
    (16, "Supply Chain Cyberattacks", 2, 4, 4, ["T1195", "T1199"],
     "Attackers hide inside a product or supplier you trust, so they arrive with a normal delivery.",
     "Like a tampered part installed at the factory before you buy the car.",
     [
         ("VEN", "Evaluate vendors before granting access."),
         ("SBM", "Require software bills of materials (SBOMs) where applicable."),
         ("SBM", "Verify software integrity and digital signatures."),
         ("VEN", "Continuously assess third-party security risks."),
         ("VEN", "Restrict vendor access to necessary resources."),
     ]),
    (17, "Zero-Day Exploitation", 2, 3, 4, ["T1190", "T1203", "T1068"],
     "Attackers use a software flaw before the maker knows about it or has a fix.",
     "Like a lock defect that burglars discover before the lock company does.",
     [
         ("EDR", "Use behavioral threat detection and application isolation."),
         ("INV", "Maintain accurate software inventories."),
         ("HRD", "Apply compensating security controls when patches are unavailable."),
         ("TIN", "Monitor vendor security advisories."),
         ("PAT", "Maintain an emergency patching process."),
     ]),
    (18, "AI-Powered Cyberattacks", 2, 4, 4, ["T1588.007", "T1595", "T1110"],
     "Attackers use artificial intelligence to work faster, hide better and try more doors.",
     "Like a burglar with a thousand tireless helpers.",
     [
         ("AID", "Deploy AI-assisted threat detection."),
         ("MON", "Monitor unusual automated activity."),
         ("ACC", "Enforce strict API and identity permissions."),
         ("HUM", "Require human approval for sensitive automated actions."),
         ("TST", "Continuously test AI security controls."),
     ]),
    (19, "Deepfake Attacks", 2, 4, 4, ["AML.T0088", "T1684.001", "T1598"],
     "Fake video, voice or pictures are used to pretend to be a real person.",
     "Like a perfect mask and voice copy of your boss asking for money.",
     [
         ("VER", "Require independent identity verification for sensitive requests."),
         ("VER", "Never authorize financial or security decisions based solely on voice or video."),
         ("VER", "Establish callback verification procedures."),
         ("TRN", "Train employees to recognize manipulated media."),
     ]),
    (20, "AI-Generated Phishing Attacks", 2, 5, 3, ["T1566", "T1566.002", "AML.T0052"],
     "Attackers use artificial intelligence to write convincing fake messages that trick people into clicking.",
     "Like junk mail that knows your name, your job and your writing style.",
     [
         ("EML", "Deploy email authentication controls such as SPF, DKIM and DMARC."),
         ("AID", "Use AI-assisted phishing detection."),
         ("MFA", "Require multifactor authentication."),
         ("TRN", "Train employees to verify suspicious requests independently."),
         ("MON", "Monitor suspicious links and attachments."),
     ]),
    (21, "Identity Theft and Credential Attacks", 2, 5, 4, ["T1110", "T1078", "T1555"],
     "Someone steals user names and passwords and then signs in as you.",
     "Like someone using your stolen house key. No window has to be broken.",
     [
         ("MFA", "Use phishing-resistant MFA where possible."),
         ("PAM", "Implement privileged identity management."),
         ("MON", "Monitor suspicious login behavior."),
         ("MFA", "Apply passwordless authentication where appropriate."),
         ("OFF", "Immediately revoke compromised credentials."),
     ]),
    (22, "Insider Threats", 2, 3, 4, ["T1078", "T1567", "T1530"],
     "Someone who already has permission misuses it, on purpose or by mistake.",
     "Like an employee with a real key walking out with the safe.",
     [
         ("ACC", "Enforce least-privilege access."),
         ("DLP", "Monitor unusual data access and transfers."),
         ("SOD", "Separate duties for sensitive operations."),
         ("INS", "Conduct appropriate personnel security reviews."),
         ("RPT", "Establish confidential reporting procedures."),
     ]),
    (23, "Cloud Infrastructure Attacks", 2, 4, 4, ["T1078.004", "T1530", "T1580"],
     "Someone abuses weak settings or stolen accounts in rented online computing services.",
     "Like leaving the door of a rented storage unit unlocked.",
     [
         ("HRD", "Enforce cloud security configuration baselines."),
         ("ACC", "Use least-privilege cloud identities."),
         ("ENC", "Encrypt data at rest and in transit."),
         ("CFG", "Continuously monitor cloud configurations."),
         ("MFA", "Protect cloud administrative accounts with phishing-resistant MFA."),
     ]),
    (24, "Database Manipulation", 2, 3, 4, ["T1565.001", "T1190", "T1213"],
     "Someone secretly changes, adds or deletes records.",
     "Like someone erasing and rewriting lines in the official record book.",
     [
         ("ACC", "Implement database access controls."),
         ("ENC", "Encrypt sensitive records."),
         ("MON", "Maintain database activity monitoring."),
         ("DIN", "Use integrity checks and audit logs."),
         ("BKP", "Maintain verified database backups."),
     ]),
    (25, "Election Infrastructure Attacks", 2, 3, 4, ["T1190", "T1565", "T1498"],
     "Someone targets the systems used to register voters and manage elections.",
     "Like someone trying to tamper with the sign-in sheet or the scorekeeping system.",
     [
         ("HRD", "Protect voter registration and election management systems."),
         ("ACC", "Enforce strict access controls."),
         ("DIN", "Maintain auditable paper records where applicable."),
         ("TST", "Conduct pre-election and post-election security testing."),
         ("IRP", "Establish incident response and public communication procedures."),
     ]),
    (26, "Disinformation Campaigns", 2, 4, 3, ["T1585.001"],
     "Groups spread false information on purpose to confuse or divide people.",
     "Like someone putting up fake official notices all over town.",
     [
         ("PUB", "Establish verified public information channels."),
         ("MON", "Monitor coordinated misinformation campaigns."),
         ("PUB", "Verify the authenticity of public announcements."),
         ("PUB", "Coordinate with appropriate election and public information authorities."),
         ("TRN", "Educate citizens about manipulated content."),
     ]),
    (27, "Transportation System Attacks", 2, 3, 4, ["T1190", "T1486", "T0826"],
     "Someone disrupts the systems that run trains, planes, roads and dispatch.",
     "Like someone playing with the traffic lights and train signals.",
     [
         ("SEG", "Segment transportation control systems."),
         ("HRD", "Protect scheduling and dispatch applications."),
         ("CFG", "Monitor unauthorized system changes."),
         ("REC", "Maintain backup communication and manual operating procedures."),
         ("TST", "Conduct regular security assessments."),
     ]),
    (28, "Oil and Gas Infrastructure Attacks", 2, 3, 5, ["T0831", "T0822", "T0837"],
     "Someone attacks the computers that move and process oil and gas.",
     "Like a stranger turning the valves on a pipeline from far away.",
     [
         ("SEG", "Separate industrial control systems from corporate networks."),
         ("MON", "Monitor control-system activity."),
         ("VEN", "Restrict remote vendor access."),
         ("RED", "Maintain redundant operational controls."),
         ("EXR", "Test emergency shutdown and recovery procedures."),
     ]),
    (29, "Industrial Control System (ICS) Attacks", 2, 3, 5, ["T0836", "T0843", "T0889"],
     "Someone attacks the special computers that run machines in plants and factories.",
     "Like someone grabbing the steering wheel of a machine while it is running.",
     [
         ("INV", "Maintain an inventory of industrial assets."),
         ("SEG", "Enforce network segmentation."),
         ("CFG", "Monitor unauthorized configuration changes."),
         ("RMT", "Use secure remote access."),
         ("IRP", "Establish tested incident response procedures."),
     ]),
    (30, "Operational Technology (OT) Attacks", 2, 3, 5, ["T0886", "T0859", "T0880"],
     "Someone attacks the equipment and sensors that control physical processes.",
     "Like making a thermometer lie so the oven overheats.",
     [
         ("SEG", "Maintain strict separation between IT and OT."),
         ("PAT", "Apply controlled patch management."),
         ("MON", "Monitor equipment behavior and operational anomalies."),
         ("PAM", "Restrict privileged access."),
         ("SAF", "Maintain safe manual operating procedures."),
     ]),
    (31, "Port and Maritime Cyberattacks", 3, 3, 4, ["T1190", "T1486", "T1195"],
     "Someone disrupts ships, ports or the systems that track cargo.",
     "Like scrambling the labels on every container in a port.",
     [
         ("HRD", "Secure cargo management and port operations systems."),
         ("MON", "Monitor unauthorized access to logistics platforms."),
         ("ENC", "Protect vessel and port communications."),
         ("REC", "Maintain backup cargo processing procedures."),
         ("VEN", "Assess third-party shipping software security."),
     ]),
    (32, "Defense Contractor Attacks", 3, 4, 4, ["T1566", "T1078", "T1041"],
     "Someone targets companies that make things for the military, to steal plans or reach the military.",
     "Like robbing the locksmith instead of the bank.",
     [
         ("GOV", "Enforce applicable CMMC and contractual cybersecurity requirements."),
         ("CLS", "Protect Controlled Unclassified Information (CUI)."),
         ("MFA", "Apply MFA and privileged access management."),
         ("DLP", "Monitor data transfers and unauthorized access."),
         ("TST", "Conduct continuous security assessments."),
     ]),
    (33, "Intellectual Property Theft", 3, 4, 4, ["T1213", "T1041", "T1567"],
     "Someone steals designs, formulas or trade secrets.",
     "Like copying a secret recipe and opening a shop across the street.",
     [
         ("CLS", "Classify sensitive intellectual property."),
         ("ENC", "Encrypt proprietary information."),
         ("ACC", "Restrict access based on job responsibilities."),
         ("DLP", "Monitor unusual downloads and data transfers."),
         ("LOG", "Maintain auditable access records."),
     ]),
    (34, "Research Institution Attacks", 3, 4, 3, ["T1566", "T1213", "T1110"],
     "Someone targets universities and laboratories to steal or damage research.",
     "Like stealing a scientist notebook the night before publication.",
     [
         ("HRD", "Secure research databases and laboratory networks."),
         ("CLS", "Protect intellectual property and research datasets."),
         ("MFA", "Enforce MFA."),
         ("DLP", "Monitor unauthorized data transfers."),
         ("HRD", "Maintain secure collaboration environments."),
     ]),
    (35, "Emergency Response System Attacks", 3, 3, 5, ["T1499", "T1498", "T1486"],
     "Someone disrupts 911 and the systems that send police, fire and medical help.",
     "Like cutting the phone line of the fire station.",
     [
         ("RED", "Maintain redundant 911 communication capabilities."),
         ("HRD", "Protect dispatch and emergency management systems."),
         ("MON", "Monitor system availability."),
         ("RED", "Establish alternate emergency communication procedures."),
         ("EXR", "Conduct regular continuity exercises."),
     ]),
    (36, "Law Enforcement System Attacks", 3, 3, 4, ["T1078", "T1213", "T1565"],
     "Someone breaks into police systems to read, change or delete sensitive records.",
     "Like an intruder in the police evidence room.",
     [
         ("ACC", "Enforce role-based access control."),
         ("ENC", "Encrypt criminal justice information."),
         ("LOG", "Maintain tamper-resistant audit logs."),
         ("MON", "Monitor unauthorized database searches."),
         ("GOV", "Follow applicable CJIS security requirements."),
     ]),
    (37, "Biotechnology and Pharmaceutical Attacks", 3, 3, 4, ["T1213", "T0836", "T1195"],
     "Someone targets medicine and laboratory companies to steal research or alter production.",
     "Like someone changing the amounts on a medicine recipe card.",
     [
         ("HRD", "Protect laboratory and manufacturing systems."),
         ("ACC", "Restrict access to research data."),
         ("DIN", "Monitor manufacturing process integrity."),
         ("VEN", "Secure pharmaceutical supply chain applications."),
         ("BKP", "Maintain validated backups and recovery procedures."),
     ]),
    (38, "Water and Wastewater SCADA Attacks", 3, 3, 5, ["T0836", "T0883", "T0859"],
     "Someone attacks the control screens and sensors used to run water and wastewater plants.",
     "Like someone taking over the remote control of the pumps.",
     [
         ("SEG", "Separate SCADA networks from public-facing systems."),
         ("MFA", "Enforce strong authentication."),
         ("MON", "Monitor sensor and control-system anomalies."),
         ("RMT", "Restrict remote access."),
         ("SAF", "Maintain independent operational safety checks."),
     ]),
    (39, "Distributed Denial-of-Service (DDoS) Attacks", 3, 4, 3, ["T1498", "T1499"],
     "A flood of fake traffic makes a website or service too busy to help real users.",
     "Like a thousand prank callers keeping a store phone busy all day.",
     [
         ("DOS", "Deploy DDoS mitigation services."),
         ("DOS", "Use traffic filtering and rate limiting."),
         ("RED", "Implement redundant hosting and network capacity."),
         ("MON", "Monitor traffic anomalies."),
         ("IRP", "Establish an incident escalation process."),
     ]),
    (40, "API Security Attacks", 3, 4, 4, ["T1190", "T1528", "T1499"],
     "Someone abuses the connection points that let software programs talk to each other.",
     "Like a stranger giving orders at the kitchen door of a restaurant.",
     [
         ("API", "Enforce strong API authentication and authorization."),
         ("API", "Validate all incoming data."),
         ("API", "Apply rate limiting."),
         ("API", "Use API gateways and continuous API monitoring."),
         ("TST", "Conduct regular API security testing."),
     ]),
    (41, "Botnet Attacks", 4, 3, 3, ["T1584.005", "T1071"],
     "Many infected devices are secretly controlled together to carry out attacks.",
     "Like a remote-controlled army made of other people's gadgets.",
     [
         ("MON", "Monitor unusual outbound network traffic."),
         ("EDR", "Deploy endpoint protection."),
         ("PAT", "Remove unsupported or compromised devices."),
         ("HRD", "Apply secure device configurations."),
         ("TIN", "Maintain network-level threat intelligence."),
     ]),
    (42, "DNS Attacks", 4, 3, 4, ["T1584.002", "T1071.004", "T1557"],
     "Someone tampers with the internet address book so people are sent to the wrong place.",
     "Like changing a phone book so the bank number rings a thief.",
     [
         ("DNS", "Use DNS security filtering."),
         ("PAM", "Protect DNS administrative accounts."),
         ("CFG", "Monitor unauthorized DNS record changes."),
         ("DNS", "Use DNSSEC where appropriate."),
         ("DNS", "Maintain trusted DNS resolution services."),
     ]),
    (43, "Man-in-the-Middle Attacks", 4, 3, 3, ["T1557", "T1040", "T1539"],
     "Someone secretly sits between two parties and reads or changes their messages.",
     "Like a mail carrier who opens, edits and reseals your letters.",
     [
         ("ENC", "Enforce encrypted communications using TLS."),
         ("ENC", "Validate digital certificates."),
         ("ZTA", "Use secure VPN or Zero Trust access."),
         ("RMT", "Prevent use of untrusted networks for sensitive operations."),
         ("MON", "Monitor certificate and connection anomalies."),
     ]),
    (44, "Data Exfiltration Attacks", 4, 4, 4, ["T1041", "T1567", "T1048"],
     "Someone quietly copies sensitive data and sends it outside.",
     "Like someone walking out every day with a few pages hidden in a coat.",
     [
         ("CLS", "Classify and monitor sensitive information."),
         ("DLP", "Deploy data loss prevention (DLP)."),
         ("DLP", "Restrict unauthorized file transfers."),
         ("DLP", "Monitor unusual cloud and network downloads."),
         ("ENC", "Encrypt sensitive information."),
     ]),
    (45, "Privilege Escalation Attacks", 4, 4, 4, ["T1068", "T1548", "T1078.002"],
     "Someone with a small amount of access finds a way to become an administrator.",
     "Like a hotel guest who turns a room key into a master key.",
     [
         ("ACC", "Apply least-privilege access."),
         ("PAM", "Use privileged access management (PAM)."),
         ("CFG", "Monitor administrative account changes."),
         ("ACC", "Remove unnecessary permissions."),
         ("ACC", "Review privileged access regularly."),
     ]),
    (46, "Lateral Movement Attacks", 4, 4, 4, ["T1021", "T1550", "T1570"],
     "After breaking into one computer, the attacker moves to others.",
     "Like a burglar who gets in by one window and then walks from room to room.",
     [
         ("SEG", "Segment networks and security zones."),
         ("PAM", "Restrict administrative account reuse."),
         ("MON", "Monitor unusual authentication patterns."),
         ("EDR", "Deploy EDR and network detection."),
         ("OFF", "Isolate compromised devices quickly."),
     ]),
    (47, "Authentication System Attacks", 4, 5, 4, ["T1110", "T1556", "T1621"],
     "Someone attacks the sign-in system itself.",
     "Like attacking the front desk that hands out all the keys.",
     [
         ("MFA", "Implement phishing-resistant MFA."),
         ("HRD", "Secure identity providers."),
         ("MON", "Monitor unusual authentication attempts."),
         ("ZTA", "Apply account lockout and risk-based access policies."),
         ("VER", "Protect identity recovery processes."),
     ]),
    (48, "Mobile Device Attacks", 4, 3, 3, ["T1660", "T1474", "T1461"],
     "Someone attacks phones and tablets used for work.",
     "Like picking a pocket to get a wallet, keys and diary all at once.",
     [
         ("MDM", "Implement mobile device management (MDM)."),
         ("MDM", "Enforce device encryption and screen locks."),
         ("ALW", "Require approved applications."),
         ("MDM", "Monitor compromised or noncompliant devices."),
         ("MDM", "Support remote device revocation and wiping."),
     ]),
    (49, "IoT Device Attacks", 4, 4, 3, ["T1078.001", "T1584.008", "T1190"],
     "Someone takes over connected gadgets such as cameras, sensors and smart devices.",
     "Like a burglar coming in through a forgotten garage door.",
     [
         ("INV", "Maintain an IoT asset inventory."),
         ("HRD", "Change default credentials."),
         ("PAT", "Update firmware regularly."),
         ("SEG", "Segment IoT devices from sensitive networks."),
         ("MON", "Monitor unusual device communications."),
     ]),
    (50, "Cyber Espionage", 4, 4, 4, ["T1114", "T1213", "T1041"],
     "Skilled groups quietly break in and stay for a long time to collect secrets.",
     "Like a hidden microphone in a meeting room.",
     [
         ("CLS", "Apply data classification and access controls."),
         ("MON", "Monitor suspicious access to sensitive information."),
         ("PAM", "Protect privileged accounts."),
         ("EDR", "Deploy endpoint and network monitoring."),
         ("INS", "Conduct insider-threat and counterintelligence assessments."),
     ]),
    (51, "Cyberattacks Against Nuclear Infrastructure", 5, 2, 5, ["T0880", "T0837", "T0847"],
     "Someone targets computers at nuclear sites. Safety systems must stay separate and trustworthy.",
     "Like making sure the emergency brake never depends on the radio.",
     [
         ("SEG", "Apply strict separation of safety and business systems."),
         ("ACC", "Enforce highly controlled physical and logical access."),
         ("CFG", "Monitor configuration and operational changes."),
         ("SAF", "Maintain independent safety mechanisms."),
         ("TST", "Conduct specialized security and resilience assessments."),
     ]),
    (52, "AI Agent Manipulation", 5, 4, 4, ["AML.T0051", "AML.T0053", "AML.T0080"],
     "Someone tricks an artificial intelligence helper into doing something harmful.",
     "Like a con artist giving false instructions to a new, eager assistant.",
     [
         ("ACC", "Give each AI agent only the permissions it needs."),
         ("HUM", "Require human approval for high-impact actions."),
         ("AIV", "Validate instructions and retrieved information."),
         ("LOG", "Maintain complete agent activity logs."),
         ("OFF", "Provide emergency agent shutdown and credential revocation capabilities."),
     ]),
    (53, "Data Poisoning Attacks", 5, 2, 3, ["AML.T0020", "AML.T0019", "AML.T0059"],
     "Someone slips bad examples into the data used to teach an artificial intelligence system.",
     "Like putting wrong answers in a student textbook.",
     [
         ("AIV", "Validate training data sources."),
         ("AIV", "Track dataset provenance and changes."),
         ("AIV", "Detect unusual or inconsistent data."),
         ("DIN", "Maintain trusted baseline datasets."),
         ("TST", "Test model performance against corrupted-data scenarios."),
     ]),
    (54, "Model Theft and AI Model Manipulation", 5, 2, 3, ["AML.T0024", "AML.T0044", "AML.T0018"],
     "Someone steals or alters an artificial intelligence model.",
     "Like stealing or secretly rewiring an expert adviser.",
     [
         ("ACC", "Restrict access to model files and endpoints."),
         ("HRD", "Protect model repositories."),
         ("MON", "Monitor unusual model extraction activity."),
         ("SBM", "Verify model integrity before deployment."),
         ("SBM", "Maintain version control and signed releases."),
     ]),
    (55, "RAG System Attacks", 5, 3, 3, ["AML.T0070", "AML.T0071", "AML.T0051"],
     "Someone plants false documents in the library that an artificial intelligence system reads before it answers.",
     "Like slipping a fake page into an encyclopedia.",
     [
         ("AIV", "Validate documents before indexing."),
         ("ACC", "Enforce document-level access controls."),
         ("HRD", "Protect vector databases."),
         ("MON", "Monitor prompt injection and suspicious retrieval behavior."),
         ("HUM", "Require source verification for high-impact AI recommendations."),
     ]),
    (56, "Graph Database Attacks", 5, 2, 3, ["T1190", "T1565.001", "T1485"],
     "Someone changes the map of connections between people, systems and threats.",
     "Like moving the strings on a detective board so they point to the wrong person.",
     [
         ("ACC", "Enforce role-based graph database permissions."),
         ("DIN", "Validate data relationships and provenance."),
         ("CFG", "Monitor unauthorized graph modifications."),
         ("LOG", "Maintain immutable audit records."),
         ("BKP", "Back up and verify graph database integrity."),
     ]),
    (57, "Cyberattacks Against National Supply Chains", 5, 4, 4, ["T1195", "T1199", "T0862"],
     "Someone attacks the chain of suppliers that the whole country relies on.",
     "Like damaging one bridge that every delivery truck must cross.",
     [
         ("VEN", "Establish supplier risk assessments."),
         ("SBM", "Verify product and software authenticity."),
         ("VEN", "Monitor supply chain dependencies."),
         ("RED", "Maintain alternative suppliers where practical."),
         ("IRP", "Establish incident notification and recovery agreements."),
     ]),
    (58, "Social Engineering Attacks", 5, 5, 3, ["T1566", "T1598", "T1204"],
     "Someone tricks a person, rather than a computer, into giving access or information.",
     "Like a stranger in a uniform who talks his way past the front desk.",
     [
         ("TRN", "Conduct recurring employee awareness training."),
         ("VER", "Require independent verification of sensitive requests."),
         ("RPT", "Establish secure reporting channels."),
         ("TRN", "Use phishing simulations."),
         ("MON", "Monitor unusual account and access activities."),
     ]),
    (59, "Destruction of Digital Evidence", 5, 2, 3, ["T1070", "T1685", "T1485"],
     "Someone deletes or changes logs so nobody can tell what happened.",
     "Like a burglar who takes the security camera recordings.",
     [
         ("LOG", "Maintain centralized, tamper-resistant logging."),
         ("LOG", "Restrict log deletion privileges."),
         ("LOG", "Use immutable audit storage."),
         ("LOG", "Synchronize system clocks."),
         ("IRP", "Maintain documented forensic preservation procedures."),
     ]),
    (60, "Coordinated Multi-Domain Cyberattacks", 5, 3, 5, ["T1498", "T1486", "T1195"],
     "Several attacks hit different systems at the same time, as one plan.",
     "Like setting off alarms on one side of town while robbing the other side.",
     [
         ("TIN", "Establish cross-sector threat intelligence sharing."),
         ("MON", "Correlate security events across IT, OT, cloud, identity and AI environments."),
         ("IRP", "Maintain a centralized incident coordination capability."),
         ("EXR", "Conduct national-level tabletop and recovery exercises."),
         ("IRP", "Establish predefined escalation and continuity procedures."),
     ]),
]

# Technique names checked against MITRE ATT&CK 20.2 (Enterprise, ICS, Mobile) and MITRE ATLAS 5.6.0.
TECHNIQUES = {
    "AML.T0018": ("Manipulate AI Model", "ATLAS"),
    "AML.T0019": ("Publish Poisoned Datasets", "ATLAS"),
    "AML.T0020": ("Poison Training Data", "ATLAS"),
    "AML.T0024": ("Exfiltration via AI Inference API", "ATLAS"),
    "AML.T0044": ("Full AI Model Access", "ATLAS"),
    "AML.T0051": ("LLM Prompt Injection", "ATLAS"),
    "AML.T0052": ("Phishing", "ATLAS"),
    "AML.T0053": ("AI Agent Tool Invocation", "ATLAS"),
    "AML.T0059": ("Erode Dataset Integrity", "ATLAS"),
    "AML.T0070": ("RAG Poisoning", "ATLAS"),
    "AML.T0071": ("False RAG Entry Injection", "ATLAS"),
    "AML.T0080": ("AI Agent Context Poisoning", "ATLAS"),
    "AML.T0088": ("Generate Deepfakes", "ATLAS"),
    "T0822": ("External Remote Services", "ATT&CK ICS"),
    "T0826": ("Loss of Availability", "ATT&CK ICS"),
    "T0831": ("Manipulation of Control", "ATT&CK ICS"),
    "T0836": ("Modify Parameter", "ATT&CK ICS"),
    "T0837": ("Loss of Protection", "ATT&CK ICS"),
    "T0843": ("Program Download", "ATT&CK ICS"),
    "T0847": ("Replication Through Removable Media", "ATT&CK ICS"),
    "T0859": ("Valid Accounts", "ATT&CK ICS"),
    "T0862": ("Supply Chain Compromise", "ATT&CK ICS"),
    "T0880": ("Loss of Safety", "ATT&CK ICS"),
    "T0883": ("Internet Accessible Device", "ATT&CK ICS"),
    "T0886": ("Remote Services", "ATT&CK ICS"),
    "T0889": ("Modify Program", "ATT&CK ICS"),
    "T1021": ("Remote Services", "ATT&CK Enterprise"),
    "T1040": ("Network Sniffing", "ATT&CK Enterprise"),
    "T1041": ("Exfiltration Over C2 Channel", "ATT&CK Enterprise"),
    "T1048": ("Exfiltration Over Alternative Protocol", "ATT&CK Enterprise"),
    "T1068": ("Exploitation for Privilege Escalation", "ATT&CK Enterprise"),
    "T1070": ("Indicator Removal", "ATT&CK Enterprise"),
    "T1071": ("Application Layer Protocol", "ATT&CK Enterprise"),
    "T1071.004": ("DNS", "ATT&CK Enterprise"),
    "T1078": ("Valid Accounts", "ATT&CK Enterprise"),
    "T1078.001": ("Default Accounts", "ATT&CK Enterprise"),
    "T1078.002": ("Domain Accounts", "ATT&CK Enterprise"),
    "T1078.004": ("Cloud Accounts", "ATT&CK Enterprise"),
    "T1110": ("Brute Force", "ATT&CK Enterprise"),
    "T1111": ("Multi-Factor Authentication Interception", "ATT&CK Enterprise"),
    "T1114": ("Email Collection", "ATT&CK Enterprise"),
    "T1133": ("External Remote Services", "ATT&CK Enterprise"),
    "T1190": ("Exploit Public-Facing Application", "ATT&CK Enterprise"),
    "T1195": ("Supply Chain Compromise", "ATT&CK Enterprise"),
    "T1199": ("Trusted Relationship", "ATT&CK Enterprise"),
    "T1203": ("Exploitation for Client Execution", "ATT&CK Enterprise"),
    "T1204": ("User Execution", "ATT&CK Enterprise"),
    "T1213": ("Data from Information Repositories", "ATT&CK Enterprise"),
    "T1461": ("Lockscreen Bypass", "ATT&CK Mobile"),
    "T1474": ("Supply Chain Compromise", "ATT&CK Mobile"),
    "T1485": ("Data Destruction", "ATT&CK Enterprise"),
    "T1486": ("Data Encrypted for Impact", "ATT&CK Enterprise"),
    "T1489": ("Service Stop", "ATT&CK Enterprise"),
    "T1490": ("Inhibit System Recovery", "ATT&CK Enterprise"),
    "T1495": ("Firmware Corruption", "ATT&CK Enterprise"),
    "T1498": ("Network Denial of Service", "ATT&CK Enterprise"),
    "T1499": ("Endpoint Denial of Service", "ATT&CK Enterprise"),
    "T1528": ("Steal Application Access Token", "ATT&CK Enterprise"),
    "T1530": ("Data from Cloud Storage", "ATT&CK Enterprise"),
    "T1539": ("Steal Web Session Cookie", "ATT&CK Enterprise"),
    "T1548": ("Abuse Elevation Control Mechanism", "ATT&CK Enterprise"),
    "T1550": ("Use Alternate Authentication Material", "ATT&CK Enterprise"),
    "T1555": ("Credentials from Password Stores", "ATT&CK Enterprise"),
    "T1556": ("Modify Authentication Process", "ATT&CK Enterprise"),
    "T1557": ("Adversary-in-the-Middle", "ATT&CK Enterprise"),
    "T1561": ("Disk Wipe", "ATT&CK Enterprise"),
    "T1565": ("Data Manipulation", "ATT&CK Enterprise"),
    "T1565.001": ("Stored Data Manipulation", "ATT&CK Enterprise"),
    "T1566": ("Phishing", "ATT&CK Enterprise"),
    "T1566.002": ("Spearphishing Link", "ATT&CK Enterprise"),
    "T1567": ("Exfiltration Over Web Service", "ATT&CK Enterprise"),
    "T1570": ("Lateral Tool Transfer", "ATT&CK Enterprise"),
    "T1580": ("Cloud Infrastructure Discovery", "ATT&CK Enterprise"),
    "T1584.002": ("DNS Server", "ATT&CK Enterprise"),
    "T1584.005": ("Botnet", "ATT&CK Enterprise"),
    "T1584.008": ("Network Devices", "ATT&CK Enterprise"),
    "T1585.001": ("Social Media Accounts", "ATT&CK Enterprise"),
    "T1588.007": ("Artificial Intelligence", "ATT&CK Enterprise"),
    "T1595": ("Active Scanning", "ATT&CK Enterprise"),
    "T1598": ("Phishing for Information", "ATT&CK Enterprise"),
    "T1602": ("Data from Configuration Repository", "ATT&CK Enterprise"),
    "T1621": ("Multi-Factor Authentication Request Generation", "ATT&CK Enterprise"),
    "T1657": ("Financial Theft", "ATT&CK Enterprise"),
    "T1660": ("Phishing", "ATT&CK Mobile"),
    "T1684.001": ("Impersonation", "ATT&CK Enterprise"),
    "T1685": ("Disable or Modify Tools", "ATT&CK Enterprise"),
}

OT_CATEGORIES = [1, 2, 3, 27, 28, 29, 30, 38, 51]
AI_CATEGORIES = [18, 19, 20, 52, 53, 54, 55]

STANDARDS = [
    ("NIST Cybersecurity Framework 2.0", "A common language for managing cyber risk. It has six functions.",
     "Every guardrail is mapped to one of its functions."),
    ("NIST SP 800-53", "A large catalog of detailed security controls used by federal agencies.",
     "Every guardrail is mapped to related controls."),
    ("MITRE ATT&CK", "A public library of the methods that real attackers use.",
     "Attack categories are mapped to techniques. AI attacks use the sister library, MITRE ATLAS."),
    ("CISA Cross-Sector Cybersecurity Performance Goals", "A short list of the most useful basics for any organization.",
     "Reference only. Individual goals are not mapped in this version."),
    ("Zero Trust Architecture NIST SP 800-207", "The idea that nobody is trusted automatically, even inside the network.",
     "Guardrails are grouped under the seven DoD Zero Trust pillars."),
    ("NIST AI Risk Management Framework", "Guidance for using artificial intelligence safely.",
     "The AI related attack categories are scored as a group."),
    ("IEC 62443", "Security standards for industrial control systems.",
     "The industrial attack categories are scored as a group."),
]

STATUS_VALUES = ["Not Started", "Planned", "Partially Implemented", "Implemented"]
STATUS_CREDIT = {"Not Assessed": 0.0, "Not Started": 0.0, "Planned": 0.0, "Partially Implemented": 0.5, "Implemented": 1.0}
TEST_VALUES = ["Not Tested", "Failed", "Partially Passed", "Passed"]
RATINGS = ["Critical", "High", "Medium", "Low"]
RATING_COLORS = {"Critical": "#dc3c3d", "High": "#f18a59", "Medium": "#fbb315", "Low": "#0aac23"}
RATING_LIMITS = {"Critical": 60, "High": 35, "Medium": 15, "Low": 0}
RATING_DAYS = {"Critical": 30, "High": 90, "Medium": 180, "Low": 365}
MAX_REDUCTION = 0.90
STALE_DAYS = 365
STALE_FACTOR = 0.75

# field: (required, allowed values, plain meaning, example, why it matters)
FIELDS = {
    "organization": ("No", "Any text", "The name of the agency, company or site being checked.", "Sample Federal Agency",
                     "Lets you compare several organizations in one file."),
    "guardrail_id": ("Yes", "G1.1 to G60.5", "The code of the safety measure. G14.2 means attack 14, guardrail 2.", "G14.2",
                     "Connects your answer to the right attack and explanation."),
    "applicable": ("No", "Yes or No", "Does this safety measure make sense for you?", "Yes",
                   "A hospital does not run nuclear plants. Items marked No are left out of the score."),
    "implementation_status": ("Yes", ", ".join(STATUS_VALUES), "Is the safety measure set up?", "Implemented",
                              "This is the claim. It says what people believe is in place."),
    "test_result": ("Yes", ", ".join(TEST_VALUES), "Did someone check that it really works?", "Passed",
                    "This is the proof. A claim without proof earns only half credit."),
    "effectiveness_pct": ("No", "0 to 100, or blank", "Out of 100 tries, how many times did it work in the test?", "92",
                          "Separates a weak pass from a strong pass."),
    "last_test_date": ("No", "YYYY-MM-DD", "The day of the last test.", "2026-09-15",
                       "Old proof loses value. After 365 days, or with no date, credit drops by one quarter."),
    "likelihood_1to5": ("No", "1 to 5", "How likely is this attack? 1 is rare and 5 is expected.", "4",
                        "A more likely attack deserves attention sooner."),
    "impact_1to5": ("No", "1 to 5", "How bad would it be? 1 is minor and 5 is a disaster.", "5",
                    "A more harmful attack deserves attention sooner."),
    "asset_name": ("No", "Any text", "The main system that the guardrail protects.", "Patient Records System",
                   "Shows what would be hurt. Used in the relationship graph."),
    "control_owner": ("No", "Job title is best", "Who is responsible for fixing it?", "Identity Team Lead",
                      "Work without an owner does not get done."),
    "evidence_reference": ("No", "Any text", "Where the proof is kept.", "TEST-2026-014",
                           "Lets an auditor find the proof."),
}
CALC_FIELDS = {
    "category_id and category_name": "The number and name of the attack, from 1 to 60.",
    "theme_title": "The kind of safety measure in plain words, such as Keep safe copies.",
    "principle": "Which of the six jobs the measure does: Prevent, Detect, Contain, Respond, Recover or Verify.",
    "credit": "How much protection the measure earns, from 0 (none) to 1 (fully proven).",
    "finding": "A short description of the situation, such as In place, not tested.",
    "protection_score": "The average credit of all guardrails for one attack, from 0 to 100. Higher is better.",
    "starting_risk": "Likelihood times impact times 4. This is the risk before any protection, from 4 to 100.",
    "remaining_risk": "The risk left after protection, from 0 to 100. Lower is better.",
    "rating": "Critical is 60 or more. High is 35 to below 60. Medium is 15 to below 35. Low is below 15.",
    "risk_points_removed": "How much the remaining risk of that attack would drop if this one guardrail were fully fixed and proven.",
    "claimed_pct": "The percent of guardrails that people say are in place.",
    "proven_pct": "The percent that are in place and passed a test in the last 365 days, with effectiveness of 80 or more if it was measured.",
}
EVENT_FIELDS = {
    "timestamp": ("Yes", "When it happened.", "2026-11-03 02:14"),
    "source_environment": ("Yes", "Where it was seen: IT, OT, Cloud, Identity or AI.", "Cloud"),
    "event_type": ("Yes", "What happened, in a few words.", "Large data download"),
    "asset_name": ("Yes", "The system involved.", "File Server 02"),
    "user_name": ("No", "The account involved.", "user_017"),
    "severity_1to10": ("No", "How serious the tool thinks it is. 10 is worst.", "8"),
    "failed_logins": ("No", "How many wrong sign in attempts.", "14"),
    "data_mb_out": ("No", "How much data left, in megabytes.", "2300"),
}


@st.cache_data
def framework():
    rows = []
    for num, name, sec, lik, imp, _, _, _, guards in ATTACKS:
        for i, (key, text) in enumerate(guards, 1):
            t = THEMES[key]
            rows.append(dict(category_id=num, category_name=name, section=SECTIONS[sec], guardrail_id=f"G{num}.{i}",
                             guardrail=text, theme=key, theme_title=t[0], principle=t[1], zt_pillar=t[2],
                             csf_function=t[3], nist_controls=", ".join(t[4]), base_likelihood=lik, base_impact=imp))
    return pd.DataFrame(rows)


ATTACK_BY_ID = {a[0]: a for a in ATTACKS}

# ---------------------------------------------------------------------------
# PART 2. SYNTHETIC DATA
# ---------------------------------------------------------------------------

SYN_ORGS = {
    "Sample Federal Agency": (0.66, [2, 3, 6, 28, 31, 37, 38, 51],
                              ["Identity Service", "Citizen Services Portal", "Case Management Database", "Cloud Platform", "Agency Network"]),
    "Sample Power and Water Utility": (0.50, [6, 8, 9, 25, 32, 36, 37, 51],
                                       ["Grid Control Center", "Water Treatment Controller", "Customer Billing System", "Field Sensor Network", "Corporate Network"]),
    "Sample Regional Hospital": (0.42, [2, 3, 8, 9, 10, 25, 27, 28, 31, 32, 36, 38, 51],
                                 ["Patient Records System", "Medical Device Network", "Pharmacy System", "Backup Server", "Staff Email"]),
}
OWNERS = ["Identity Team Lead", "Network Team Lead", "Security Operations Lead", "Backup Administrator", "Risk Manager", "Application Owner"]


def synthetic_assessment(seed=60, lift=0.0, as_of=None):
    """Made up answers for three made up organizations."""
    as_of = as_of or date.today()
    rng = np.random.default_rng(seed)
    rows = []
    for org, (mat, skip, assets) in SYN_ORGS.items():
        for r in framework().itertuples():
            m = float(np.clip(mat + lift + rng.normal(0, 0.16), 0.05, 0.95))
            p = np.array([(1 - m) ** 2, (1 - m) * m * 0.7, (1 - m) * m * 1.3 + 0.05, m ** 2 + 0.05])
            status = STATUS_VALUES[int(rng.choice(4, p=p / p.sum()))]
            test, eff, when = "Not Tested", None, ""
            if status in ("Implemented", "Partially Implemented") and rng.random() < 0.35 + 0.5 * m:
                test = str(rng.choice(TEST_VALUES[1:], p=[0.16, 0.24, 0.60] if status == "Implemented" else [0.30, 0.55, 0.15]))
                eff = int({"Failed": rng.integers(5, 40), "Partially Passed": rng.integers(45, 80), "Passed": rng.integers(80, 100)}[test])
                when = (as_of - timedelta(days=int(rng.integers(10, 480)))).isoformat()
            rows.append(dict(organization=org, guardrail_id=r.guardrail_id, applicable="No" if r.category_id in skip else "Yes",
                             implementation_status=status, test_result=test, effectiveness_pct=eff, last_test_date=when,
                             likelihood_1to5=r.base_likelihood, impact_1to5=r.base_impact,
                             asset_name=assets[int(rng.integers(len(assets)))], control_owner=OWNERS[int(rng.integers(len(OWNERS)))],
                             evidence_reference=f"SAMPLE-{rng.integers(1000, 9999)}" if when else ""))
    return pd.DataFrame(rows)


def synthetic_events(seed=7, n=400):
    rng = np.random.default_rng(seed)
    start = datetime.combine(date.today() - timedelta(days=14), datetime.min.time())
    kinds = {"IT": ["Program started", "File opened", "Failed sign in"], "OT": ["Sensor reading changed", "Controller setting viewed"],
             "Cloud": ["Storage opened", "Cloud setting changed"], "Identity": ["Sign in", "Failed sign in", "Password changed"],
             "AI": ["AI question asked", "Document added to AI library"]}
    rows = []
    for _ in range(n):
        env = str(rng.choice(list(kinds), p=[0.35, 0.15, 0.2, 0.22, 0.08]))
        kind = str(rng.choice(kinds[env]))
        rows.append(dict(timestamp=start + timedelta(days=int(rng.integers(0, 14)), hours=int(np.clip(rng.normal(13, 3), 0, 23)), minutes=int(rng.integers(60))),
                         source_environment=env, event_type=kind, asset_name=f"{env} System {rng.integers(1, 9):02d}",
                         user_name=f"user_{rng.integers(1, 60):03d}", severity_1to10=int(np.clip(rng.normal(2.5, 1.1), 1, 6)),
                         failed_logins=int(rng.integers(1, 4)) if "Failed" in kind else 0, data_mb_out=round(float(rng.exponential(12)), 1)))
    story = [("Identity", "Many failed sign ins then success", "Identity System 01", 8, 46, 0), ("IT", "New administrator created", "IT System 03", 9, 0, 4),
             ("Cloud", "Large data download", "Cloud System 02", 9, 0, 5200), ("OT", "Controller setting changed", "OT System 04", 10, 0, 1),
             ("AI", "AI instructions changed", "AI System 01", 8, 0, 3)]
    t0 = start + timedelta(days=10, hours=2, minutes=5)
    for i, (env, kind, asset, sev, fails, mb) in enumerate(story):
        rows.append(dict(timestamp=t0 + timedelta(minutes=38 * i), source_environment=env, event_type=kind, asset_name=asset,
                         user_name="svc_backup", severity_1to10=sev, failed_logins=fails, data_mb_out=mb))
    return pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)


def synthetic_evidence(seed=11):
    rng = np.random.default_rng(seed)
    yn = lambda p: "Yes" if rng.random() < p else "No"
    acc = pd.DataFrame([dict(account=f"user_{i:03d}", is_admin="Yes" if i <= 12 else "No",
                             mfa_type=str(rng.choice(["Security Key", "App", "SMS", "None"], p=[0.7, 0.2, 0.05, 0.05] if i <= 12 else [0.15, 0.6, 0.15, 0.10])),
                             days_since_login=int(rng.exponential(25)) + (120 if i in (4, 9) else 0)) for i in range(1, 121)])
    dev = pd.DataFrame([dict(device=f"device_{i:03d}", device_type=(k := str(rng.choice(["Computer", "Server", "Mobile", "IoT", "OT"], p=[0.45, 0.2, 0.15, 0.1, 0.1]))),
                             edr_installed=yn(0.93) if k in ("Computer", "Server") else "No", days_since_patch=int(rng.exponential(18)),
                             vendor_supported=yn(0.94), default_password_changed=yn(0.82 if k in ("IoT", "OT") else 0.99),
                             separate_network=yn(0.7 if k in ("IoT", "OT") else 0.3), encrypted=yn(0.97 if k == "Mobile" else 0.85)) for i in range(1, 151)])
    bak = pd.DataFrame([dict(system=f"system_{i:02d}", offline_copy=yn(0.8), cannot_be_changed=yn(0.75), days_since_restore_test=int(rng.integers(5, 260))) for i in range(1, 31)])
    return {"Accounts": acc, "Devices": dev, "Backups": bak}


# ---------------------------------------------------------------------------
# PART 3. READING AND CHECKING UPLOADED DATA
# ---------------------------------------------------------------------------

def read_table(upload):
    """Read CSV or Excel as text so that nothing is changed silently."""
    raw = upload.getvalue()
    if upload.name.lower().endswith(".xlsx"):
        df = pd.read_excel(io.BytesIO(raw), dtype=str, keep_default_na=False)
    else:
        df = None
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, encoding=enc, sep=None, engine="python")
                break
            except UnicodeDecodeError:
                continue
    df.columns = [str(c).strip() for c in df.columns]
    if df.empty:
        raise ValueError("The file has column names but no rows.")

    def tidy(v):
        v = str(v).strip()
        v = v[1:] if v[:1] == "'" and v[1:2] in ("=", "+", "-", "@") else v
        return "" if v.lower() in ("nan", "nat") else v
    return df.map(tidy)


def norm(text):
    return "".join(ch for ch in str(text).lower() if ch.isalnum())


ALIASES = {
    "organization": ["org", "agency", "company", "site"], "guardrail_id": ["guardrail", "controlid", "id"],
    "applicable": ["inscope", "applies"], "implementation_status": ["status", "implementation", "implemented"],
    "test_result": ["test", "result", "testing"], "effectiveness_pct": ["effectiveness", "effectivenesspercent", "passrate"],
    "last_test_date": ["testdate", "lasttested", "datetested"], "likelihood_1to5": ["likelihood", "probability"],
    "impact_1to5": ["impact", "consequence"], "asset_name": ["asset", "system"], "control_owner": ["owner", "responsible"],
    "evidence_reference": ["evidence", "proof"],
}
STATUS_WORDS = {"notstarted": "Not Started", "no": "Not Started", "none": "Not Started", "notimplemented": "Not Started", "planned": "Planned",
                "partial": "Partially Implemented", "partially": "Partially Implemented", "partiallyimplemented": "Partially Implemented",
                "inprogress": "Partially Implemented", "implemented": "Implemented", "yes": "Implemented", "complete": "Implemented",
                "fullyimplemented": "Implemented", "notassessed": "Not Assessed", "": "Not Assessed"}
TEST_WORDS = {"nottested": "Not Tested", "": "Not Tested", "untested": "Not Tested", "failed": "Failed", "fail": "Failed",
              "partiallypassed": "Partially Passed", "partial": "Partially Passed", "partialpass": "Partially Passed", "passed": "Passed", "pass": "Passed"}


def guess_column(field, columns):
    lookup = {norm(c): c for c in columns}
    for cand in [field] + ALIASES.get(field, []):
        if norm(cand) in lookup:
            return lookup[norm(cand)]
    return None


def clean_assessment(raw, mapping, as_of=None):
    """Return a clean table and a list of every problem found. Nothing is fixed in silence."""
    as_of = as_of or date.today()
    fw = framework().set_index("guardrail_id")
    issues, rows = [], []

    def note(line, field, value, action):
        issues.append({"file_row": str(line), "field": field, "value_found": str(value)[:60], "what_was_done": action})

    get = lambda rec, f: str(rec.get(mapping.get(f) or "", "")).strip()
    for n, rec in enumerate(raw.to_dict("records"), 2):
        gid = get(rec, "guardrail_id").upper().replace(" ", "")
        gid = gid if gid.startswith("G") else "G" + gid
        if gid not in fw.index:
            note(n, "guardrail_id", get(rec, "guardrail_id"), "Row skipped. The code is not in the framework.")
            continue
        base = fw.loc[gid]
        st_raw, te_raw = get(rec, "implementation_status"), get(rec, "test_result")
        status, test = STATUS_WORDS.get(norm(st_raw)), TEST_WORDS.get(norm(te_raw))
        if status is None:
            note(n, "implementation_status", st_raw, "Not recognized. Treated as Not Assessed, which earns no credit.")
            status = "Not Assessed"
        if test is None:
            note(n, "test_result", te_raw, "Not recognized. Treated as Not Tested.")
            test = "Not Tested"
        eff, e_raw = None, get(rec, "effectiveness_pct").replace("%", "")
        if e_raw:
            try:
                eff = float(e_raw)
                if not 0 <= eff <= 100:
                    raise ValueError
            except ValueError:
                note(n, "effectiveness_pct", e_raw, "Must be 0 to 100. Left blank.")
                eff = None
        when, d_raw = "", get(rec, "last_test_date")
        if d_raw:
            d = pd.to_datetime(d_raw, errors="coerce")
            if pd.isna(d):
                note(n, "last_test_date", d_raw, "Not a date. Left blank.")
            elif d.date() > as_of:
                note(n, "last_test_date", d_raw, "Date is in the future. Left blank.")
            else:
                when = d.date().isoformat()
        nums = {}
        for f, b in (("likelihood_1to5", base.base_likelihood), ("impact_1to5", base.base_impact)):
            v = get(rec, f)
            try:
                x = float(v)
                if not 1 <= x <= 5:
                    raise ValueError
                nums[f] = x
            except ValueError:
                if v:
                    note(n, f, v, f"Must be 1 to 5. The starter value {b} was used.")
                nums[f] = float(b)
        app = norm(get(rec, "applicable"))
        if app not in ("", "yes", "y", "true", "1", "no", "n", "false", "0"):
            note(n, "applicable", get(rec, "applicable"), "Not recognized. Treated as Yes.")
        if status in ("Not Started", "Planned") and test in ("Passed", "Partially Passed"):
            note(n, "test_result", te_raw, "Kept, but it disagrees with the status. No credit until the status is corrected.")
        rows.append(dict(organization=get(rec, "organization") or "My Organization", guardrail_id=gid,
                         applicable="No" if app in ("no", "n", "false", "0") else "Yes", implementation_status=status, test_result=test,
                         effectiveness_pct=eff, last_test_date=when, asset_name=get(rec, "asset_name") or "Not named",
                         control_owner=get(rec, "control_owner") or "Not assigned", evidence_reference=get(rec, "evidence_reference"), **nums))
    if not rows:
        raise ValueError("No usable rows were found. Check that guardrail_id holds codes such as G14.2.")
    df = pd.DataFrame(rows)
    dup = df.duplicated(["organization", "guardrail_id"], keep="last")
    for r in df[dup].itertuples():
        note("", "guardrail_id", f"{r.organization} {r.guardrail_id}", "Listed more than once. The last row was kept.")
    df = df[~dup]
    # If an attack was started, its missing guardrails count as not assessed.
    extra, allfw = [], framework()
    for org, g in df.groupby("organization"):
        have, cats = set(g.guardrail_id), {int(x[1:].split(".")[0]) for x in g.guardrail_id}
        for r in allfw[allfw.category_id.isin(cats) & ~allfw.guardrail_id.isin(have)].itertuples():
            same = g[g.guardrail_id.str.startswith(f"G{r.category_id}.")]
            extra.append(dict(organization=org, guardrail_id=r.guardrail_id, applicable="Yes" if (same.applicable == "Yes").any() else "No",
                              implementation_status="Not Assessed", test_result="Not Tested", effectiveness_pct=None, last_test_date="",
                              likelihood_1to5=same.likelihood_1to5.max(), impact_1to5=same.impact_1to5.max(), asset_name="Not named",
                              control_owner="Not assigned", evidence_reference=""))
            note("", "guardrail_id", f"{org} {r.guardrail_id}", "Missing from the file. Added as Not Assessed, which earns no credit.")
    if extra:
        df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)
    return df.reset_index(drop=True), pd.DataFrame(issues, columns=["file_row", "field", "value_found", "what_was_done"])


def safe_csv(df):
    """Write CSV. Text that a spreadsheet could run as a formula is made harmless."""
    def guard(v):
        return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v
    return df.map(guard).to_csv(index=False).encode("utf-8-sig")


# ---------------------------------------------------------------------------
# PART 4. SCORING
# ---------------------------------------------------------------------------

def score_rows(assess, as_of=None):
    """Work out the credit and the finding for every guardrail."""
    as_of = pd.Timestamp(as_of or date.today())
    df = assess.merge(framework(), on="guardrail_id", how="left")
    eff = pd.to_numeric(df.effectiveness_pct, errors="coerce")
    age = (as_of - pd.to_datetime(df.last_test_date.replace("", None), errors="coerce")).dt.days
    built = df.implementation_status.map(STATUS_CREDIT).astype(float)
    tested = df.test_result.isin(["Passed", "Partially Passed"])
    fallback = df.test_result.map({"Passed": 0.9, "Partially Passed": 0.6}).fillna(0.0).astype(float)
    proof = pd.Series(np.where(df.test_result == "Not Tested", 0.5, np.where(tested, (eff / 100).fillna(fallback), 0.0)), index=df.index)
    stale = tested & (age.isna() | (age > STALE_DAYS))
    proof = proof.where(~stale, proof * STALE_FACTOR)
    df["days_since_test"] = age
    df["stale"] = stale
    df["credit"] = (built * proof).round(4)
    full = df.implementation_status == "Implemented"
    weak = (df.test_result == "Partially Passed") | (eff < 80)
    df["finding"] = np.select(
        [df.applicable == "No", df.implementation_status == "Not Assessed", df.implementation_status.isin(["Not Started", "Planned"]),
         df.implementation_status == "Partially Implemented", df.test_result == "Failed", df.test_result == "Not Tested", stale, weak],
        ["Not applicable", "Not assessed", "Not in place", "Partly in place", "In place, failed the test", "In place, not tested",
         "In place, test too old", "In place, but weak"], "Proven to work")
    df["claimed"], df["proven"] = full, df.finding == "Proven to work"
    return df


def rating_of(score):
    return next(r for r in RATINGS if score >= RATING_LIMITS[r])


def score_categories(rows):
    """One line per organization and attack."""
    use = rows[rows.applicable == "Yes"]
    if use.empty:
        return pd.DataFrame(columns=["organization", "category_id", "category_name", "section", "guardrails", "protection_score", "claimed_pct",
                                     "proven_pct", "likelihood", "impact", "starting_risk", "remaining_risk", "rating"])
    g = use.groupby(["organization", "category_id", "category_name", "section"], as_index=False).agg(
        guardrails=("credit", "size"), protection=("credit", "mean"), claimed_pct=("claimed", "mean"), proven_pct=("proven", "mean"),
        likelihood=("likelihood_1to5", "max"), impact=("impact_1to5", "max"))
    g["starting_risk"] = g.likelihood * g.impact * 4
    g["remaining_risk"] = (g.starting_risk * (1 - MAX_REDUCTION * g.protection)).round(1)
    g["protection_score"] = (g.pop("protection") * 100).round(1)
    g["claimed_pct"], g["proven_pct"] = (g.claimed_pct * 100).round(1), (g.proven_pct * 100).round(1)
    g["rating"] = g.remaining_risk.map(rating_of)
    return g


WHAT_TO_DO = {
    "Not assessed": ("Nobody has recorded whether this is in place.", "Find out if this is in place, then record the answer."),
    "Not in place": ("This protection does not exist yet.", "Set it up."),
    "Partly in place": ("Only part of this protection is set up, so there are gaps.", "Finish setting it up, then test it."),
    "In place, failed the test": ("It exists but did not work when tested.", "Fix the cause, then test again."),
    "In place, not tested": ("People say it is in place but nobody has proved it.", "Test it now."),
    "In place, test too old": ("It passed once, but that test has no date or is more than a year old.", "Test it again."),
    "In place, but weak": ("It works only some of the time.", "Find out why some tests failed, improve it, then test again."),
}


def action_plan(rows, cats):
    """Every gap, with plain words, sorted by how much risk it would remove."""
    gaps = rows[(rows.applicable == "Yes") & (rows.finding != "Proven to work")]
    if gaps.empty:
        return pd.DataFrame(columns=["rank", "organization", "category_id", "category_name", "guardrail_id", "guardrail", "rating", "finding",
                                     "problem", "first_action", "step_1", "step_2", "step_3", "how_to_prove_it", "control_owner", "target_days",
                                     "risk_points_removed", "asset_name", "theme", "theme_title"])
    m = gaps.merge(cats[["organization", "category_id", "guardrails", "starting_risk", "rating"]], on=["organization", "category_id"])
    m["risk_points_removed"] = (m.starting_risk * MAX_REDUCTION * (1 - m.credit) / m.guardrails).round(1)
    m["problem"] = m.finding.map(lambda f: WHAT_TO_DO[f][0])
    m["first_action"] = m.finding.map(lambda f: WHAT_TO_DO[f][1])
    for i in range(3):
        m[f"step_{i + 1}"] = m.theme.map(lambda k, i=i: THEMES[k][6][i])
    m["how_to_prove_it"] = m.theme.map(lambda k: THEMES[k][7])
    m["target_days"] = m.rating.map(RATING_DAYS)
    m = m.sort_values(["risk_points_removed", "category_id", "guardrail_id"], ascending=[False, True, True]).reset_index(drop=True)
    m["rank"] = m.index + 1
    return m[["rank", "organization", "category_id", "category_name", "guardrail_id", "guardrail", "rating", "finding", "problem", "first_action",
              "step_1", "step_2", "step_3", "how_to_prove_it", "control_owner", "target_days", "risk_points_removed", "asset_name", "theme", "theme_title"]]


def totals(rows, cats):
    use = rows[rows.applicable == "Yes"]
    counts = cats.rating.value_counts()
    return dict(protection=float(use.credit.mean() * 100) if len(use) else 0.0, claimed=float(use.claimed.mean() * 100) if len(use) else 0.0,
                proven=float(use.proven.mean() * 100) if len(use) else 0.0, guardrails=len(use), attacks=len(cats),
                **{r: int(counts.get(r, 0)) for r in RATINGS})


# ---------------------------------------------------------------------------
# PART 5. AUTOMATIC CONTROL TESTS
# ---------------------------------------------------------------------------

EVIDENCE_FIELDS = {
    "Accounts": {"account": "The sign in name.", "is_admin": "Yes if it can change the system.",
                 "mfa_type": "The second proof used: Security Key, Passkey, App, SMS or None.", "days_since_login": "Days since it was last used."},
    "Devices": {"device": "The device name.", "device_type": "Computer, Server, Mobile, IoT (smart gadget) or OT (industrial equipment).",
                "edr_installed": "Yes if guard software is installed.", "days_since_patch": "Days since the last update.",
                "vendor_supported": "Yes if the maker still provides updates.", "default_password_changed": "Yes if the factory password was changed.",
                "separate_network": "Yes if it is on its own protected network.", "encrypted": "Yes if its storage is scrambled."},
    "Backups": {"system": "The system that is copied.", "offline_copy": "Yes if one copy is disconnected.",
                "cannot_be_changed": "Yes if the copy cannot be altered or deleted.", "days_since_restore_test": "Days since someone restored it as a test."},
}


def is_yes(s):
    return s.astype(str).str.strip().str.lower().isin(["yes", "y", "true", "1"])


def under(s, limit):
    v = pd.to_numeric(s, errors="coerce")
    return v.between(0, limit)


def has_mfa(d):
    return ~d.mfa_type.astype(str).map(norm).isin(["", "none", "no", "nan"])


# id, evidence file, question, which rows to check, rule each row must pass, guardrails that the answer supports
CHECKS = [
    ("T01", "Accounts", "Does every account use a second proof at sign in?", lambda d: d.index == d.index, has_mfa, ["G20.3", "G34.3"]),
    ("T02", "Accounts", "Do administrators use a proof that cannot be tricked, such as a security key?", lambda d: is_yes(d.is_admin),
     lambda d: d.mfa_type.astype(str).map(norm).isin(["securitykey", "passkey", "fido2", "piv", "cac"]), ["G2.2", "G23.5", "G47.1", "G21.1"]),
    ("T03", "Accounts", "Were all administrator accounts used in the last 90 days?", lambda d: is_yes(d.is_admin),
     lambda d: under(d.days_since_login, 90), ["G45.4", "G14.3"]),
    ("T04", "Devices", "Is guard software on every computer and server?", lambda d: d.device_type.astype(str).map(norm).isin(["computer", "server"]),
     lambda d: is_yes(d.edr_installed), ["G14.2", "G41.2", "G46.4"]),
    ("T05", "Devices", "Were computers, servers and phones updated in the last 30 days?",
     lambda d: d.device_type.astype(str).map(norm).isin(["computer", "server", "mobile"]), lambda d: under(d.days_since_patch, 30), ["G14.4"]),
    ("T06", "Devices", "Does the maker still support every device?", lambda d: d.index == d.index, lambda d: is_yes(d.vendor_supported), ["G41.3"]),
    ("T07", "Devices", "Were factory passwords changed on smart gadgets?", lambda d: d.device_type.astype(str).map(norm) == "iot",
     lambda d: is_yes(d.default_password_changed), ["G49.2"]),
    ("T08", "Devices", "Are smart gadgets on a separate network?", lambda d: d.device_type.astype(str).map(norm) == "iot",
     lambda d: is_yes(d.separate_network), ["G49.4"]),
    ("T09", "Devices", "Is industrial equipment on a separate network?", lambda d: d.device_type.astype(str).map(norm) == "ot",
     lambda d: is_yes(d.separate_network), ["G2.1", "G28.1", "G29.2", "G30.1", "G38.1"]),
    ("T10", "Devices", "Is every phone and tablet encrypted?", lambda d: d.device_type.astype(str).map(norm) == "mobile",
     lambda d: is_yes(d.encrypted), ["G48.2"]),
    ("T11", "Backups", "Does every system have an offline copy that cannot be changed?", lambda d: d.index == d.index,
     lambda d: is_yes(d.offline_copy) & is_yes(d.cannot_be_changed), ["G14.1", "G6.3"]),
    ("T12", "Backups", "Was every backup restored as a test in the last 90 days?", lambda d: d.index == d.index,
     lambda d: under(d.days_since_restore_test, 90), ["G15.5"]),
]


def run_checks(evidence):
    out, failing = [], {}
    for cid, kind, question, scope, rule, gids in CHECKS:
        d = evidence.get(kind)
        if d is None:
            continue
        part = d[np.asarray(scope(d), dtype=bool)]
        if part.empty:
            out.append(dict(test_id=cid, evidence_file=kind, question=question, checked=0, passed=0, pass_rate=None, result="Nothing to check", guardrails=", ".join(gids)))
            continue
        ok = np.asarray(rule(part), dtype=bool)
        rate = 100 * ok.mean()
        out.append(dict(test_id=cid, evidence_file=kind, question=question, checked=len(part), passed=int(ok.sum()), pass_rate=round(float(rate), 1),
                        result="Passed" if rate >= 95 else "Partially Passed" if rate >= 60 else "Failed", guardrails=", ".join(gids)))
        failing[cid] = part[~ok]
    return pd.DataFrame(out), failing


# ---------------------------------------------------------------------------
# PART 6. AI REVIEW OF SECURITY EVENTS
# ---------------------------------------------------------------------------

def clean_events(raw):
    cols = {norm(c): c for c in raw.columns}
    missing = [f for f, v in EVENT_FIELDS.items() if v[0] == "Yes" and norm(f) not in cols]
    if missing:
        raise ValueError("These columns are missing: " + ", ".join(missing))
    df = pd.DataFrame({f: raw[cols[norm(f)]] if norm(f) in cols else "" for f in EVENT_FIELDS})
    df["timestamp"] = pd.to_datetime(df.timestamp, errors="coerce", utc=True, format="mixed").dt.tz_localize(None)
    bad = int(df.timestamp.isna().sum())
    df = df[df.timestamp.notna()]
    if df.empty:
        raise ValueError("No row has a readable timestamp.")
    for f in ("severity_1to10", "failed_logins", "data_mb_out"):
        df[f] = pd.to_numeric(df[f], errors="coerce").fillna(0).clip(lower=0)
    return df.sort_values("timestamp").reset_index(drop=True), bad


@st.cache_data(show_spinner=False)
def unusual_events(events, top):
    """Isolation Forest: events that are easy to separate from the rest are unusual."""
    from sklearn.ensemble import IsolationForest
    X = pd.DataFrame({"serious rating": events.severity_1to10, "number of failed sign ins": np.log1p(events.failed_logins),
                      "amount of data sent out": np.log1p(events.data_mb_out),
                      "time of day": (events.timestamp.dt.hour - 13).abs()}).astype(float)
    model = IsolationForest(n_estimators=200, random_state=0).fit(X)
    raw = -model.score_samples(X)
    spread = (X - X.median()) / (X.std().replace(0, 1))
    out = events.copy()
    out["unusual_score"] = (100 * (raw - raw.min()) / max(raw.max() - raw.min(), 1e-9)).round(0).astype(int)
    out["main_reason"] = ["Unusual " + str(c) for c in spread.abs().idxmax(axis=1)]
    return out.sort_values("unusual_score", ascending=False).head(top).reset_index(drop=True)


def linked_events(events, hours=24, min_env=3, min_sev=6):
    """Same account, several environments, short time. This may be one coordinated attack."""
    out = []
    e = events[(events.severity_1to10 >= min_sev) & (events.user_name.astype(str) != "")]
    for user, g in e.groupby("user_name"):
        g = g.sort_values("timestamp")
        t, env = g.timestamp.tolist(), g.source_environment.tolist()
        best, lo = None, 0
        for hi in range(len(g)):
            while t[hi] - t[lo] > timedelta(hours=hours):
                lo += 1
            kinds = sorted(set(env[lo:hi + 1]))
            if len(kinds) >= min_env and (best is None or len(kinds) >= best[0]):
                best = (len(kinds), lo, hi, kinds)
        if best:
            _, a, b, kinds = best
            part = g.iloc[a:b + 1]
            out.append(dict(user_name=user, first_seen=t[a], last_seen=t[b], environments=", ".join(kinds), events=len(part),
                            story=" then ".join(part.event_type.astype(str).head(8)),
                            what_to_do="Call the account owner on a known number. If they did not do this, disable the account, isolate the systems and start the incident plan."))
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# PART 7. CHARTS AND CONCEPT DIAGRAMS
# ---------------------------------------------------------------------------

GRID = "rgba(128,128,128,0.22)"
C1, C2 = "#257de0", "#f47230"


def style(fig, height, x_title="", legend=False):
    fig.update_layout(height=height, margin=dict(l=8, r=28, t=36 if legend else 12, b=44), bargap=0.35, showlegend=legend,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(size=13),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None))
    fig.update_xaxes(title=x_title, gridcolor=GRID, zeroline=False, fixedrange=True)
    fig.update_yaxes(title=None, showgrid=False, fixedrange=True, automargin=True)
    return fig


def show(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def bar_h(labels, values, colors, x_title, hover, x_max=100, height=None):
    labels = [textwrap.shorten(str(x), 46, placeholder="...") for x in labels]
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker=dict(color=colors, cornerradius=4), text=[f"{v:.0f}" for v in values],
                           textposition="outside", cliponaxis=False, hovertext=hover, hoverinfo="text"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[0, x_max])
    return style(fig, height or 70 + 30 * len(labels), x_title)


def chart_rating_counts(t):
    return bar_h(RATINGS, [t[r] for r in RATINGS], [RATING_COLORS[r] for r in RATINGS], "Number of attack categories",
                 [f"{r}: {t[r]} attack categories" for r in RATINGS], max(max(t[r] for r in RATINGS) * 1.15, 1), 220)


def chart_top_risks(cats, n=12):
    d = cats.sort_values("remaining_risk", ascending=False).head(n)
    hover = [f"{r.category_name}<br>{r.rating}<br>Before protection {r.starting_risk:.0f}<br>Remaining {r.remaining_risk:.0f}" for r in d.itertuples()]
    return bar_h([textwrap.shorten(f"{r.category_id}. {r.category_name}", 34, placeholder="...") + f" ({r.rating})" for r in d.itertuples()], d.remaining_risk.tolist(),
                 [RATING_COLORS[r] for r in d.rating], "Remaining risk, 0 to 100. Lower is better.", hover)


def claimed_proven_by_section(rows):
    use = rows[rows.applicable == "Yes"]
    g = use.groupby("section")[["claimed", "proven"]].mean().mul(100)
    return g.reindex([s for s in SECTIONS.values() if s in g.index])


def chart_claimed_proven(rows):
    g = claimed_proven_by_section(rows)
    fig = go.Figure()
    for col, color, name in (("claimed", C1, "Claimed to be in place"), ("proven", C2, "Proven to work")):
        fig.add_bar(y=["<br>".join(textwrap.wrap(s, 30)) for s in g.index], x=g[col], name=name, orientation="h", marker=dict(color=color, cornerradius=4),
                    text=[f"{v:.0f}" for v in g[col]], textposition="outside", cliponaxis=False, hovertemplate="%{y}<br>" + name + ": %{x:.0f} percent<extra></extra>")
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[0, 100])
    fig = style(fig, 90 + 74 * len(g), "Percent of guardrails", legend=True)
    return fig.update_layout(bargroupgap=0.08)


def principle_scores(rows):
    g = rows[rows.applicable == "Yes"].groupby("principle").credit.mean().mul(100)
    return g.reindex([p for p in PRINCIPLES if p in g.index])


def chart_simple(series, x_title):
    return bar_h(series.index, series.tolist(), C1, x_title, [f"{k}: {v:.0f} of 100" for k, v in series.items()])


def chart_risk_grid(cats):
    grid = np.zeros((5, 5), int)
    names = [["" for _ in range(5)] for _ in range(5)]
    for r in cats.itertuples():
        a, b = int(round(r.impact)) - 1, int(round(r.likelihood)) - 1
        grid[a][b] += 1
        if names[a][b].count("<br>") < 8:
            names[a][b] += "<br>" + str(r.category_name)
    fig = go.Figure(go.Heatmap(z=grid, x=[1, 2, 3, 4, 5], y=[1, 2, 3, 4, 5], text=np.where(grid > 0, grid.astype(str), ""), texttemplate="%{text}",
                               customdata=names, hovertemplate="Likelihood %{x}, impact %{y}<br>%{z} attacks%{customdata}<extra></extra>",
                               colorscale=[[0, "rgba(128,128,128,0.10)"], [0.01, "#b6d5f8"], [1, "#1757ac"]], showscale=False, xgap=3, ygap=3))
    fig = style(fig, 340, "Likelihood: 1 is rare, 5 is expected")
    return fig.update_yaxes(title="Impact: 5 is a disaster", dtick=1).update_xaxes(dtick=1, showgrid=False)


def dot(body, direction="TB"):
    return ('digraph G { graph [bgcolor="transparent", rankdir=' + direction + ', nodesep=0.25, ranksep=0.35]; '
            'node [shape=box, style="rounded,filled", fillcolor="#dcebfd", color="#1f5fd6", fontcolor="#12233d", fontname="Helvetica", fontsize=12, margin="0.18,0.10"]; '
            'edge [color="#7a8699", fontcolor="#7a8699", fontname="Helvetica", fontsize=10]; ' + body + " }")


DIAGRAM_CYCLE = dot('Prevent [label="1 Prevent\\nLock the doors"]; Detect [label="2 Detect\\nInstall the alarm"]; Contain [label="3 Contain\\nClose the fire doors"];'
                    'Respond [label="4 Respond\\nFollow the plan"]; Recover [label="5 Recover\\nRebuild from safe copy"]; Verify [label="6 Verify\\nTest it all again", fillcolor="#fde3d3", color="#c8501a"];'
                    'Prevent -> Detect -> Contain -> Respond -> Recover -> Verify; Verify -> Prevent [label="learn and improve", constraint=false];')
DIAGRAM_ARCH = dot('T [label="AI-POWERED THREAT DETECTION\\nIdentify suspicious activities and emerging threats", width=7];'
                   'Z [label="Zero Trust\\nIdentity and access"]; S [label="SIEM and SOAR\\nMonitoring and response"]; G [label="Graph Database\\nThreat relationships"];'
                   'A [label="API Security\\nApplication protection"]; D [label="Data Protection\\nEncryption and DLP"]; I [label="AI Guardrails\\nAgent and model controls"];'
                   'C [label="CONTINUOUS SECURITY ASSESSMENT\\nPrevent, Detect, Contain, Respond, Recover, Verify", width=7, fillcolor="#fde3d3", color="#c8501a"];'
                   'T -> {Z S G}; Z -> A; S -> D; G -> I; {A D I} -> C;')
DIAGRAM_FLOW = dot('A [label="1 Your data\\nor sample data"]; B [label="2 Check\\nfor mistakes"]; C [label="3 Score\\neach guardrail"]; D [label="4 Work out\\nremaining risk"];'
                   'E [label="5 Rank\\nwhat to fix"]; F [label="6 Test the\\nreal control", fillcolor="#fde3d3", color="#c8501a"]; G [label="7 Report"]; A -> B -> C -> D -> E -> F -> G; F -> C [label="test results update the score"];')


# ---------------------------------------------------------------------------
# PART 8. REPORTS: PDF, WORD, TEXT, CSV
# ---------------------------------------------------------------------------

def static_charts(rows, cats):
    """Draw the report pictures. Returns a list of (title, explanation, png bytes)."""
    from matplotlib.figure import Figure
    from matplotlib.patches import FancyBboxPatch
    out = []

    def finish(fig, title, text):
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=170, bbox_inches="tight", facecolor="white")
        out.append((title, text, buf.getvalue()))

    def tidy(ax, label, top=100):
        ax.set_xlim(0, top)
        ax.invert_yaxis()
        ax.set_xlabel(label)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", color="#e3e3e3")
        ax.set_axisbelow(True)

    fig = Figure(figsize=(8, 2.1))
    ax = fig.subplots()
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 2.2)
    ax.axis("off")
    for i, (p, (_, like)) in enumerate(PRINCIPLES.items()):
        ax.add_patch(FancyBboxPatch((i * 2 + 0.1, 0.5), 1.6, 1.2, boxstyle="round,pad=0.05", fc="#fde3d3" if p == "Verify" else "#dcebfd", ec="#1f5fd6"))
        ax.text(i * 2 + 0.9, 1.4, p, ha="center", va="center", fontsize=10, weight="bold")
        ax.text(i * 2 + 0.9, 0.9, textwrap.fill(like, 16), ha="center", va="center", fontsize=6.5)
        if i < 5:
            ax.annotate("", (i * 2 + 2.05, 1.1), (i * 2 + 1.75, 1.1), arrowprops=dict(arrowstyle="->", color="#555555"))
    finish(fig, "Concept diagram: the six jobs of a guardrail", "Every guardrail does one of these six jobs. After Verify, the cycle starts again.")

    d = cats.sort_values("remaining_risk", ascending=False).head(12)
    fig = Figure(figsize=(8, 4.4))
    ax = fig.subplots()
    lab = [textwrap.shorten(f"{r.category_id}. {r.category_name}", 48, placeholder="...") + f" ({r.rating})" for r in d.itertuples()]
    bars = ax.barh(lab, d.remaining_risk, color=[RATING_COLORS[r] for r in d.rating], height=0.6)
    ax.bar_label(bars, fmt="%.0f", padding=3)
    tidy(ax, "Remaining risk, 0 to 100. Lower is better.")
    finish(fig, "Chart: the attacks with the most remaining risk", "Longer bars need attention first. The rating is written beside each name.")

    g = claimed_proven_by_section(rows)
    fig = Figure(figsize=(8, 3.8))
    ax = fig.subplots()
    y = np.arange(len(g))
    for off, col, color, name in ((-0.2, "claimed", C1, "Claimed to be in place"), (0.2, "proven", C2, "Proven to work")):
        ax.bar_label(ax.barh(y + off, g[col], height=0.36, color=color, label=name), fmt="%.0f", padding=3)
    ax.set_yticks(y, [textwrap.fill(s, 34) for s in g.index])
    tidy(ax, "Percent of guardrails")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.4, 1.0), ncol=2)
    finish(fig, "Chart: claimed compared with proven", "The gap between the two bars is protection that people believe in but nobody has proved.")

    p = principle_scores(rows)
    fig = Figure(figsize=(8, 2.8))
    ax = fig.subplots()
    ax.bar_label(ax.barh(list(p.index), p.values, color=C1, height=0.55), fmt="%.0f", padding=3)
    tidy(ax, "Protection score, 0 to 100. Higher is better.")
    finish(fig, "Chart: protection score for each of the six jobs", "Short bars show which kind of protection is weakest.")
    return out


def headline(org, t, plan):
    worst = f"{t['Critical']} attack categories are rated Critical and {t['High']} are rated High."
    gap = t["claimed"] - t["proven"]
    first = f" The best first action is {plan.iloc[0].guardrail_id}: {plan.iloc[0].guardrail}" if len(plan) else ""
    return (f"{org} earns {t['protection']:.0f} of 100 for protection across {t['attacks']} attack categories. {worst} "
            f"People claim that {t['claimed']:.0f} percent of guardrails are in place, but only {t['proven']:.0f} percent are proven to work. "
            f"That leaves {gap:.0f} percent claimed without good proof.{first}")


def report_blocks(org, rows, cats, plan, source, n_actions=15, appendix=True):
    """Build the report once, as simple blocks. Each file format then draws the same blocks."""
    t = totals(rows, cats)
    b = [("title", TITLE), ("byline", BYLINE),
         ("p", f"Organization: {org}. Report date: {date.today().isoformat()}. Data source: {source}."),
         ("p", DISCLAIMER),
         ("h", "1. Summary in plain words"), ("p", headline(org, t, plan)),
         ("table", ["Measure", "Result", "What it means"],
          [["Protection score", f"{t['protection']:.0f} of 100", "Average credit of all guardrails. Higher is better."],
           ["Claimed in place", f"{t['claimed']:.0f} percent", "What people say is done."],
           ["Proven to work", f"{t['proven']:.0f} percent", "In place and passed a recent test."],
           ["Critical attacks", str(t["Critical"]), "Remaining risk of 60 or more. Start within 30 days."],
           ["High attacks", str(t["High"]), "Remaining risk from 35 to below 60. Fix within 90 days."],
           ["Medium attacks", str(t["Medium"]), "Remaining risk from 15 to below 35. Fix within 180 days."],
           ["Low attacks", str(t["Low"]), "Remaining risk below 15. Review every year."]], [2, 1.5, 5]),
         ("h", "2. How the score works"),
         ("p", "Step 1. Each guardrail earns credit: how much is built, times how well it was proven. A guardrail that was never tested earns half credit. A failed test earns none."),
         ("p", "Step 2. Starting risk is likelihood times impact times 4, so it runs from 4 to 100."),
         ("p", "Step 3. Remaining risk is starting risk times (1 minus 0.90 times the average credit). Even perfect protection removes at most 90 percent, because no defense is perfect."),
         ("h", "3. Pictures")]
    for title, text, png in static_charts(rows, cats):
        b += [("image", title, text, png)]
    b += [("h", f"4. The {min(n_actions, len(plan))} most useful actions")]
    for r in plan.head(n_actions).itertuples():
        b += [("h2", f"Action {r.rank}. {r.guardrail_id} {r.guardrail}"),
              ("p", f"Attack: {r.category_id}. {r.category_name}. Rating: {r.rating}. Situation: {r.finding}."),
              ("p", f"Why it matters: {THEMES[r.theme][5]}"),
              ("p", f"What to do: {r.first_action} First: {r.step_1} Second: {r.step_2} Third: {r.step_3}"),
              ("p", f"How to prove it: {r.how_to_prove_it}"),
              ("p", f"Owner: {r.control_owner}. Target: {r.target_days} days. Risk points removed: {r.risk_points_removed}.")]
    if plan.empty:
        b += [("p", "No gaps were found in the data supplied.")]
    b += [("h", "5. Results for every attack category"),
          ("table", ["No", "Attack", "Start", "Remaining", "Rating", "Claimed", "Proven"],
           [[str(r.category_id), r.category_name, f"{r.starting_risk:.0f}", f"{r.remaining_risk:.0f}", r.rating, f"{r.claimed_pct:.0f}", f"{r.proven_pct:.0f}"]
            for r in cats.sort_values("category_id").itertuples()], [0.6, 4.4, 0.8, 1.2, 1, 1, 1])]
    left = sorted(set(ATTACK_BY_ID) - set(cats.category_id))
    if left:
        b += [("p", "Not scored, because they were marked not applicable or had no data: " + "; ".join(f"{i}. {ATTACK_BY_ID[i][1]}" for i in left) + ".")]
    b += [("h", "6. What each data field means"),
          ("table", ["Field", "Plain meaning", "Example", "Why it matters"], [[k, v[2], v[3], v[4]] for k, v in FIELDS.items()], [2, 3.3, 1.9, 3.3]),
          ("table", ["Calculated field", "Plain meaning"], [[k, v] for k, v in CALC_FIELDS.items()], [2.6, 7]),
          ("h", "7. Standards behind the framework"),
          ("table", ["Standard", "What it is", "How it is used here"], [list(s) for s in STANDARDS], [2.6, 3.8, 3.4])]
    if appendix:
        b += [("h", "Appendix. Every guardrail"),
              ("table", ["Code", "Guardrail", "Finding", "Credit", "NIST SP 800-53"],
               [[r.guardrail_id, r.guardrail, r.finding, f"{r.credit:.2f}" if r.applicable == "Yes" else "n/a", r.nist_controls] for r in rows.itertuples()], [0.8, 4.4, 2, 0.8, 1.8])]
    return b


def make_pdf(blocks, footer):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import CondPageBreak, Image, KeepTogether, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
    base = getSampleStyleSheet()["BodyText"]
    blue = colors.HexColor(BLUE)
    S = {"title": ParagraphStyle("t", base, fontName="Helvetica-Bold", fontSize=23, leading=28, textColor=blue, spaceAfter=6),
         "byline": ParagraphStyle("b", base, fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=blue, spaceAfter=12),
         "h": ParagraphStyle("h", base, fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=blue, spaceBefore=14, spaceAfter=6, keepWithNext=1),
         "h2": ParagraphStyle("h2", base, fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=10, spaceAfter=2, keepWithNext=1),
         "p": ParagraphStyle("p", base, fontSize=10.5, leading=14, spaceAfter=4),
         "c": ParagraphStyle("c", base, fontSize=9, leading=11.5, spaceBefore=0, spaceAfter=0),
         "ch": ParagraphStyle("ch", base, fontName="Helvetica-Bold", fontSize=9, leading=11.5, textColor=colors.white, spaceBefore=0, spaceAfter=0)}
    P = lambda text, s: Paragraph(html.escape(str(text)), S[s])
    width, story = 7.1 * inch, []
    for i, x in enumerate(blocks):
        if x[0] == "h" and i + 1 < len(blocks) and blocks[i + 1][0] == "image":
            story.append(CondPageBreak(4 * inch))
        if x[0] == "table":
            total = sum(x[3])
            tab = LongTable([[P(c, "ch") for c in x[1]]] + [[P(c, "c") for c in r] for r in x[2]], colWidths=[width * w / total for w in x[3]], repeatRows=1)
            tab.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), blue), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor("#c9d3e3")),
                                     ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f8fe")]), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
            story += [tab, Spacer(1, 10)]
        elif x[0] == "image":
            im = Image(io.BytesIO(x[3]))
            k = width / im.imageWidth
            im.drawWidth, im.drawHeight = width, im.imageHeight * k
            story.append(KeepTogether([P(x[1], "h2"), P(x[2], "p"), im, Spacer(1, 8)]))
        else:
            story.append(P(x[1], x[0]))

    def foot(c, d):
        c.saveState()
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(0.7 * inch, 0.45 * inch, footer)
        c.drawRightString(7.8 * inch, 0.45 * inch, f"Page {d.page}")
        c.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.7 * inch, rightMargin=0.7 * inch, topMargin=0.7 * inch, bottomMargin=0.8 * inch,
                      title=TITLE, author="Randy Singh, Kalsnet (KNet) Consulting").build(story, onFirstPage=foot, onLaterPages=foot)
    return buf.getvalue()


def make_word(blocks, footer):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(0.8)
    sec.top_margin = sec.bottom_margin = Inches(0.8)
    blue = RGBColor(0x1F, 0x5F, 0xD6)
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(11)
    doc.styles["Normal"].paragraph_format.space_after = Pt(5)
    for name, size, col in (("Title", 26, blue), ("Heading 1", 16, blue), ("Heading 2", 12, RGBColor(0x22, 0x22, 0x22)), ("Subtitle", 17, blue)):
        s = doc.styles[name]
        s.font.size, s.font.bold, s.font.italic, s.font.color.rgb, s.font.name = Pt(size), True, False, col, "Calibri"
        fonts = s.element.get_or_add_rPr().get_or_add_rFonts()
        for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn("w:" + a), None)
    sec.footer.paragraphs[0].text = footer
    clean = lambda v: "".join(ch for ch in str(v) if ch in "\n\t" or ord(ch) >= 32)

    def shade(cell, color):
        el = OxmlElement("w:shd")
        el.set(qn("w:val"), "clear")
        el.set(qn("w:fill"), color)
        cell._tc.get_or_add_tcPr().append(el)

    def put(cell, text, bold=False, color=None):
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        run = p.add_run(clean(text))
        run.font.size, run.bold = Pt(9.5), bold
        if color:
            run.font.color.rgb = color

    for x in blocks:
        if x[0] == "table":
            tab = doc.add_table(rows=1, cols=len(x[1]))
            tab.style, tab.autofit = "Table Grid", False
            widths = [Inches(6.9 * w / sum(x[3])) for w in x[3]]
            for c, text in zip(tab.rows[0].cells, x[1]):
                put(c, text, True, RGBColor(255, 255, 255))
                shade(c, "1F5FD6")
            head = OxmlElement("w:tblHeader")
            head.set(qn("w:val"), "true")
            tab.rows[0]._tr.get_or_add_trPr().append(head)
            for r in x[2]:
                for c, text in zip(tab.add_row().cells, r):
                    put(c, text)
            for col, w in zip(tab.columns, widths):
                col.width = w
                for c in col.cells:
                    c.width = w
            doc.add_paragraph()
        elif x[0] == "image":
            doc.add_heading(x[1], 2)
            doc.add_paragraph(x[2]).paragraph_format.keep_with_next = True
            doc.add_picture(io.BytesIO(x[3]), width=Inches(6.7))
        else:
            doc.add_paragraph(clean(x[1]), style={"title": "Title", "byline": "Subtitle", "h": "Heading 1", "h2": "Heading 2", "p": "Normal"}[x[0]])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_text(blocks, footer):
    out = []
    for x in blocks:
        if x[0] in ("title", "byline"):
            out += [x[1].upper() if x[0] == "title" else x[1]] + ([""] if x[0] == "byline" else [])
        elif x[0] == "h":
            out += ["", x[1].upper(), "-" * len(x[1])]
        elif x[0] == "h2":
            out += [""] + textwrap.wrap(x[1], 96)
        elif x[0] == "p":
            out += textwrap.wrap(str(x[1]), 96) + [""]
        elif x[0] == "image":
            out += ["", x[1], *textwrap.wrap(x[2] + " See the PDF or Word report for the picture.", 96)]
        else:
            for r in x[2]:
                line = f"{x[1][0]}: {r[0]}. " + " ".join(f"{h}: {str(v).rstrip('.')}." for h, v in zip(x[1][1:], r[1:]))
                out += textwrap.wrap(line, 96, subsequent_indent="    ")
            out.append("")
    return ("\n".join(out) + "\n" + footer + "\n").encode("utf-8")


RESULT_COLS = ["organization", "category_id", "category_name", "guardrail_id", "guardrail", "principle", "theme_title", "applicable", "implementation_status",
               "test_result", "effectiveness_pct", "last_test_date", "likelihood_1to5", "impact_1to5", "asset_name", "control_owner", "evidence_reference",
               "finding", "credit", "nist_controls"]


def results_table(rows, cats, source):
    d = rows[RESULT_COLS].merge(cats[["organization", "category_id", "starting_risk", "remaining_risk", "rating"]], on=["organization", "category_id"], how="left")
    d["data_source"], d["report_date"] = source, date.today().isoformat()
    return d


# ---------------------------------------------------------------------------
# PART 9. SCREENS
# ---------------------------------------------------------------------------

PAGES = ["1 Start here", "2 Load data", "3 Executive dashboard", "4 Attack and guardrail detail", "5 Gaps and action plan", "6 Test the controls",
         "7 Threat relationship graph", "8 Security events and AI review", "9 Zero Trust and standards", "10 Data fields explained",
         "11 Reports and downloads", "12 Mock GUI"]
SYN = "Synthetic sample data (made up)"


def start_state():
    s = st.session_state
    if "assess" not in s:
        s.assess, s.source = synthetic_assessment(), SYN
        s.events, s.event_source = synthetic_events(), SYN
        s.evidence, s.evidence_source = synthetic_evidence(), {k: SYN for k in EVIDENCE_FIELDS}
        s.cat, s.page = 14, PAGES[0]


def set_assessment(df, source):
    st.session_state.assess, st.session_state.source = df, source
    for k in ("reports", "edit_grid"):
        st.session_state.pop(k, None)


def table(df, key=None, **kw):
    st.dataframe(df, width="stretch", hide_index=True, key=key, **kw)


def words(df):
    """A table for reading. Long text wraps so that nothing is cut off."""
    st.table(df.astype(str).set_index(df.columns[0]))


def header():
    st.markdown(f"<h1 style='color:{BLUE};font-weight:800;font-size:clamp(1.9rem,4vw,2.75rem);line-height:1.15;padding:0 0 .2rem 0'>{TITLE}</h1>"
                f"<h2 style='color:{BLUE};font-weight:800;font-size:clamp(1.4rem,3vw,2.05rem);line-height:1.2;padding:0 0 .6rem 0'>{BYLINE}</h2>", unsafe_allow_html=True)


def pick_cat(key, jump=True):
    if st.session_state[key] is not None:
        st.session_state.cat = st.session_state[key]
        if jump:
            st.session_state.page = PAGES[3]


def sidebar():
    s = st.session_state
    with st.sidebar:
        st.radio("Screens", PAGES, key="page")
        orgs = sorted(s.assess.organization.unique())
        if s.get("org") not in orgs:
            s.org = orgs[0]
        st.selectbox("Organization", orgs, key="org")
        st.markdown("**The 60 attack categories**")
        find = st.text_input("Search the list", placeholder="Example: water", key="find")
        ids = [a[0] for a in ATTACKS if find.lower() in f"{a[0]} {a[1]}".lower()]
        with st.container(height=420):
            if ids:
                s.cat_list = s.cat if s.cat in ids else None
                st.radio("Choose an attack", ids, key="cat_list", format_func=lambda i: f"{i}. {ATTACK_BY_ID[i][1]}", on_change=pick_cat, args=("cat_list",),
                         label_visibility="collapsed")
            else:
                st.write("Nothing matches. Try a shorter word.")


def page_start(rows, cats, plan, t):
    st.header("Start here")
    st.write("This tool answers one question: **are we really protected, or do we only think we are?** It covers 60 kinds of cyberattack and 288 safety measures, called guardrails.")
    st.write("A guardrail is a safety measure that makes an attack less likely, limits the damage, or helps you get back to normal. Think of the rail on a mountain road.")
    a, b = st.columns([1, 1.4], gap="large")
    with a:
        st.subheader("The six jobs of a guardrail")
        st.graphviz_chart(DIAGRAM_CYCLE)
    with b:
        st.subheader("What each job means")
        words(pd.DataFrame([dict(Job=k, Meaning=v[0], Like=v[1]) for k, v in PRINCIPLES.items()]))
        st.subheader("How to use this tool")
        st.markdown("1. Look around with the sample data. It is made up, so you cannot break anything.\n2. Open **Load data** and download the blank form.\n"
                    "3. Fill in the form and upload it.\n4. Open **Gaps and action plan** to see what to fix first.\n5. Open **Test the controls** to prove that protection works.\n"
                    "6. Open **Reports and downloads** to save PDF, Word, Text or CSV files.")
    st.subheader("How the information flows")
    st.graphviz_chart(DIAGRAM_FLOW.replace("rankdir=TB", "rankdir=LR"))
    st.subheader("The common guardrail architecture")
    st.write("All 60 attacks share these building blocks. Kalsnet calls this the National Cyber Defense Guardrail Architecture.")
    st.graphviz_chart(DIAGRAM_ARCH)
    words(pd.DataFrame([("AI-powered threat detection", "Software that spots strange behavior faster than a person can."), ("Zero Trust", "Nobody is trusted automatically. Everyone proves who they are every time."),
                        ("SIEM and SOAR", "SIEM collects alerts in one place. SOAR starts the planned response."), ("Graph Database", "A map that shows how threats, systems and weak spots connect."),
                        ("API Security", "Guards the doors that programs use to talk to each other."), ("Data Protection", "Scrambles data and stops it from leaking."),
                        ("AI Guardrails", "Limits what an AI helper may do without a person."), ("Continuous security assessment", "Keeps checking that everything above really works.")],
                       columns=["Building block", "In plain words"]))
    st.subheader("Try the score yourself")
    st.write("Change the answers for one pretend guardrail and watch the risk move. This does not change your data.")
    c = st.columns(5)
    status = c[0].selectbox("Is it set up?", STATUS_VALUES, index=3)
    test = c[1].selectbox("Was it tested?", TEST_VALUES, index=0)
    eff = c[2].number_input("Effectiveness", 0, 100, 90, help="Out of 100 tries, how many times did it work? Used only if it passed or partly passed.")
    lik = c[3].slider("Likelihood", 1, 5, 4)
    imp = c[4].slider("Impact", 1, 5, 5)
    proof = 0.5 if test == "Not Tested" else 0.0 if test == "Failed" else eff / 100
    credit = STATUS_CREDIT[status] * proof
    start = lik * imp * 4
    rest = start * (1 - MAX_REDUCTION * credit)
    st.markdown(f"1. Credit: {STATUS_CREDIT[status]:.1f} for being set up, times {proof:.2f} for proof, equals **{credit:.2f}**.\n"
                f"2. Starting risk: {lik} times {imp} times 4 equals **{start}**.\n"
                f"3. Remaining risk: {start} times (1 minus 0.90 times {credit:.2f}) equals **{rest:.0f}**, which is rated **{rating_of(rest)}**.")
    if test == "Not Tested" and status == "Implemented":
        st.info("Now change the test from Not Tested to Passed. The safety measure is the same, but the risk drops because you have proof.")


def page_load():
    s = st.session_state
    st.header("Load data")
    st.write(f"Now using: **{s.source}**, {len(s.assess)} rows, {s.assess.organization.nunique()} organization(s).")
    st.subheader("Step 1. Get the blank form")
    st.write("It lists all 288 guardrails. You only have to fill in two columns: implementation_status and test_result. The rest is optional but improves the score.")
    fw = framework()
    blank = pd.DataFrame({f: "" for f in FIELDS}, index=fw.index)
    blank["guardrail_id"], blank["organization"], blank["applicable"] = fw.guardrail_id, "My Organization", "Yes"
    blank["likelihood_1to5"], blank["impact_1to5"] = fw.base_likelihood, fw.base_impact
    blank.insert(1, "category_name", fw.category_name)
    blank.insert(3, "guardrail", fw.guardrail)
    a, b = st.columns(2)
    a.download_button("Download blank form (CSV)", safe_csv(blank), "guardrail_blank_form.csv", "text/csv", width="stretch")
    b.download_button("Download filled sample (CSV)", safe_csv(synthetic_assessment()), "guardrail_sample_data.csv", "text/csv", width="stretch")
    st.caption("The likelihood and impact numbers in the form are illustrative starting values. Replace them with your own judgment.")
    st.subheader("Step 2. Upload your real data")
    st.write("You can also upload the CSV results saved from this tool to continue where you stopped. Do not upload classified or controlled information unless this computer is approved for it.")
    up = st.file_uploader("Choose a CSV or Excel file", type=["csv", "xlsx"], key="up_assess")
    if up:
        try:
            raw = read_table(up)
        except Exception as e:
            st.error(f"The file could not be read. {e}")
            return
        st.write(f"Found {len(raw)} rows and {len(raw.columns)} columns. First rows:")
        table(raw.head(5))
        st.write("**Match your columns.** The tool has guessed. Correct any that are wrong.")
        mapping, cols = {}, st.columns(3)
        for i, (f, v) in enumerate(FIELDS.items()):
            g = guess_column(f, raw.columns)
            opts = ["(not in my file)"] + list(raw.columns)
            ans = cols[i % 3].selectbox(f + (" (required)" if v[0] == "Yes" else ""), opts, index=opts.index(g) if g else 0, help=v[2], key=f"map_{f}_{up.file_id}")
            mapping[f] = None if ans == opts[0] else ans
        lacking = [f for f, v in FIELDS.items() if v[0] == "Yes" and not mapping[f]]
        if lacking:
            st.warning("Please match these required columns: " + ", ".join(lacking))
        elif st.button("Check and load this file", type="primary"):
            try:
                df, issues = clean_assessment(raw, mapping)
                made_up = "data_source" in raw and raw.data_source.str.contains("made up").any()
                set_assessment(df, f"Uploaded file {up.name}" + (" (contains made up sample data)" if made_up else ""))
                s.load_note = (up.name, len(df), issues)
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    if s.get("load_note"):
        name, n, issues = s.load_note
        st.success(f"Loaded {name}. {n} guardrail rows are ready.")
        if len(issues):
            st.warning(f"{len(issues)} item(s) need your attention. Nothing was changed without being listed here.")
            table(issues)
            st.download_button("Download the list of problems (CSV)", safe_csv(issues), "upload_problems.csv", "text/csv")
    st.subheader("Step 3. Go back to the sample data if you wish")
    if s.source != SYN and st.button("Use the sample data again"):
        s.pop("load_note", None)
        set_assessment(synthetic_assessment(), SYN)
        st.rerun()
    elif s.source == SYN:
        st.write("You are already using the sample data.")
    with st.expander("See the data now in use"):
        table(s.assess)


def page_dash(rows, cats, plan, t, org):
    st.header("Executive dashboard")
    st.write(headline(org, t, plan))
    c = st.columns(5)
    c[0].metric("Protection score", f"{t['protection']:.0f} of 100", help="Average credit of all guardrails. Higher is better.")
    c[1].metric("Claimed in place", f"{t['claimed']:.0f} percent", help="What people say is done.")
    c[2].metric("Proven to work", f"{t['proven']:.0f} percent", help="In place and passed a recent test.")
    c[3].metric("Critical attacks", t["Critical"], help="Remaining risk of 60 or more.")
    c[4].metric("High attacks", t["High"], help="Remaining risk from 35 to below 60.")
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("Claimed compared with proven")
        st.caption("The gap between the bars is protection that people believe in but nobody has proved.")
        show(chart_claimed_proven(rows), "d1")
    with b:
        st.subheader("Attacks with the most remaining risk")
        st.caption("Start at the top. The rating is written after each name.")
        show(chart_top_risks(cats), "d2")
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("How many attacks have each rating")
        st.caption("Critical means act within 30 days. Low means review once a year.")
        show(chart_rating_counts(t), "d3")
        st.subheader("Score for each of the six jobs")
        st.caption("Short bars show which kind of protection is weakest.")
        show(chart_simple(principle_scores(rows), "Protection score, 0 to 100"), "d4")
    with b:
        st.subheader("Likelihood and impact before protection")
        st.caption("Each box shows how many attacks sit there. The top right corner holds attacks that are both likely and very harmful.")
        show(chart_risk_grid(cats), "d5")
    everyone = score_categories(score_rows(st.session_state.assess))
    if everyone.organization.nunique() > 1:
        st.subheader("Compare organizations")
        table(everyone.groupby("organization").agg(attacks_scored=("category_id", "size"), average_protection=("protection_score", "mean"), average_remaining_risk=("remaining_risk", "mean"),
                                                   critical=("rating", lambda r: (r == "Critical").sum()), high=("rating", lambda r: (r == "High").sum())).round(1).reset_index())
    st.subheader("Numbers behind the charts")
    table(cats.drop(columns="organization").sort_values("remaining_risk", ascending=False))


def page_attack(rows, cats, plan, org):
    s = st.session_state
    st.header("Attack and guardrail detail")
    s.cat_box = s.cat
    st.selectbox("Choose one of the 60 attacks", list(ATTACK_BY_ID), key="cat_box", format_func=lambda i: f"{i}. {ATTACK_BY_ID[i][1]}", on_change=pick_cat, args=("cat_box",))
    num, name, sec, _, _, tech, meaning, like, guards = ATTACK_BY_ID[s.cat]
    st.subheader(f"{num}. {name}")
    st.caption(SECTIONS[sec])
    st.markdown(f"**What it is.** {meaning}\n\n**Picture it.** {like}")
    mine, c = rows[rows.category_id == num], cats[cats.category_id == num]
    if c.empty:
        st.info("This attack is not scored for this organization. It was marked not applicable or has no data. The guardrails are still listed below.")
    else:
        r = c.iloc[0]
        k = st.columns(4)
        k[0].metric("Risk before protection", f"{r.starting_risk:.0f}")
        k[1].metric("Remaining risk", f"{r.remaining_risk:.0f}", help="Lower is better.")
        k[2].metric("Rating", r.rating)
        k[3].metric("Proven to work", f"{r.proven_pct:.0f} percent")
        st.markdown(f"**How the number was worked out.** Likelihood {r.likelihood:g} times impact {r.impact:g} times 4 gives {r.starting_risk:.0f}. The guardrails earn an average credit of "
                    f"{r.protection_score / 100:.2f}. So {r.starting_risk:.0f} times (1 minus 0.90 times {r.protection_score / 100:.2f}) leaves **{r.remaining_risk:.0f}**, rated **{r.rating}**.")
    st.subheader("The guardrails, one by one")
    found = {x.guardrail_id: x for x in mine.itertuples()}
    for i, (key, text) in enumerate(guards, 1):
        t, x = THEMES[key], found.get(f"G{num}.{i}")
        with st.expander(f"G{num}.{i}  {text}  [{x.finding if x else 'No data'}]", expanded=i == 1):
            st.markdown(f"**In plain words.** {t[5]}")
            if x and x.applicable == "Yes" and x.finding in WHAT_TO_DO:
                st.markdown(f"**Problem.** {WHAT_TO_DO[x.finding][0]} **Recommendation.** {WHAT_TO_DO[x.finding][1]}")
            st.markdown("**How to do it.**\n" + "\n".join(f"{n}. {q}" for n, q in enumerate(t[6], 1)))
            st.markdown(f"**How to prove it works.** {t[7]}")
            st.caption(f"Job: {t[1]}. Zero Trust pillar: {t[2]}. CSF 2.0 function: {t[3]}. Related NIST SP 800-53 controls: {', '.join(t[4])}.")
    st.subheader("Methods attackers use (MITRE mapping)")
    if tech:
        table(pd.DataFrame([dict(technique_id=q, technique=TECHNIQUES[q][0], library=TECHNIQUES[q][1]) for q in tech]))
        st.caption("These are examples, not a full list. They help security teams search for signs of the attack.")
    else:
        st.write("MITRE ATT&CK has no technique that directly describes this attack, so none is listed.")
    if len(mine):
        st.subheader("Update the answers here")
        st.write("Change the cells, then press Save. The scores update on every screen.")
        cols = ["guardrail_id", "guardrail", "applicable", "implementation_status", "test_result", "effectiveness_pct", "last_test_date", "control_owner"]
        g = mine[cols].copy()
        g["last_test_date"] = pd.to_datetime(g.last_test_date.replace("", None), errors="coerce").dt.date
        g["effectiveness_pct"] = pd.to_numeric(g.effectiveness_pct, errors="coerce")
        with st.form(f"edit_{org}_{num}"):
            new = st.data_editor(g, hide_index=True, width="stretch", disabled=["guardrail_id", "guardrail"], key=f"grid_{org}_{num}", column_config={
                "applicable": st.column_config.SelectboxColumn(options=["Yes", "No"], required=True),
                "implementation_status": st.column_config.SelectboxColumn(options=["Not Assessed"] + STATUS_VALUES, required=True),
                "test_result": st.column_config.SelectboxColumn(options=TEST_VALUES, required=True),
                "effectiveness_pct": st.column_config.NumberColumn(min_value=0, max_value=100),
                "last_test_date": st.column_config.DateColumn(max_value=date.today())})
            if st.form_submit_button("Save changes", type="primary"):
                df = s.assess.copy()
                df["effectiveness_pct"] = pd.to_numeric(df.effectiveness_pct, errors="coerce")
                for q in new.itertuples():
                    where = (df.organization == org) & (df.guardrail_id == q.guardrail_id)
                    for f in cols[2:]:
                        v = getattr(q, f)
                        if f == "last_test_date":
                            v = "" if pd.isna(v) else pd.Timestamp(v).date().isoformat()
                        if f == "control_owner":
                            v = "Not assigned" if pd.isna(v) or not str(v).strip() else str(v)
                        df.loc[where, f] = v
                set_assessment(df, s.source if "edited" in s.source else s.source + ", edited by hand")
                st.rerun()


def page_gaps(rows, cats, plan, t):
    st.header("Gaps and action plan")
    st.write("Every weak or unproven guardrail is listed here. The ones that remove the most risk come first.")
    if plan.empty:
        st.success("No gaps were found in the data supplied.")
        return
    counts = plan.finding.value_counts()
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("What kind of gaps are there")
        show(bar_h(counts.index, counts.tolist(), C1, "Number of guardrails", [f"{k}: {v}. {WHAT_TO_DO[k][0]}" for k, v in counts.items()], counts.max() * 1.15), "g1")
    with b:
        st.subheader("Fix one thing, help many attacks")
        st.caption("Some safety measures protect against many attacks. These remove the most total risk.")
        lev = plan.groupby("theme_title").agg(risk=("risk_points_removed", "sum"), attacks=("category_id", "nunique"), gaps=("guardrail_id", "size")).sort_values("risk", ascending=False).head(10)
        show(bar_h(lev.index, lev.risk.tolist(), C1, "Total risk points that could be removed", [f"{k}<br>Helps {v.attacks} attacks<br>{v.gaps} gaps" for k, v in lev.iterrows()], lev.risk.max() * 1.15), "g2")
    st.subheader("What if we fixed the top items")
    n = st.slider("How many of the top actions would you finish and prove?", 0, min(100, len(plan)), min(20, len(plan)))
    after = rows.copy()
    after.loc[after.guardrail_id.isin(plan.head(n).guardrail_id), ["credit", "claimed", "proven"]] = [1.0, True, True]
    ac = score_categories(after)
    at = totals(after, ac)
    c = st.columns(3)
    c[0].metric("Protection score", f"{at['protection']:.0f} of 100", f"{at['protection'] - t['protection']:+.0f}")
    c[1].metric("Critical attacks", at["Critical"], at["Critical"] - t["Critical"], delta_color="inverse")
    c[2].metric("Critical and High together", at["Critical"] + at["High"], at["Critical"] + at["High"] - t["Critical"] - t["High"], delta_color="inverse")
    st.caption("This assumes each fix is completed and passes its test every time.")
    st.subheader("Recommendations in plain words")
    f = st.columns(3)
    pick = f[0].multiselect("Rating", RATINGS, placeholder="All ratings")
    kind = f[1].multiselect("Situation", list(counts.index), placeholder="All situations")
    own = f[2].multiselect("Owner", sorted(plan.control_owner.unique()), placeholder="All owners")
    d = plan[(plan.rating.isin(pick) | (not pick)) & (plan.finding.isin(kind) | (not kind)) & (plan.control_owner.isin(own) | (not own))]
    st.write(f"{len(d)} actions match. The first 10 are explained below. The table lists all of them.")
    for r in d.head(10).itertuples():
        with st.expander(f"{r.rank}. {r.guardrail}  [{r.rating}]", expanded=r.Index == d.index[0]):
            st.markdown(f"**Attack:** {r.category_id}. {r.category_name}\n\n**Problem:** {r.problem}\n\n**Why it matters:** {THEMES[r.theme][5]}\n\n**What to do:** {r.first_action}\n\n"
                        f"1. {r.step_1}\n2. {r.step_2}\n3. {r.step_3}\n\n**How to prove it:** {r.how_to_prove_it}")
            st.caption(f"Owner: {r.control_owner}. Finish within {r.target_days} days. Removes about {r.risk_points_removed} risk points.")
    table(d.drop(columns=["theme"]))
    st.download_button("Download this action plan (CSV)", safe_csv(d.drop(columns=["theme"])), "action_plan.csv", "text/csv")


def page_test(org):
    s = st.session_state
    st.header("Test the controls")
    st.write("Saying that a control exists is not proof. Here you upload lists exported from your own systems. The tool checks every line and gives a pass or fail.")
    st.graphviz_chart(dot('A [label="Export a list\\nfrom your system"]; B [label="Upload it"]; C [label="12 automatic tests"]; D [label="See what failed"]; E [label="Use the results\\nin your score"]; A->B->C->D->E;', "LR"))
    tabs = st.tabs(list(EVIDENCE_FIELDS))
    for tab, kind in zip(tabs, EVIDENCE_FIELDS):
        with tab:
            st.write(f"Now using: **{s.evidence_source[kind]}**, {len(s.evidence[kind])} rows.")
            words(pd.DataFrame([dict(field=k, plain_meaning=v) for k, v in EVIDENCE_FIELDS[kind].items()]))
            a, b = st.columns(2)
            a.download_button(f"Download sample {kind} file (CSV)", safe_csv(synthetic_evidence()[kind]), f"sample_{kind.lower()}.csv", "text/csv")
            up = b.file_uploader(f"Upload your {kind} file", type=["csv", "xlsx"], key=f"ev_{kind}")
            if up and st.button(f"Use my {kind} file", key=f"use_{kind}", type="primary"):
                try:
                    raw = read_table(up)
                    lookup = {norm(c): c for c in raw.columns}
                    gone = [f for f in EVIDENCE_FIELDS[kind] if norm(f) not in lookup]
                    if gone:
                        raise ValueError("These columns are missing: " + ", ".join(gone))
                    s.evidence[kind] = pd.DataFrame({f: raw[lookup[norm(f)]] for f in EVIDENCE_FIELDS[kind]})
                    made_up = "sample" in up.name.lower()
                    s.evidence_source[kind] = f"Uploaded file {up.name}" + (" (made up sample)" if made_up else "")
                    st.rerun()
                except Exception as e:
                    st.error(f"The file could not be used. {e}")
    st.subheader("Test results")
    st.write("95 percent or more is Passed. From 60 to below 95 is Partially Passed. Below 60 is Failed. A blank or unreadable answer counts as not passed.")
    res, failing = run_checks(s.evidence)
    table(res.assign(evidence_source=res.evidence_file.map(s.evidence_source)))
    done = res[res.checked > 0]
    show(bar_h([f"{r.test_id} {r.question}" for r in done.itertuples()], done.pass_rate.tolist(), C1, "Percent that passed",
               [f"{r.question}<br>{r.passed} of {r.checked} passed. {r.result}" for r in done.itertuples()], 108), "t1")
    with st.expander("What the 12 tests cannot tell you"):
        st.write("They check what your export files say. They do not log in to your systems, and they cannot tell if an export is incomplete. The other guardrails need the hands-on tests written under How to prove it works.")
    bad = [k for k in failing if len(failing[k])]
    if bad:
        pick = st.selectbox("Show the lines that did not pass", bad, format_func=lambda k: next(f"{c[0]} {c[2]} ({len(failing[k])} lines)" for c in CHECKS if c[0] == k))
        table(failing[pick])
    st.subheader("Use these results in the score")
    st.write(f"This records the test result, pass rate and today's date for the matching guardrails of **{org}**. It does not change implementation_status.")
    mixed = [k for k, v in s.evidence_source.items() if "made up" in v]
    real = "made up" not in s.source
    use = done[~done.evidence_file.isin(mixed)] if real else done
    if real and mixed:
        st.warning("Your assessment is real data, so sample results are left out. Still using sample files: " + ", ".join(mixed) + ".")
    if len(use) and st.button("Apply the test results", type="primary"):
        df, hit = s.assess.copy(), 0
        df["effectiveness_pct"] = pd.to_numeric(df.effectiveness_pct, errors="coerce")
        for r in use.itertuples():
            where = (df.organization == org) & df.guardrail_id.isin(r.guardrails.split(", ")) & (df.applicable == "Yes")
            hit += int(where.sum())
            df.loc[where, ["test_result", "last_test_date", "evidence_reference"]] = [r.result, date.today().isoformat(), f"Automatic test {r.test_id}"]
            df.loc[where, "effectiveness_pct"] = r.pass_rate
        set_assessment(df, s.source if "automatic tests" in s.source else s.source + ", with automatic tests")
        s.test_note = f"{hit} guardrails were updated for {org}."
        st.rerun()
    if s.get("test_note"):
        st.success(s.pop("test_note"))


def graph_edges(rows, cats, num):
    _, name, _, _, _, tech, *_ = ATTACK_BY_ID[num]
    e = [(f"{q} {TECHNIQUES[q][0]}", "Method", "is used in", name, "Attack") for q in tech]
    weak = rows[(rows.category_id == num) & (rows.applicable == "Yes") & (rows.finding != "Proven to work")]
    for r in weak.itertuples():
        e += [(name, "Attack", "gets past", f"{r.guardrail_id} {r.theme_title}", "Weak guardrail"), (f"{r.guardrail_id} {r.theme_title}", "Weak guardrail", "leaves open", r.asset_name, "Asset")]
    return pd.DataFrame(e, columns=["from_name", "from_type", "relationship", "to_name", "to_type"]).drop_duplicates()


def page_graph(rows, cats):
    st.header("Threat relationship graph")
    st.write("A graph is a map of connections. Read it from left to right: the method an attacker uses, the attack, the weak guardrail it gets past, and the system that could be hurt.")
    s = st.session_state
    s.cat_graph = s.cat
    st.selectbox("Choose one of the 60 attacks", list(ATTACK_BY_ID), key="cat_graph", format_func=lambda i: f"{i}. {ATTACK_BY_ID[i][1]}", on_change=pick_cat, args=("cat_graph", False))
    e = graph_edges(rows, cats, s.cat)
    kinds = {"Method": "#dcebfd", "Attack": "#f9c9c9", "Weak guardrail": "#fdeec4", "Asset": "#d3f1e9"}
    if e.empty:
        st.info("There are no weak guardrails or mapped methods to draw for this attack and organization.")
    else:
        names, body = {}, ""
        for r in e.itertuples():
            for n, k in ((r.from_name, r.from_type), (r.to_name, r.to_type)):
                if (n, k) not in names:
                    names[(n, k)] = f"n{len(names)}"
                    label = "\\n".join(textwrap.wrap(str(n), 24)).replace('"', "'") if "\\" not in str(n) else norm(n)
                    body += f'{names[(n, k)]} [label="{k.upper()}\\n{label}", fillcolor="{kinds[k]}"];'
            body += f'{names[(r.from_name, r.from_type)]} -> {names[(r.to_name, r.to_type)]} [label="{r.relationship}"];'
        st.graphviz_chart(dot(body, "LR"))
        with st.expander("The same map as a table"):
            table(e)
    st.subheader("Weak spots shared by the most attacks")
    use = rows[(rows.applicable == "Yes") & (rows.finding != "Proven to work")]
    share = use.groupby("theme_title").agg(attacks_affected=("category_id", "nunique"), weak_guardrails=("guardrail_id", "size"), average_credit=("credit", "mean")).round(2)
    table(share.sort_values("attacks_affected", ascending=False).reset_index().head(15))
    st.subheader("Send the map to a graph database")
    st.write("This file holds the links for all attacks. Each row is one arrow. Products such as Neo4j can import it. This tool does not connect to a graph database by itself.")
    parts = [x for x in (graph_edges(rows, cats, i) for i in cats.category_id) if len(x)]
    if parts:
        st.download_button("Download all links (CSV)", safe_csv(pd.concat(parts).drop_duplicates()), "threat_graph_links.csv", "text/csv")


def page_events():
    s = st.session_state
    st.header("Security events and AI review")
    st.write("A SIEM is a tool that collects security alerts. Export its alerts to a CSV file and upload it here. The tool looks for two things: events that look strange, and one account showing up in many places.")
    st.write(f"Now using: **{s.event_source}**, {len(s.events)} events.")
    a, b = st.columns(2)
    a.download_button("Download sample events (CSV)", safe_csv(synthetic_events()), "sample_events.csv", "text/csv")
    up = b.file_uploader("Upload your events", type=["csv", "xlsx"], key="up_events")
    if up and st.button("Use my events", type="primary"):
        try:
            s.events, bad = clean_events(read_table(up))
            s.event_source = f"Uploaded file {up.name}" + (" (made up sample)" if "sample" in up.name.lower() else "")
            s.event_note = f"{bad} row(s) were skipped because the timestamp could not be read." if bad else "All rows were read."
            st.rerun()
        except Exception as e:
            st.error(f"The file could not be used. {e}")
    if s.get("event_note"):
        st.success(s.pop("event_note"))
    with st.expander("What the fields mean"):
        words(pd.DataFrame([dict(field=k, required=v[0], plain_meaning=v[1], example=v[2]) for k, v in EVENT_FIELDS.items()]))
    ev = s.events
    st.subheader("Possible coordinated attack")
    st.write("This lists any account with serious events (6 or more) in at least three different environments within 24 hours.")
    link = linked_events(ev)
    if link.empty:
        st.success("No account matched this pattern.")
    else:
        for r in link.itertuples():
            st.error(f"{r.user_name} appeared in {r.environments} between {r.first_seen:%Y-%m-%d %H:%M} and {r.last_seen:%Y-%m-%d %H:%M}.")
            st.markdown(f"**What happened:** {r.story}.\n\n**What to do:** {r.what_to_do}")
        st.caption("This is a lead, not proof. Some service accounts work in many places for good reasons. A person must check.")
    st.subheader("Events that look strange (AI review)")
    if len(ev) < 20:
        st.info("At least 20 events are needed to learn what normal looks like.")
    else:
        n = st.slider("How many to show", 5, min(50, len(ev)), 10)
        odd = unusual_events(ev, n)
        table(odd[["unusual_score", "main_reason"] + list(EVENT_FIELDS)])
        st.caption("The method is called Isolation Forest. It compares each event with all the others, using severity, failed sign ins, data sent and time of day. 100 is the strangest event in this file. Strange does not always mean bad, and a normal score does not mean safe.")
    st.subheader("Events by environment")
    cnt = ev.source_environment.value_counts()
    show(bar_h(cnt.index, cnt.tolist(), C1, "Number of events", [f"{k}: {v} events" for k, v in cnt.items()], cnt.max() * 1.15), "e1")
    if len(link):
        ticket = link.assign(ticket_title=lambda d: "Review account " + d.user_name, priority="High", status="Waiting for a person to approve")
        st.download_button("Download response tickets for a SOAR tool (CSV)", safe_csv(ticket), "response_tickets.csv", "text/csv")
    st.caption("This tool works with files. It has no live link to a SIEM or SOAR product, because that needs your product name, address and approved access.")


def page_standards(rows, cats):
    st.header("Zero Trust and standards")
    use = rows[rows.applicable == "Yes"]
    st.subheader("Zero Trust check")
    st.write("Zero Trust means nobody is trusted automatically. The Department of Defense describes seven pillars. This chart averages the guardrails that support each one.")
    z = use[use.zt_pillar != SUP].groupby("zt_pillar").credit.mean().mul(100)
    z = z.reindex([p for p in ZT_PILLARS if p in z.index])
    if len(z):
        show(chart_simple(z, "Protection score, 0 to 100"), "z1")
    level = lambda v: "Strong" if v >= 75 else "Growing" if v >= 50 else "Weak"
    words(pd.DataFrame([dict(pillar=p, question_it_answers=ZT_PILLARS[p], score=round(v), level=level(v), guardrails=int((use.zt_pillar == p).sum())) for p, v in z.items()]))
    st.caption("Strong is 75 or more. Growing is 50 to below 75. Weak is below 50. These levels belong to this tool. They are not the official DoD Target or Advanced levels.")
    st.subheader("NIST Cybersecurity Framework 2.0")
    f = use.groupby("csf_function").credit.mean().mul(100)
    f = f.reindex([x for x in ("Govern", "Identify", "Protect", "Detect", "Respond", "Recover") if x in f.index])
    if len(f):
        show(chart_simple(f, "Protection score, 0 to 100"), "z2")
    a, b = st.columns(2)
    for col, label, ids in ((a, "AI attack group (NIST AI RMF)", AI_CATEGORIES), (b, "Industrial attack group (IEC 62443)", OT_CATEGORIES)):
        g = use[use.category_id.isin(ids)]
        col.metric(label, f"{g.credit.mean() * 100:.0f} of 100" if len(g) else "Not scored", help="Attack numbers: " + ", ".join(map(str, ids)))
    st.subheader("The seven standards")
    words(pd.DataFrame(STANDARDS, columns=["Standard", "What it is", "How it is used here"]))
    st.subheader("Full mapping")
    st.write("Each guardrail is matched to related controls to help you start. An assessor should confirm the match before you use it for compliance.")
    m = rows[["guardrail_id", "category_name", "guardrail", "principle", "zt_pillar", "csf_function", "nist_controls"]]
    table(m)
    st.download_button("Download the mapping (CSV)", safe_csv(m), "standards_mapping.csv", "text/csv")


def page_fields():
    st.header("Data fields explained")
    st.write("No technical knowledge is needed. Each field is explained with an example.")
    st.subheader("Fields you fill in")
    words(pd.DataFrame([dict(field=k, required=v[0], allowed_values=v[1], plain_meaning=v[2], example=v[3], why_it_matters=v[4]) for k, v in FIELDS.items()]))
    st.subheader("What the choices mean")
    words(pd.DataFrame([("implementation_status", "Not Started", "Nothing has been done.", "0"), ("implementation_status", "Planned", "There is a plan, but no protection yet.", "0"),
                        ("implementation_status", "Partially Implemented", "Some of it works and some is missing.", "0.5"), ("implementation_status", "Implemented", "People say it is fully in place.", "1"),
                        ("test_result", "Not Tested", "Nobody has checked. Half credit, because we only have a promise.", "0.5"), ("test_result", "Failed", "It was checked and did not work.", "0"),
                        ("test_result", "Partially Passed", "It worked some of the time.", "Effectiveness, or 0.60 if blank"), ("test_result", "Passed", "It worked.", "Effectiveness, or 0.90 if blank")],
                       columns=["field", "choice", "plain_meaning", "credit"]))
    st.write("Total credit is the status credit times the test credit. If a passed test has no date or is over 365 days old, multiply by 0.75.")
    st.subheader("Fields the tool works out for you")
    words(pd.DataFrame([dict(field=k, plain_meaning=v) for k, v in CALC_FIELDS.items()]))
    st.subheader("One row from your data, explained")
    r = score_rows(st.session_state.assess)
    r = r[(r.applicable == "Yes")]
    good = r[(r.test_result == "Partially Passed") & r.effectiveness_pct.notna()]
    if len(r):
        x = (good if len(good) else r).iloc[0]
        eff = "not measured" if pd.isna(x.effectiveness_pct) else f"{float(x.effectiveness_pct):.0f} out of 100"
        st.markdown(f"Guardrail **{x.guardrail_id}** helps to stop **{x.category_name}**. The safety measure is: {x.guardrail}\n\nFor **{x.organization}**, the status is **{x.implementation_status}** and the test result is "
                    f"**{x.test_result}**, with effectiveness {eff}. It earns a credit of **{x.credit:.2f}** out of 1. The finding is **{x.finding}**. It protects the **{x.asset_name}**, and the **{x.control_owner}** is responsible.")
    st.subheader("Short dictionary")
    words(pd.DataFrame([("API", "A door that lets two programs talk."), ("CUI", "Controlled Unclassified Information. Sensitive government information that is not classified."), ("DDoS", "A flood of fake traffic from many computers."),
                        ("DLP", "Data loss prevention. Stops data from leaking."), ("EDR", "Guard software on each computer."), ("ICS and OT", "Computers that run machines, pumps and power."),
                        ("IoT", "Everyday gadgets connected to the internet."), ("MFA", "Two or more proofs at sign in."), ("RAG", "An AI system that looks up documents before it answers."),
                        ("SBOM", "The ingredient list of a software product."), ("SCADA", "The screens and controls used to run plants from a distance."), ("SIEM", "A tool that collects alerts in one place."),
                        ("SOAR", "A tool that runs planned responses."), ("Zero day", "A flaw with no fix yet."), ("Zero Trust", "Check everyone, every time.")], columns=["Term", "In plain words"]))


def page_reports(rows, cats, plan, org):
    s = st.session_state
    st.header("Reports and downloads")
    st.write(f"The report covers **{org}** and uses **{s.source}**.")
    a, b = st.columns(2)
    n = a.number_input("How many actions to explain in the report", 5, 50, 15)
    app = b.checkbox("Include every guardrail as an appendix", True)
    want = (org, n, app, date.today())
    if st.button("Create the reports", type="primary"):
        with st.spinner("Writing the reports"):
            blocks = report_blocks(org, rows, cats, plan, s.source, n, app)
            foot = f"{TITLE}. {'Made up sample data. ' if 'made up' in s.source else ''}Planning estimate, not an official audit."
            s.reports = (want, make_pdf(blocks, foot), make_word(blocks, foot), make_text(blocks, foot), safe_csv(results_table(rows, cats, s.source)))
    if s.get("reports") and s.reports[0] == want:
        c = st.columns(4)
        for col, label, data, ext, mime in zip(c, ("PDF", "Word", "Text", "CSV"), s.reports[1:], ("pdf", "docx", "txt", "csv"),
                                               ("application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain", "text/csv")):
            col.download_button(f"Download {label}", data, f"cyber_guardrail_report.{ext}", mime, width="stretch", key=f"dl_{ext}")
        st.caption("PDF and Word have the pictures. Text works anywhere. CSV holds every guardrail result and can be uploaded again.")
    else:
        st.write("Press the button to create the four files. Press it again after you change the data.")
    st.subheader("Upload earlier results to see progress")
    st.write("Upload a CSV saved from this screen before. The tool compares it with today.")
    up = st.file_uploader("Choose an earlier results CSV", type=["csv"], key="up_old")
    demo = st.checkbox("Show an example with made up earlier results") if "made up" in s.source else False
    old = None
    if up:
        try:
            raw = read_table(up)
            when = pd.to_datetime(raw.report_date.iloc[0]).date() if "report_date" in raw else date.today()
            df, _ = clean_assessment(raw, {f: guess_column(f, raw.columns) for f in FIELDS}, when)
            old = score_categories(score_rows(df, when))
        except Exception as e:
            st.error(f"The file could not be used. {e}")
    elif demo:
        when = date.today() - timedelta(days=180)
        old = score_categories(score_rows(synthetic_assessment(lift=-0.15, as_of=when), when))
    if old is not None:
        old = old[old.organization == org]
        m = cats.merge(old[["category_id", "remaining_risk", "rating"]], on="category_id", suffixes=("_now", "_before"))
        if m.empty:
            st.warning(f"The earlier file has no matching results for {org}. Choose the right organization on the left.")
        else:
            m["change"] = (m.remaining_risk_now - m.remaining_risk_before).round(1)
            x = st.columns(3)
            x[0].metric("Average remaining risk before", f"{m.remaining_risk_before.mean():.0f}")
            x[1].metric("Average remaining risk now", f"{m.remaining_risk_now.mean():.0f}", f"{m.change.mean():+.1f}", delta_color="inverse")
            x[2].metric("Attacks with lower risk", f"{(m.change < 0).sum()} of {len(m)}")
            table(m[["category_id", "category_name", "remaining_risk_before", "rating_before", "remaining_risk_now", "rating_now", "change"]].sort_values("change"))
            st.caption("A minus number in the change column is good. It means that risk went down.")


def page_mock():
    st.header("Mock GUI")
    st.write("This is a picture of how the finished KNet product could look. The numbers are made up and the buttons do not work. The blue numbers match the explanations below.")
    tag = lambda n: f"<b style='background:#1f5fd6;color:#fff;border-radius:4px;padding:0 6px;margin-right:6px'>{n}</b>"
    card = "background:#fff;border:1px solid #ccd6e6;border-radius:8px;padding:10px;"
    items = "".join(f"<div style='padding:5px 8px;border-radius:5px;{'background:#1f5fd6;color:#fff;font-weight:700' if a[0] == 14 else ''}'>{a[0]}. {a[1]}</div>" for a in ATTACKS[10:18])
    kpi = "".join(f"<div style='{card}flex:1 1 110px'><div style='font-size:12px;color:#56627a'>{k}</div><div style='font-size:24px;font-weight:700'>{v}</div></div>"
                  for k, v in (("Remaining risk", "62"), ("Rating", "Critical"), ("Claimed", "80 percent"), ("Proven", "20 percent")))
    bars = "".join(f"<div style='margin:7px 0'><div style='font-size:12px'>{k}</div><div style='background:#e6ecf5;border-radius:4px'><div style='background:#257de0;width:{v}%;color:#fff;font-size:12px;padding:1px 6px;border-radius:4px'>{v}</div></div></div>"
                   for k, v in (("Prevent", 48), ("Detect", 55), ("Contain", 36), ("Respond", 41), ("Recover", 30), ("Verify", 25)))
    tr = "".join("<tr>" + "".join(f"<td style='padding:5px;border:0;border-top:1px solid #dde4ef;color:#12233d'>{c}</td>" for c in r) + "</tr>" for r in (
        ("G14.1", "Maintain immutable and offline backups", "In place, failed the test", "30 days"), ("G14.2", "Use endpoint detection and response", "Proven to work", "Retest in a year"),
        ("G14.4", "Patch vulnerable systems", "In place, not tested", "30 days")))
    btn = "".join(f"<span style='display:inline-block;border:1px solid #1f5fd6;color:#1f5fd6;border-radius:6px;padding:5px 12px;margin:3px 6px 3px 0;font-weight:600'>{x}</span>" for x in ("PDF", "Word", "Text", "CSV"))
    st.html(f"""<div style="background:#f3f6fb;color:#12233d;border:2px solid #9fb2d1;border-radius:12px;overflow:hidden;font-family:Helvetica,Arial,sans-serif;font-size:14px">
<div style="background:#fff;border-bottom:1px solid #ccd6e6;padding:12px 16px;color:{BLUE};font-weight:800"><div style="font-size:22px">{tag(1)}KNet National Cyber Defense and Guardrail Assessment Platform</div><div style="font-size:15px">{BYLINE}</div></div>
<div style="display:flex;flex-wrap:wrap">
<div style="flex:1 1 210px;max-width:100%;background:#e9eff9;padding:12px">{tag(2)}<b>60 attack categories</b><div style="{card}margin:8px 0;color:#56627a;padding:6px">Search the list</div>{items}</div>
<div style="flex:3 1 320px;padding:12px;min-width:0"><div style="margin-bottom:8px">{tag(3)}<b>14. Ransomware Attacks</b></div><div style="display:flex;flex-wrap:wrap;gap:8px">{kpi}</div>
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px"><div style="{card}flex:1 1 220px">{tag(4)}<b>Score for each job</b>{bars}</div>
<div style="{card}flex:1 1 220px">{tag(5)}<b>What to do first</b><p>Your backup restore test failed. Fix the cause, then restore a real system again.</p><p><b>Why:</b> criminals delete the backups they can reach.</p><p><b>Owner:</b> Backup Administrator</p><p><b>Finish within:</b> 30 days</p></div></div>
<div style="{card}margin-top:8px;overflow-x:auto">{tag(6)}<b>Guardrails</b><table style="width:100%;border-collapse:collapse;margin-top:6px;font-size:13px">{tr}</table></div>
<div style="{card}margin-top:8px">{tag(7)}<b>Upload real data</b> <span style="color:#56627a">Drop a CSV or Excel file here</span><div style="margin-top:8px">{tag(8)}<b>Download the report</b><br>{btn}</div></div></div></div></div>""")
    words(pd.DataFrame([(1, "Title bar", "Shows the product and its developer.", "All screens"), (2, "Attack list", "Pick one of the 60 attacks. Type a word to search.", "The list on the left"),
                        (3, "Main numbers", "The most important facts at a glance.", "Screen 3 and screen 4"), (4, "Six jobs chart", "Shows which kind of protection is weakest.", "Screen 3"),
                        (5, "First action", "One clear step, the reason, the owner and the deadline.", "Screen 5"), (6, "Guardrail table", "Each safety measure and whether it is proven.", "Screen 4"),
                        (7, "Upload box", "Bring in your real data.", "Screen 2"), (8, "Download buttons", "Save the report in four formats.", "Screen 11")],
                       columns=["Number", "Part of the screen", "What it does", "Where it already works in this tool"]))
    st.subheader("What would come next for a full product")
    st.markdown("1. Sign in with roles, so each person sees only what they should.\n2. A secure database, so results are kept between visits.\n3. Live, approved links to SIEM, SOAR and identity tools.\n"
                "4. Scheduled tests that run by themselves.\n5. A formal security authorization before any government use.")


def main():
    st.set_page_config(page_title=TITLE, layout="wide", initial_sidebar_state="auto")
    start_state()
    header()
    sidebar()
    s = st.session_state
    st.caption(f"Data in use: {s.source}. Organization: {s.org}. {DISCLAIMER}")
    mine = score_rows(s.assess[s.assess.organization == s.org].reset_index(drop=True))
    cats = score_categories(mine)
    plan = action_plan(mine, cats)
    t = totals(mine, cats)
    p = PAGES.index(s.page)
    if cats.empty and p in (2, 4, 6, 8, 10):
        st.header(s.page[2:].strip().capitalize())
        st.info("There is nothing to score for this organization. Every guardrail is marked not applicable. Load other data or change the answers on screen 4.")
        return
    [lambda: page_start(mine, cats, plan, t), page_load, lambda: page_dash(mine, cats, plan, t, s.org), lambda: page_attack(mine, cats, plan, s.org),
     lambda: page_gaps(mine, cats, plan, t), lambda: page_test(s.org), lambda: page_graph(mine, cats), page_events, lambda: page_standards(mine, cats), page_fields,
     lambda: page_reports(mine, cats, plan, s.org), page_mock][p]()


if __name__ == "__main__":
    main()
