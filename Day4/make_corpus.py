"""Creates a 200-document corpus (corpus/*.md), corpus_map.md and questions.json. Run once."""
import json, random
from pathlib import Path

random.seed(42)
ROOT = Path(__file__).parent
OUT = ROOT / "corpus"
OUT.mkdir(exist_ok=True)
for f in OUT.glob("*.md"):
    f.unlink()

docs, titles = {}, {}  # id -> text, id -> title
def add(doc_id, title, lines):
    docs[doc_id] = f"{title}\nID: {doc_id}\n" + "\n".join(lines)
    titles[doc_id] = title

# ---- 20 teams -------------------------------------------------------------
STARS = ["Orion", "Vega", "Lyra", "Draco", "Cygnus", "Hydra", "Pegasus", "Phoenix", "Corvus", "Aquila",
         "Lupus", "Carina", "Pavo", "Volans", "Crux", "Ara", "Lepus", "Pyxis", "Norma", "Mensa"]
FIRST = ["Asha", "Ravi", "Maria", "John", "Mei", "Omar", "Priya", "Lucas", "Fatima", "Chen", "Sofia", "Arjun",
         "Elena", "Kofi", "Yuki", "Noah", "Layla", "Diego", "Anika", "Tomas"]
LAST = ["Verma", "Nair", "Lopez", "Smith", "Chen", "Haddad", "Iyer", "Costa", "Khan", "Wang", "Rossi", "Mehta",
        "Petrova", "Mensah", "Sato", "Brown", "Aziz", "Torres", "Das", "Novak"]
REGIONS = ["EMEA", "APAC", "AMER", "LATAM"]
teams = {}
for i, star in enumerate(STARS, 1):
    tid = f"TEAM-{i:03d}"
    t = {"id": tid, "name": f"Team {star}", "lead": f"{FIRST[i-1]} {LAST[(i*7) % 20]}",
         "region": random.choice(REGIONS), "hours": f"{random.randint(6, 10):02d}:00-{random.randint(15, 19):02d}:00 UTC"}
    teams[tid] = t
    add(tid, t["name"], [f"Team lead: {t['lead']}", f"Region: {t['region']}", f"Support hours: {t['hours']}",
                         f"Escalation email: {star.lower()}@example.com"])

# ---- 60 products ----------------------------------------------------------
NAMES = ["Aurora", "Beacon", "Cascade", "Delta", "Ember", "Falcon", "Glacier", "Harbor", "Ion", "Jasper",
         "Kestrel", "Lumen", "Meridian", "Nimbus", "Onyx", "Prism", "Quartz", "Radiant", "Summit", "Tundra"]
KINDS = [("Cloud", "a hosted analytics platform"), ("Edge", "a low-latency gateway"), ("Connect", "an integration hub")]
products = {}
n = 0
for name in NAMES:
    for kind, desc in KINDS:
        n += 1
        pid = f"PROD-{n:03d}"
        p = {"id": pid, "name": f"{name} {kind}", "desc": desc, "team": random.choice(list(teams)),
             "price": random.randint(20, 90) * 10}
        products[pid] = p
        add(pid, p["name"], [f"{p['name']} is {desc}.", f"Pro tier price: ${p['price']} per month.",
                             f"Supported by: {teams[p['team']]['name']}.",
                             f"Data retention: {random.choice([30, 60, 90, 180, 365])} days."])

# ---- 30 policies ----------------------------------------------------------
PLANS = ["Free", "Starter", "Pro", "Business", "Enterprise"]
TOPICS = [("Refund", "days", "Customers on the {p} plan can request a refund within {v} days of purchase.", (7, 60)),
          ("Data retention", "days", "Data for {p} plan customers is kept for {v} days after cancellation.", (30, 730)),
          ("Support response", "hours", "{p} plan tickets receive a first response within {v} hours.", (1, 72)),
          ("Uptime guarantee", "percent", "The {p} plan carries an uptime guarantee of {v} percent.", (990, 999)),
          ("Cancellation notice", "days", "{p} plan customers must give {v} days notice to cancel.", (0, 90)),
          ("Upgrade activation", "hours", "Upgrades to the {p} plan take effect within {v} hours.", (1, 48))]
policies, k = {}, 0
for topic, unit, template, (lo, hi) in TOPICS:
    for plan in PLANS:
        k += 1
        pid = f"POL-{k:03d}"
        v = random.randint(lo, hi)
        shown = f"{v / 10:.1f}" if topic == "Uptime guarantee" else str(v)
        policies[pid] = {"id": pid, "topic": topic, "plan": plan, "value": shown}
        add(pid, f"{topic} policy: {plan} plan", [template.format(p=plan, v=shown)])

# ---- 90 incidents ---------------------------------------------------------
CAUSES = ["a failed deployment", "an expired certificate", "a database failover", "a network partition",
          "a misconfigured cache", "a third-party outage"]
incidents = {}
for i in range(90):
    iid = f"INC-{1001 + i}"
    prod = random.choice(list(products))
    inc = {"id": iid, "product": prod, "team": random.choice(list(teams)), "mins": random.randint(5, 240),
           "sev": random.randint(1, 3), "cause": random.choice(CAUSES)}
    incidents[iid] = inc
    add(iid, f"Incident {iid}: {products[prod]['name']}",
        [f"Product affected: {products[prod]['name']}.", f"Severity: SEV{inc['sev']}.",
         f"Root cause: {inc['cause']}.", f"Resolved by: {teams[inc['team']]['name']}.",
         f"Duration: {inc['mins']} minutes."])

assert len(docs) == 200, len(docs)
for doc_id, text in docs.items():
    (OUT / f"{doc_id}.md").write_text(text, encoding="utf-8")

# ---- corpus map (titles only, goes into the cached system prompt) ----------
lines = ["DOCUMENT ID PREFIXES: TEAM = support teams, PROD = products, POL = plan policies, INC = incidents.", ""]
lines += [f"{i}: {titles[i]}" + (f" ({products[i]['desc']})" if i in products else "") for i in docs]
(ROOT / "corpus_map.md").write_text("\n".join(lines), encoding="utf-8")

# ---- questions with expected answers ----------------------------------------
Q, pl = [], list(products)
def q(kind, text, expected, gold): Q.append({"id": f"Q{len(Q)+1}", "type": kind, "question": text,
                                             "expected": expected, "gold_docs": gold})
for pid in random.sample(pl, 2):
    q("single-hop", f"What is the Pro tier monthly price of {products[pid]['name']}?", f"${products[pid]['price']}", [pid])
for pid in random.sample(pl, 3):
    t = products[pid]["team"]
    q("multi-hop", f"Who is the team lead of the team that supports {products[pid]['name']}?", teams[t]["lead"], [pid, t])
for pid in random.sample(list(policies), 2):
    p = policies[pid]
    unit = {"Refund": "days", "Data retention": "days", "Cancellation notice": "days"}.get(p["topic"], "")
    q("single-hop", f"What is the {p['topic'].lower()} figure for the {p['plan']} plan?", p["value"], [pid])
for iid in random.sample(list(incidents), 2):
    i = incidents[iid]
    q("multi-hop", f"What are the support hours of the team that resolved {iid}?", teams[i["team"]]["hours"], [iid, i["team"]])
iid = random.choice(list(incidents))
q("single-hop", f"Which product was affected by {iid}?", products[incidents[iid]["product"]]["name"], [iid])
prod_counts = {}
for i in incidents.values():
    prod_counts.setdefault(i["product"], []).append(i["id"])
pid = next(p for p, ids in prod_counts.items() if len(ids) >= 2)
q("aggregation", f"How many incidents affected {products[pid]['name']}?", str(len(prod_counts[pid])),
  prod_counts[pid])
q("unanswerable", "What is the CEO's home address?", "NOT_FOUND", [])
(ROOT / "questions.json").write_text(json.dumps(Q, indent=2), encoding="utf-8")
print(f"Created {len(docs)} docs, corpus_map.md (~{len(chr(10).join(lines)) // 4} tokens), {len(Q)} questions")
