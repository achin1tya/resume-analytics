from datetime import datetime
from typing import Any, Dict, List

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from db import SessionLocal, engine
from extraction import extract_all, extract_pdf_text, serialize_extraction
from models import Base, Contact, Resume, Skill

app = FastAPI(title="Resume Analytics")


class ResumeOut(BaseModel):
    id: int
    filename: str
    uploaded_at: datetime
    summary: str | None
    contact: Dict[str, Any] | None
    skills: List[str]


class AskRequest(BaseModel):
    query: str


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


def to_resume_out(resume: Resume) -> ResumeOut:
    contact = None
    if resume.contact:
        contact = {
            "name": resume.contact.name,
            "email": resume.contact.email,
            "phone": resume.contact.phone,
            "location": resume.contact.location,
            "linkedin": resume.contact.linkedin,
            "github": resume.contact.github,
        }
    return ResumeOut(
        id=resume.id,
        filename=resume.filename,
        uploaded_at=resume.uploaded_at,
        summary=resume.summary,
        contact=contact,
        skills=[skill.name for skill in resume.skills],
    )


@app.post("/ingest", response_model=List[ResumeOut])
def ingest(files: List[UploadFile] = File(...)) -> List[ResumeOut]:
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    created: List[ResumeOut] = []
    with SessionLocal() as session:
        for upload in files:
            if not upload.filename.lower().endswith(".pdf"):
                raise HTTPException(
                    status_code=400,
                    detail=f"{upload.filename} is not a PDF file.",
                )
            data = upload.file.read()
            if not data:
                raise HTTPException(
                    status_code=400,
                    detail=f"{upload.filename} is empty.",
                )
            text = extract_pdf_text(data)
            extracted = extract_all(text)
            resume = Resume(
                filename=upload.filename,
                summary=extracted["summary"],
                text=text,
                raw_json=serialize_extraction(extracted),
            )
            session.add(resume)
            session.flush()

            contact_data = extracted["contact"]
            contact = Contact(
                resume_id=resume.id,
                name=contact_data.get("name"),
                email=contact_data.get("email"),
                phone=contact_data.get("phone"),
                location=contact_data.get("location"),
                linkedin=contact_data.get("linkedin"),
                github=contact_data.get("github"),
            )
            session.add(contact)

            for skill_name in extracted["skills"]:
                session.add(Skill(resume_id=resume.id, name=skill_name))

            created.append(to_resume_out(resume))

        try:
            session.commit()
        except SQLAlchemyError as exc:
            session.rollback()
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return created


@app.get("/resumes", response_model=List[ResumeOut])
def list_resumes(query: str | None = None) -> List[ResumeOut]:
    with SessionLocal() as session:
        stmt = select(Resume).order_by(Resume.uploaded_at.desc())
        resumes = session.scalars(stmt).all()

        if query:
            lowered = query.lower()
            filtered = []
            for resume in resumes:
                text = resume.text.lower()
                name = (resume.contact.name or "").lower() if resume.contact else ""
                if lowered in text or lowered in name:
                    filtered.append(resume)
            resumes = filtered

        return [to_resume_out(resume) for resume in resumes]


@app.get("/resumes/{resume_id}", response_model=ResumeOut)
def get_resume(resume_id: int) -> ResumeOut:
    with SessionLocal() as session:
        resume = session.get(Resume, resume_id)
        if not resume:
            raise HTTPException(status_code=404, detail="Resume not found.")
        return to_resume_out(resume)


@app.post("/ask")
def ask(request: AskRequest) -> Dict[str, Any]:
    query = request.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query is required.")

    with SessionLocal() as session:
        resumes = session.scalars(select(Resume)).all()

        lowered = query.lower()
        results: List[ResumeOut] = []
        answer: Dict[str, Any] = {"query": query, "matches": []}

        def find_by_name(name: str) -> Resume | None:
            for resume in resumes:
                if resume.contact and resume.contact.name:
                    if name.lower() in resume.contact.name.lower():
                        return resume
            return None

        if "email of" in lowered:
            name = lowered.split("email of", 1)[1].strip()
            resume = find_by_name(name)
            answer["email"] = resume.contact.email if resume and resume.contact else None
            return answer

        if "phone of" in lowered:
            name = lowered.split("phone of", 1)[1].strip()
            resume = find_by_name(name)
            answer["phone"] = resume.contact.phone if resume and resume.contact else None
            return answer

        if "skills of" in lowered:
            name = lowered.split("skills of", 1)[1].strip()
            resume = find_by_name(name)
            if resume:
                answer["skills"] = [skill.name for skill in resume.skills]
            else:
                answer["skills"] = []
            return answer

        if "resumes with" in lowered:
            keyword = lowered.split("resumes with", 1)[1].strip()
            for resume in resumes:
                text = resume.text.lower()
                if keyword in text:
                    results.append(to_resume_out(resume))
            answer["matches"] = results
            return answer

        for resume in resumes:
            if lowered in resume.text.lower():
                results.append(to_resume_out(resume))

        answer["matches"] = results
        return answer
