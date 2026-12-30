import re
from typing import Dict, List, Tuple
from app.models.job import DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS, Job
from app.schemas.screening import AIScreeningOutput, EvidenceItem


def verify_evidence_quotes(evidences: List[EvidenceItem], resume_text: str) -> List[EvidenceItem]:
    """Verify that quoted evidence actually exists in the resume text to prevent hallucinations."""
    normalized_resume = re.sub(r"\s+", " ", resume_text.lower()).strip()
    verified: List[EvidenceItem] = []
    for item in evidences:
        quote_norm = re.sub(r"\s+", " ", item.quote_from_resume.lower()).strip()
        is_ok = bool(quote_norm) and len(quote_norm) >= 6 and quote_norm in normalized_resume
        if not is_ok and len(quote_norm) >= 12:
            # Check significant token overlap (>= 70% of words present)
            words = [w for w in quote_norm.split() if len(w) > 2]
            if words:
                hits = sum(1 for w in words if w in normalized_resume)
                is_ok = (hits / len(words)) >= 0.7
        verified.append(
            EvidenceItem(
                criterion=item.criterion,
                claim=item.claim,
                quote_from_resume=item.quote_from_resume,
                is_verified=is_ok,
            )
        )
    return verified


def calculate_explainable_score(
    job: Job,
    ai_output: AIScreeningOutput,
    resume_text: str,
) -> Tuple[float, Dict[str, float], str, str, List[EvidenceItem]]:
    """
    Deterministic, explainable scoring engine combining measurable job criteria
    with AI-extracted, evidence-verified signals.
    Returns (overall_score, category_scores, match_tier, recommendation, verified_evidences).
    """
    weights = job.scoring_weights or dict(DEFAULT_WEIGHTS)
    thresholds = job.score_thresholds or dict(DEFAULT_THRESHOLDS)
    lower_resume = resume_text.lower()

    # 1. Required technical skills (evidence-backed)
    req_skills = [s for s in (job.required_skills or []) if s.strip()]
    if req_skills:
        matched_req = []
        for skill in req_skills:
            in_ai = any(skill.lower() == m.lower() for m in ai_output.matched_skills)
            in_text = skill.lower() in lower_resume
            if in_text or in_ai:
                matched_req.append(skill)
        req_skill_score = (len(matched_req) / len(req_skills)) * 100.0
    else:
        req_skill_score = 100.0 if ai_output.matched_skills else 70.0

    # 2. Preferred skills
    pref_skills = [s for s in (job.preferred_skills or []) if s.strip()]
    if pref_skills:
        matched_pref = [
            s for s in pref_skills
            if s.lower() in lower_resume or any(s.lower() == m.lower() for m in ai_output.matched_preferred_skills)
        ]
        pref_skill_score = (len(matched_pref) / len(pref_skills)) * 100.0
    else:
        pref_skill_score = 100.0

    # 3. Relevant experience
    min_exp = job.min_experience_years or 0.0
    est_exp = ai_output.estimated_experience_years
    if min_exp <= 0:
        exp_score = 100.0
    elif est_exp >= min_exp:
        exp_score = 100.0
        if job.max_experience_years and est_exp > job.max_experience_years * 1.5:
            exp_score = 90.0  # slight note for significant overqualification
    else:
        exp_score = max(0.0, (est_exp / min_exp) * 100.0)

    # 4. Responsibilities match (from AI semantic assessment)
    resp_score = min(100.0, max(0.0, ai_output.responsibilities_match_score))

    # 5. Education
    if not job.education_requirements:
        edu_score = 100.0
    else:
        edu_score = min(100.0, max(0.0, ai_output.education_match_score))

    # 6. Certifications
    certs = [c for c in (job.certifications or []) if c.strip()]
    if not certs:
        cert_score = 100.0
    else:
        matched_certs = [c for c in certs if c.lower() in lower_resume]
        cert_score = max(
            (len(matched_certs) / len(certs)) * 100.0,
            min(100.0, ai_output.certification_match_score),
        )

    category_scores = {
        "required_technical_skills": round(req_skill_score, 1),
        "relevant_experience": round(exp_score, 1),
        "job_responsibilities_match": round(resp_score, 1),
        "education": round(edu_score, 1),
        "preferred_skills": round(pref_skill_score, 1),
        "certifications": round(cert_score, 1),
    }

    total_weight = sum(weights.values()) or 100.0
    overall = sum(category_scores.get(k, 0.0) * (w / total_weight) for k, w in weights.items())
    overall_score = round(min(100.0, max(0.0, overall)), 1)

    if overall_score >= thresholds.get("excellent", 90):
        match_tier = "Excellent Match"
        recommendation = "Shortlist"
    elif overall_score >= thresholds.get("strong", 75):
        match_tier = "Strong Match"
        recommendation = "Shortlist"
    elif overall_score >= thresholds.get("moderate", 60):
        match_tier = "Moderate Match"
        recommendation = "Review"
    else:
        match_tier = "Requires Review"
        recommendation = "Requires Human Review"

    verified_evidences = verify_evidence_quotes(ai_output.evidence, resume_text)
    return overall_score, category_scores, match_tier, recommendation, verified_evidences
