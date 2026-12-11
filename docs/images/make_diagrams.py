"""Writes the README diagrams (square boxes, one blue). Run: python3 docs/images/make_diagrams.py"""
import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent
BLUE, INK, MUTE, LINE, SOFT = "#0000FF", "#0F1222", "#6B7084", "#D5D9E6", "#F2F4FF"
FONT = "font-family=\"'Space Grotesk', Inter, Helvetica, Arial, sans-serif\""


def text(x, y, s, size=14, fill=INK, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'


def box(x, y, w, h, title, sub="", style="plain"):
    fill, stroke, ink, small = {"plain": ("#fff", LINE, INK, MUTE), "blue": (BLUE, BLUE, "#fff", "#E3E8FF"), "soft": (SOFT, BLUE, INK, MUTE)}[style]
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
    out += text(x + w / 2, y + (h / 2 - 3 if sub else h / 2 + 5), title, 15, ink, 700, "middle")
    return out + (text(x + w / 2, y + h / 2 + 17, sub, 12, small, 400, "middle") if sub else "")


def wire(d, dashed=False, animated=False):
    dash = ' stroke-dasharray="6 6"' if dashed or animated else ""
    anim = '<animate attributeName="stroke-dashoffset" from="12" to="0" dur="0.7s" repeatCount="indefinite"/>' if animated else ""
    return f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="1.8"{dash} marker-end="url(#a)">{anim}</path>'


def svg(w, h, body, label):
    marker = f'<defs><marker id="a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L8 4L0 8z" fill="{BLUE}"/></marker></defs>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}" {FONT}>'
            f'{marker}<rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>\n')


def panel(x, y, w, h, title):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#FAFBFD" stroke="{LINE}"/>' + text(x + 16, y + 26, title, 13, BLUE, 700)


# ---------- architecture ----------
a = panel(20, 20, 300, 520, "CUSTOMER AWS ACCOUNT (one per customer)")
a += box(60, 60, 220, 62, "ECS Fargate service", "sample app behind an ALB")
a += box(60, 160, 220, 62, "CloudWatch alarms", "5xx, CPU, memory")
a += box(60, 260, 220, 62, "EventBridge + Lambda", "alarm forwarder")
a += box(60, 380, 220, 56, "noc-read role", "read-only")
a += box(60, 460, 220, 56, "noc-write role", "three ECS actions")
a += wire("M170 122V158", animated=True) + wire("M170 222V258", animated=True)

a += panel(380, 20, 560, 520, "MSP AWS ACCOUNT (control plane)")
a += box(420, 260, 190, 62, "NOC API", "FastAPI on Fargate")
a += box(420, 150, 190, 62, "Incident workflow", "state machine + policy")
a += f'<rect x="650" y="56" width="270" height="250" fill="{SOFT}" stroke="{BLUE}"/>' + text(666, 80, "Strands agents on Amazon Bedrock", 13, BLUE, 700)
for i, (t, s) in enumerate([("Triage", "severity, past incidents"), ("Investigator", "read-only tools"), ("Remediator", "proposes only"), ("Reporter", "plain-language summary")]):
    y = 94 + i * 52
    a += box(670, y, 230, 44, "", "", "plain") + text(682, y + 27, t, 14, INK, 700) + text(888, y + 27, s, 10.5, MUTE, 400, "end")
a += box(420, 380, 190, 62, "DynamoDB", "incidents and event log")
a += box(650, 380, 130, 62, "Memory", "AgentCore")
a += box(800, 380, 120, 62, "DevOps Agent", "optional")
a += wire("M515 260V214", animated=True) + wire("M610 180H648", animated=True)
a += wire("M515 322V378") + wire("M610 196H632V344H715V378", dashed=True) + wire("M610 204H622V356H860V378", dashed=True)
a += wire("M280 291H418", animated=True)
a += wire("M670 168H636V132H340V408H282", dashed=True)
a += wire("M420 195H362V488H282")
a += text(350, 281, "alarm", 11, MUTE, 400, "middle") + text(560, 124, "assume role + ExternalId", 11, MUTE, 400, "middle") + text(300, 506, "after approval only", 11, MUTE)

a += box(380, 570, 270, 62, "Next.js dashboard", "overview, approvals, reports", "plain")
a += box(670, 570, 270, 62, "Human engineer", "approves or rejects", "blue")
a += wire("M668 601H652", animated=True) + wire("M430 568V324", animated=True)
(OUT.parent / "architecture.svg").write_text(svg(960, 652, a, "Nocturne architecture: customer account, MSP control plane, dashboard and human approval"))

# ---------- incident lifecycle ----------
f = ""
steps = [("1. Alarm", "forwarded"), ("2. Triage", "severity set"), ("3. Investigate", "read-only"), ("4. Propose", "one fix"), ("5. Approve", "a named person"), ("6. Fix", "scoped role"), ("7. Verify", "alarm cleared")]
for i, (t, s) in enumerate(steps):
    x = 16 + i * 134
    f += box(x, 24, 112, 66, t, s, "blue" if i == 4 else "plain")
    if i:
        f += wire(f"M{x - 22} 57H{x - 2}", animated=True)
f += box(552, 150, 112, 56, "Escalated", "to an engineer", "soft") + box(686, 150, 112, 56, "Rejected", "recorded", "soft")
f += wire("M474 90V178H550", dashed=True) + wire("M608 90V126H742V148", dashed=True) + wire("M876 90V228H608V208", dashed=True)
f += text(470, 130, "cannot act safely", 11, MUTE, 400, "end") + text(884, 130, "check failed", 11, MUTE)
(OUT / "lifecycle.svg").write_text(svg(950, 248, f, "Incident lifecycle: alarm, triage, investigate, propose, approve, fix, verify, with escalation paths"))

# ---------- banner ----------
b = f'<rect width="1200" height="300" fill="{BLUE}"/>'
b += '<rect x="72" y="86" width="128" height="128" fill="#fff"/><path d="M98 112h35v42h41v35H98z" fill="#0000FF"/><rect x="149" y="112" width="25" height="25" fill="#0000FF"/>'
b += text(244, 152, "Nocturne", 76, "#fff", 700) + text(248, 202, "The night shift your NOC never had.", 28, "#fff") + text(248, 240, "AI NOC agent for managed service providers", 18, "#C9D1FF")
(OUT / "banner.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-label="Nocturne: AI NOC agent" {FONT}>{b}</svg>\n')
print("ok")
