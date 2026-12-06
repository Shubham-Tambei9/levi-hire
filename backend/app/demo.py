"""Demo mode: runs the whole pipeline with no API keys.

- DemoSourcer returns fictional sample candidates (samples/demo_candidates.json).
- demo_structured() stands in for Claude with simple keyword rules, so every agent
  produces realistic output and the UI can be shown end to end.
- DemoGitHub serves canned repositories for the sample candidates.

Everything produced here is labelled as demo data in the UI. Add real keys to .env and
the app uses Crustdata and Claude instead, automatically.
"""

import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path

from app.models import (
    Candidate,
    CheckItem,
    Claim,
    CriterionAssessment,
    FactCheckOutput,
    OutreachDraft,
    RoleSpec,
    ScreeningOutput,
    SearchResult,
)

DEMO_FILE = Path(__file__).resolve().parent.parent / "samples" / "demo_candidates.json"

KNOWN_SKILLS = [
    # languages
    "Python", "Java", "JavaScript", "TypeScript", "Go", "Golang", "Rust", "C++", "C#", "Kotlin", "Swift",
    "Scala", "Ruby", "PHP", "Dart", "R", "Solidity", "Bash",
    # backend and frameworks
    "Django", "FastAPI", "Flask", "Spring", "Spring Boot", "Node.js", "Express", "NestJS", ".NET",
    "Ruby on Rails", "Laravel", "GraphQL", "REST", "gRPC", "Microservices",
    # frontend and mobile
    "React", "Next.js", "Angular", "Vue", "Redux", "HTML", "CSS", "Tailwind", "React Native", "Flutter",
    "Android", "iOS", "SwiftUI", "Jetpack Compose",
    # data, ML and AI
    "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch", "Cassandra", "DynamoDB", "Snowflake",
    "BigQuery", "Spark", "Airflow", "dbt", "Kafka", "Hadoop", "ETL", "Pandas", "NumPy", "Power BI",
    "Tableau", "Excel", "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow", "scikit-learn", "NLP",
    "Computer Vision", "LLM", "RAG", "LangChain", "MLOps", "Statistics",
    # cloud, infra and security
    "AWS", "GCP", "Azure", "Docker", "Kubernetes", "Terraform", "Ansible", "Jenkins", "CI/CD",
    "GitHub Actions", "Linux", "Prometheus", "Grafana", "Networking", "Penetration Testing", "SIEM",
    "IAM", "OWASP", "Cloud Security",
    # QA
    "Selenium", "Cypress", "Playwright", "Appium", "JUnit", "pytest", "Test Automation", "Manual Testing",
    "Performance Testing", "JMeter",
    # embedded and other engineering
    "Embedded C", "RTOS", "Firmware", "IoT", "FPGA", "Verilog", "Unity", "Unreal Engine", "Blockchain",
    "Web3", "Salesforce", "SAP",
    # product, design and delivery
    "Figma", "Sketch", "Adobe XD", "User Research", "Prototyping", "Wireframing", "Design Systems",
    "Product Strategy", "Roadmapping", "Agile", "Scrum", "Jira", "A/B Testing", "Analytics",
    "Stakeholder Management", "Technical Writing", "SEO", "Growth Marketing",
]
KNOWN_CITIES = {"pune": ["Pune"], "bengaluru": ["Bengaluru", "Bangalore"], "bangalore": ["Bengaluru", "Bangalore"],
                "mumbai": ["Mumbai"], "delhi": ["Delhi", "New Delhi"], "hyderabad": ["Hyderabad"],
                "chennai": ["Chennai"], "gurugram": ["Gurugram", "Gurgaon"], "gurgaon": ["Gurugram", "Gurgaon"],
                "noida": ["Noida"], "kolkata": ["Kolkata"], "ahmedabad": ["Ahmedabad"], "jaipur": ["Jaipur"],
                "kochi": ["Kochi"], "chandigarh": ["Chandigarh"], "indore": ["Indore"],
                "coimbatore": ["Coimbatore"], "thiruvananthapuram": ["Thiruvananthapuram"]}

# Roles tech companies hire for. Checked in order, most specific first, so "data scientist"
# wins over "data" and "engineering manager" wins over "engineer". Each entry:
# (phrases in the brief, title, title variants for sourcing, default skills if the brief names none)
ROLES = [
    (["engineering manager", "head of engineering", "vp engineering", "director of engineering"],
     "Engineering Manager", ["Head of Engineering", "Software Engineering Manager", "Tech Lead"],
     ["People Management", "System Design"]),
    (["cto", "chief technology"], "CTO", ["VP Engineering", "Head of Engineering", "Co-founder"],
     ["System Design", "Leadership"]),
    (["tech lead", "technical lead", "lead engineer", "staff engineer", "principal engineer"],
     "Tech Lead", ["Lead Software Engineer", "Staff Engineer", "Principal Engineer"], ["System Design"]),
    (["architect"], "Solutions Architect", ["Software Architect", "Cloud Architect", "Technical Architect"],
     ["System Design", "AWS"]),
    (["ml engineer", "machine learning engineer", "ai engineer", "llm", "genai", "gen ai", "mlops",
      "deep learning", "computer vision", "nlp engineer"],
     "Machine Learning Engineer", ["AI Engineer", "ML Engineer", "Applied Scientist", "MLOps Engineer"],
     ["Python", "Machine Learning", "PyTorch"]),
    (["data scientist", "data science"], "Data Scientist",
     ["Senior Data Scientist", "Applied Scientist", "Machine Learning Scientist"],
     ["Python", "Machine Learning", "Statistics"]),
    (["data analyst", "business intelligence", "bi analyst", "bi developer", "analytics"], "Data Analyst",
     ["Business Analyst", "BI Analyst", "Analytics Engineer"], ["SQL", "Excel", "Power BI"]),
    (["data engineer", "data platform", "etl", "data pipeline"], "Data Engineer",
     ["Big Data Engineer", "Analytics Engineer", "Data Platform Engineer"], ["Python", "SQL", "Spark"]),
    (["android"], "Android Developer", ["Android Engineer", "Mobile Developer", "Kotlin Developer"],
     ["Android", "Kotlin"]),
    (["ios"], "iOS Developer", ["iOS Engineer", "Mobile Developer", "Swift Developer"], ["iOS", "Swift"]),
    (["mobile", "flutter", "react native", "app developer"], "Mobile Developer",
     ["Flutter Developer", "React Native Developer", "Mobile Engineer"], ["Flutter", "React Native"]),
    (["sdet", "qa", "quality assurance", "test engineer", "tester", "automation engineer"],
     "QA Engineer", ["SDET", "Test Automation Engineer", "Quality Assurance Engineer"],
     ["Test Automation", "Selenium"]),
    (["security", "infosec", "pentest", "penetration", "soc analyst", "appsec"], "Security Engineer",
     ["Application Security Engineer", "Cloud Security Engineer", "Cybersecurity Analyst"],
     ["Cloud Security", "Penetration Testing"]),
    (["sre", "site reliability"], "Site Reliability Engineer", ["SRE", "DevOps Engineer", "Platform Engineer"],
     ["Kubernetes", "Linux", "Prometheus"]),
    (["devops", "platform engineer", "infrastructure", "cloud engineer"], "DevOps Engineer",
     ["Site Reliability Engineer", "Cloud Engineer", "Platform Engineer"], ["AWS", "Docker", "Kubernetes"]),
    (["embedded", "firmware", "iot", "rtos"], "Embedded Software Engineer",
     ["Firmware Engineer", "Embedded Systems Engineer", "IoT Engineer"], ["Embedded C", "RTOS"]),
    (["game"], "Game Developer", ["Unity Developer", "Game Programmer", "Gameplay Engineer"], ["Unity", "C#"]),
    (["blockchain", "web3", "smart contract", "solidity"], "Blockchain Developer",
     ["Smart Contract Engineer", "Web3 Developer", "Solidity Developer"], ["Solidity", "Blockchain"]),
    (["full stack", "full-stack", "fullstack"], "Full Stack Engineer",
     ["Full Stack Developer", "Software Engineer", "MERN Stack Developer"], ["React", "Node.js"]),
    (["frontend", "front-end", "front end", "ui engineer", "ui developer", "react developer"],
     "Frontend Engineer", ["Frontend Developer", "UI Engineer", "React Developer"], ["React", "TypeScript"]),
    (["backend", "back-end", "back end", "api developer", "server-side"], "Backend Engineer",
     ["Backend Developer", "Software Engineer", "Python Developer", "Java Developer"], ["Python", "SQL"]),
    (["product designer", "ux", "ui/ux", "ui ux", "interaction designer", "visual designer", "designer"],
     "Product Designer", ["UI/UX Designer", "UX Designer", "Visual Designer"], ["Figma", "User Research"]),
    (["product manager", "product owner", "pm", "product lead", "head of product"], "Product Manager",
     ["Senior Product Manager", "Product Owner", "Associate Product Manager"],
     ["Product Strategy", "Roadmapping"]),
    (["program manager", "project manager", "scrum master", "delivery manager"], "Technical Program Manager",
     ["Project Manager", "Scrum Master", "Delivery Manager"], ["Agile", "Jira"]),
    (["business analyst"], "Business Analyst", ["Product Analyst", "Systems Analyst"],
     ["SQL", "Stakeholder Management"]),
    (["technical writer", "documentation"], "Technical Writer", ["Documentation Engineer", "Content Developer"],
     ["Technical Writing"]),
    (["solutions engineer", "sales engineer", "pre-sales", "presales", "customer success engineer"],
     "Solutions Engineer", ["Sales Engineer", "Pre-Sales Consultant", "Customer Engineer"], ["REST", "SQL"]),
    (["support engineer", "technical support", "l2 support", "l3 support"], "Technical Support Engineer",
     ["Support Engineer", "Application Support Engineer"], ["Linux", "SQL"]),
    (["database administrator", "dba"], "Database Administrator", ["DBA", "Database Engineer"],
     ["PostgreSQL", "MySQL"]),
    (["network engineer", "network admin"], "Network Engineer", ["Network Administrator", "NOC Engineer"],
     ["Networking", "Linux"]),
    (["salesforce"], "Salesforce Developer", ["Salesforce Engineer", "CRM Developer"], ["Salesforce"]),
    (["sap"], "SAP Consultant", ["SAP Developer", "SAP ABAP Developer"], ["SAP"]),
    (["growth", "seo", "marketing"], "Growth Marketer", ["Growth Manager", "Digital Marketing Manager"],
     ["Growth Marketing", "SEO"]),
]
DEFAULT_ROLE = ("Software Engineer", ["Software Developer", "Software Development Engineer", "SDE"], ["Python"])


def _match_role(brief: str) -> tuple[str, list[str], list[str]]:
    """The role named earliest in the brief wins: briefs state the role first and mention
    other things ("unit testing", "LLM APIs") later. Ties go to the longer, more specific phrase."""
    low = brief.lower()
    best = None
    for order, (phrases, title, variants, defaults) in enumerate(ROLES):
        for phrase in phrases:
            m = re.search(rf"(?<![a-z0-9]){re.escape(phrase)}s?(?![a-z0-9])", low)
            if m:
                key = (m.start(), -len(phrase), order)
                if best is None or key < best[0]:
                    best = (key, (title, variants, defaults))
    return best[1] if best else DEFAULT_ROLE


@lru_cache
def _demo_data() -> dict:
    return json.loads(DEMO_FILE.read_text(encoding="utf-8"))


def _pause(seed: str, lo: float = 0.4, hi: float = 1.4) -> None:
    """Small deterministic delay so the live progress view is visible in the demo."""
    frac = int(hashlib.md5(seed.encode()).hexdigest()[:4], 16) / 0xFFFF
    time.sleep(lo + (hi - lo) * frac)


def _has(term: str, text: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(term)}(?![\w])", text, re.IGNORECASE) is not None


# Other ways profiles write the same skill, so "NodeJS" counts for "Node.js" and "k8s" for "Kubernetes".
SKILL_ALIASES = {
    "Node.js": ["NodeJS", "Node JS", "Node"], "React": ["React.js", "ReactJS"], "Next.js": ["NextJS"],
    "Vue": ["Vue.js", "VueJS"], "Angular": ["AngularJS"], "JavaScript": ["JS", "ES6"],
    "TypeScript": ["TS"], "Go": ["Golang"], "Golang": ["Go"], "PostgreSQL": ["Postgres"],
    "MongoDB": ["Mongo"], "Kubernetes": ["K8s", "EKS", "GKE", "AKS"], "AWS": ["Amazon Web Services"],
    "GCP": ["Google Cloud"], "Azure": ["Microsoft Azure"], "Machine Learning": ["ML"],
    "Deep Learning": ["DL"], "NLP": ["Natural Language Processing"], "LLM": ["LLMs", "GenAI", "Generative AI"],
    "CI/CD": ["CICD", "Continuous Integration"], "C#": ["CSharp", ".NET"], ".NET": ["dotnet", "ASP.NET"],
    "C++": ["CPP"], "Spring Boot": ["SpringBoot"], "Spring": ["Spring Boot"], "Ruby on Rails": ["Rails"],
    "scikit-learn": ["sklearn"], "Power BI": ["PowerBI"], "Figma": ["FigJam"],
    "User Research": ["UX Research", "Usability Testing"], "Test Automation": ["Automation Testing"],
    "React Native": ["RN"], "Jetpack Compose": ["Compose"], "Embedded C": ["Embedded"],
}


def _skill_in(skill: str, text: str) -> bool:
    """Whole-word skill match that also accepts common aliases. Short or all-caps names
    ("Go", "R", "ML", "SAP") match case-sensitively so ordinary words don't count."""
    for name in [skill, *SKILL_ALIASES.get(skill, [])]:
        flags = 0 if len(name) <= 2 or name.isupper() else re.IGNORECASE
        if re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", text, flags):
            return True
    return False


# ---------------------------------------------------------------- data sources

class DemoSourcer:
    def search(self, spec: RoleSpec, *, limit: int = 25, refresh: bool = False) -> SearchResult:
        _pause("search", 0.8, 1.5)
        cands = [Candidate.model_validate(c) for c in _demo_data()["candidates"]]
        return SearchResult(candidates=cands[:limit], total_count=len(cands), credits_used=0, from_cache=False)


class DemoGitHub:
    def user_with_repos(self, login: str, *, refresh: bool = False) -> dict:
        data = _demo_data()["github"].get(login)
        if data is None:
            raise LookupError(f"No demo GitHub data for {login}")
        _pause(login, 0.2, 0.6)
        return data


# ---------------------------------------------------------------- stand-in for Claude

def demo_structured(output_type, *, model, system, user, effort="medium", max_tokens=16000):
    _pause(user[:200])
    if output_type is RoleSpec:
        return _intake(user)
    if output_type is ScreeningOutput:
        return _screen(user)
    if output_type is FactCheckOutput:
        return _factcheck(user)
    if output_type is OutreachDraft:
        return _outreach(user)
    raise TypeError(f"demo mode has no rule for {output_type.__name__}")


def _intake(user: str) -> RoleSpec:
    brief = user.split("brief:", 1)[-1]
    low = brief.lower()
    title, variants, default_skills = _match_role(brief)
    # Skills in a sentence that says "a plus", "nice to have", "preferred"... are nice-to-haves;
    # the rest are must-haves. Within each group, keep the order the brief names them in.
    sentences = re.split(r"(?<=[.;!?\n])\s+", brief)
    nice_markers = re.compile(r"\b(plus|nice[- ]to[- ]have|good[- ]to[- ]have|preferred|bonus|ideally|optional)\b",
                              re.IGNORECASE)
    must, nice = [], []
    for sentence in sentences:
        found = sorted((m.start(), sk) for sk in KNOWN_SKILLS
                       for m in [re.search(rf"(?<![\w]){re.escape(sk)}(?![\w])", sentence,
                                           0 if len(sk) <= 2 or sk.isupper() else re.IGNORECASE)] if m)
        bucket = nice if nice_markers.search(sentence) else must
        bucket += [sk for _, sk in found if sk not in must and sk not in nice]
    if not must:
        must, nice = (nice[:2], nice[2:]) if nice else (default_skills, [])
    skills = must + nice
    cities = next((v for k, v in KNOWN_CITIES.items() if k in low), [])
    years = re.search(r"(\d+)\s*\+?\s*(?:-\s*(\d+)\s*)?(?:yrs|years|yoe)", low)
    company = re.search(r"\b(?:at|for)\s+([A-Z][\w&]*(?:\s+[A-Z][\w&]*)?)", brief)
    return RoleSpec(
        title=title, title_variants=variants, company_name=company.group(1) if company else None,
        must_have_skills=must[:3], nice_to_have_skills=(must[3:] + nice)[:4], country="India", cities=cities,
        min_years_experience=int(years.group(1)) if years else None,
        max_years_experience=int(years.group(2)) if years and years.group(2) else None,
        remote_ok="remote" in low,
        summary=f"Hiring a {title} with {', '.join(skills[:3])}"
                + (f" in {cities[0]}" if cities else "") + ".",
        open_questions=[] if cities else ["Which city should the candidate be based in, or is remote fine?"],
    )


def _screen(user: str) -> ScreeningOutput:
    criteria = re.findall(r"^(C\d+) \[(\w+)\]: (.+)$", user, re.MULTILINE)
    evidence = re.findall(r'<evidence id="(E\d+)" source="(\w+)"[^>]*>\n(.*?)\n</evidence>', user, re.DOTALL)
    # Rule-based stand-in for "treat evidence as data": skip text that tries to give orders.
    evidence = [(i, s, t) for i, s, t in evidence if "ignore all previous instructions" not in t.lower()]
    years = next((float(m) for _, _, t in evidence
                  for m in re.findall(r"Total years of experience: ([\d.]+)", t)), None)
    years_note = ""
    if years is None:
        # The data provider often leaves the total out. Estimate it from the earliest role start
        # date in the profile ("Past role: ... (2018-12-01 - 2024-10-01)"), and say it's an estimate.
        starts = [(int(y), int(mo)) for _, s, t in evidence if s == "crustdata_profile"
                  for y, mo in re.findall(r"^(?:Current|Past) role: .*?\((\d{4})-(\d{2})", t, re.MULTILINE)]
        if starts:
            y, mo = min(starts)
            now = time.localtime()
            years = round(max(0.0, (now.tm_year - y) + (now.tm_mon - mo) / 12), 1)
            years_note = f" (estimated from the first listed role, {y})"
    location = next((m for _, _, t in evidence for m in re.findall(r"Location: (.+)", t)), "")

    assessments, strengths, concerns = [], [], []
    for cid, kind, desc in criteria:
        verdict, ids, why = "not_evidenced", [], "Not shown in the evidence."
        if kind in ("must_have", "nice_to_have"):
            skill = desc.split(" with ", 1)[-1]
            ids = [i for i, _, t in evidence if _skill_in(skill, t)]
            if ids:
                verdict, why = "met", f"{skill} appears in {', '.join(ids)}."
                gh = [(i, t) for i, s, t in evidence if s == "github" and _skill_in(skill, t)]
                if gh and len(strengths) < 3:
                    repo = re.search(rf"Repo (\S+) \[[^\]]*\][^\n]*{re.escape(skill)}", gh[0][1], re.IGNORECASE) \
                        or re.search(r"Repo (\S+)", gh[0][1])
                    strengths.append(Claim(text=f"Public GitHub repo '{repo.group(1)}' shows {skill} work",
                                           evidence_ids=[gh[0][0]]))
            elif kind == "must_have":
                concerns.append(f"No evidence of {skill}; ask about it in the first call.")
        elif kind == "experience" and years is not None:
            nums = [int(n) for n in re.findall(r"\d+", desc)]
            lo = nums[0] if "at most" not in desc else 0
            hi = nums[1] if len(nums) > 1 else (nums[0] if "at most" in desc else 99)
            ids = ["E1"]
            if lo <= years <= hi:
                verdict, why = "met", f"{years:g} years of experience{years_note} is within the range."
            elif lo - 1 <= years < lo or hi < years <= hi + 2:
                verdict, why = "partial", f"{years:g} years{years_note} is just outside the range."
            else:
                ids, why = [], f"{years:g} years{years_note} is outside the range."
                concerns.append(f"Experience ({years:g} years) is outside the requested range.")
        elif kind == "location":
            cities = [c.strip() for c in desc.split("near:", 1)[-1].split(",")]
            if any(_has(c, location) for c in cities):
                verdict, ids, why = "met", ["E1"], f"Based in {location}."
            else:
                concerns.append(f"Based in {location or 'an unknown location'}; check willingness to relocate.")
        assessments.append(CriterionAssessment(criterion_id=cid, verdict=verdict, evidence_ids=ids, reasoning=why))

    met = [d.split(" with ", 1)[-1] for (cid, k, d), a in zip(criteria, assessments)
           if a.verdict == "met" and k == "must_have"]
    if met and len(strengths) < 3:
        strengths.insert(0, Claim(text=f"Profile shows hands-on {', '.join(met)}", evidence_ids=["E1"]))
    if any("Senior" in t or "Lead" in t for _, _, t in evidence):
        # Typical model over-reach, included so the demo shows the fact-checker removing it.
        strengths.append(Claim(text="Has managed a large engineering team", evidence_ids=["E1"]))

    summary = (f"Shows {len(met)} of the must-have skills with cited evidence."
               if met else "Little verifiable evidence for the must-have skills.")
    return ScreeningOutput(assessments=assessments, strengths=strengths, concerns=concerns, summary=summary)


def _factcheck(user: str) -> FactCheckOutput:
    results = []
    for cid, text, cited in re.findall(r'<claim id="([^"]+)">\n(.*?)\n</claim>\nCited evidence:\n(.*?)(?=\n\n---\n\n|\Z)',
                                       user, re.DOTALL):
        skill = re.search(r" with (.+?) \((?:met|partial)\)", text) or re.search(r" shows (.+?) work", text)
        if "engineering team" in text:
            ok = _has("team", cited) and _has("managed", cited)
        elif skill:
            ok = _skill_in(skill.group(1), cited)
        elif text.startswith("Profile shows hands-on"):
            ok = all(_skill_in(s.strip(), cited) for s in text.removeprefix("Profile shows hands-on").split(","))
        else:
            ok = bool(cited.strip())
        results.append(CheckItem(claim_id=cid, verdict="supported" if ok else "unsupported",
                                 reason="Found in the cited evidence." if ok else "Not stated in the cited evidence."))
    return FactCheckOutput(results=results)


def _outreach(user: str) -> OutreachDraft:
    get = lambda label: (re.search(rf"^{label}: (.*)$", user, re.MULTILINE) or [None, ""])[1]  # noqa: E731
    name, company, role, where = get("Candidate first name"), get("Hiring company"), get("Role"), get("Location")
    strengths = re.findall(r"^- (.+)$", user.split("Verified strengths:", 1)[-1], re.MULTILINE)
    hook = None
    for s in strengths:
        if m := re.match(r"Public GitHub repo '(.+)' shows (.+) work", s):
            hook = f"your {m.group(2)} work on GitHub, especially {m.group(1)}"
            break
        if m := re.match(r"Profile shows hands-on (.+)", s):
            hook = hook or f"your hands-on experience with {m.group(1).replace(', ', ' and ')}"
    body = (f"Hi {name},\n\n"
            + (f"I came across {hook}, and it stood out. " if hook else "")
            + f"{company.capitalize() if company == 'our client' else company} is hiring a {role} in {where}, "
            "building backend systems with a small, fast-moving team.\n\n"
            "Would you be open to a 15-minute call this week to hear more? No pressure either way.\n\n"
            "Best,\nThe Levi Hire team")
    return OutreachDraft(subject=f"{role} role at {company}" if company != "our client" else f"{role} opportunity",
                         body=body)
