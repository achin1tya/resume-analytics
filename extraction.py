import json
import re
from io import BytesIO
from typing import Any, Dict, List

from pdfminer.high_level import extract_text

SKILL_KEYWORDS = [
    "python",
    "java",
    "javascript",
    "typescript",
    "react",
    "node",
    "node.js",
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "aws",
    "gcp",
    "azure",
    "docker",
    "kubernetes",
    "terraform",
    "spark",
    "hadoop",
    "kafka",
    "django",
    "flask",
    "fastapi",
    "spring",
    "pandas",
    "numpy",
    "scikit-learn",
    "tensorflow",
    "pytorch",
    "git",
]


def extract_pdf_text(data: bytes) -> str:
    text = extract_text(BytesIO(data))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_contact(text: str) -> Dict[str, str | None]:
    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    phone_match = re.search(
        r"(\+?\d{1,3}[\s.-]?)?(\(?\d{2,4}\)?[\s.-]?)?\d{3}[\s.-]?\d{4}",
        text,
    )
    linkedin_match = re.search(
        r"(https?://)?(www\.)?linkedin\.com/\S+",
        text,
        re.IGNORECASE,
    )
    github_match = re.search(
        r"(https?://)?(www\.)?github\.com/\S+",
        text,
        re.IGNORECASE,
    )

    name = None
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        if "@" in clean or "linkedin" in clean.lower() or "github" in clean.lower():
            continue
        if len(clean) <= 60:
            name = clean
            break

    return {
        "name": name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0) if phone_match else None,
        "linkedin": linkedin_match.group(0) if linkedin_match else None,
        "github": github_match.group(0) if github_match else None,
        "location": None,
    }


def extract_skills(text: str) -> List[str]:
    lowered = text.lower()
    skills = set()
    for keyword in SKILL_KEYWORDS:
        pattern = rf"\b{re.escape(keyword)}\b"
        if re.search(pattern, lowered):
            skills.add(keyword)
    return sorted(skills)


def build_summary(text: str) -> str:
    snippet = text.replace("\n", " ").strip()
    return snippet[:400]


def extract_all(text: str) -> Dict[str, Any]:
    contact = extract_contact(text)
    skills = extract_skills(text)
    summary = build_summary(text)
    return {
        "contact": contact,
        "skills": skills,
        "summary": summary,
    }


def serialize_extraction(data: Dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=True)
