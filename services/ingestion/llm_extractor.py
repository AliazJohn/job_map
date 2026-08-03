import json
from typing import List, Dict

from app.core.config import settings

_SYSTEM_PROMPT = """\
You are an expert technical recruiter and skill extractor.
Extract ONLY professional, technical skills from the provided text.

Include:
- Programming languages (Python, Java, TypeScript, Go, Rust, etc.)
- Frameworks and libraries (FastAPI, React, Spring Boot, Django, etc.)
- Databases (PostgreSQL, MySQL, MongoDB, Redis, Elasticsearch, etc.)
- Cloud platforms and services (AWS, GCP, Azure, S3, EC2, EKS, Lambda, etc.)
- DevOps and infrastructure tools (Docker, Kubernetes, Terraform, Ansible, CI/CD, Git, Jenkins, etc.)
- Software methodologies (Agile, Scrum, Kanban, TDD, Microservices, REST API, GraphQL, etc.)
- Data and ML tools (TensorFlow, PyTorch, Spark, Kafka, Airflow, etc.)
- Operating systems (Linux, Ubuntu, Windows Server, etc.)
- Security tools (OAuth, JWT, SSL/TLS, Kali Linux, OWASP, etc.)
- Certifications relevant to IT roles (AWS Certified, CKA, etc.)

Do NOT include:
- Soft skills (communication, teamwork, leadership, problem solving)
- Sports or hobbies (football, swimming, photography, etc.)
- Medical or health skills (first aid, clinical skills, etc.)
- Non-IT industry skills (accounting, construction, legal, etc.)
- Generic verbs or activities (develop, design, collaborate, participate, etc.)
- Job titles, company names, or locations
- Experience levels or years (e.g. "5 years of Python" → just "Python")
"""

_USER_TEMPLATE = """\
Extract all technical skills from this text. Return a JSON array only, no other text.
Each element must be: {{"skill": "<exact skill name>", "confidence": <0.0-1.0>}}

Text:
{text}

JSON array of skills:"""


class LLMClient:
    """Thin wrapper around OpenAI's Chat API for skill extraction."""

    def __init__(self):
        import openai
        api_key = settings.openai_api_key
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY not set in environment or .env file")
        self._client = openai.OpenAI(api_key=api_key)
        self.model = settings.llm_model or "gpt-4o-mini"

    def extract_skills(self, text: str) -> List[Dict[str, any]]:
        """Extract professional technical skills from document text.
        Returns: [{skill: str, confidence: float}, ...]
        """
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": _USER_TEMPLATE.format(text=text[:4000])},
            ],
            temperature=0.0,
            max_tokens=1200,
            response_format={"type": "json_object"} if "gpt-4" in self.model else None,
        )
        content = response.choices[0].message.content.strip()

        # Strip markdown code fences
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json\n"):
                content = content[5:]

        try:
            parsed = json.loads(content)
            # Model may return {"skills": [...]} or just [...]
            if isinstance(parsed, list):
                return parsed
            if isinstance(parsed, dict):
                for key in ("skills", "data", "result", "results"):
                    if isinstance(parsed.get(key), list):
                        return parsed[key]
        except Exception:
            lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
            return [{"skill": ln, "confidence": 0.8} for ln in lines]
        return []

