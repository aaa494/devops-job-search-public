"""
Adapts the base resume for a specific job posting.

Rules:
  - Rewrite summary to directly address the job
  - Reorder skills so the most relevant ones come first
  - Reorder bullets within each job — most relevant to THIS job goes first
  - Can strengthen and expand bullet points based on what the skill IMPLIES
    (e.g. "used Kubernetes in production" → can mention pods, deployments, namespaces,
    scaling, health checks — these are all standard parts of K8s work)
  - NEVER invent jobs, companies, certifications, or years of experience
  - NEVER claim tools the candidate has never mentioned
  - Language: simple, direct, natural — like a real person wrote it, not an AI
    Avoid: "leveraged", "spearheaded", "orchestrated synergies", "cutting-edge"
    Use: "built", "set up", "managed", "improved", "helped", "reduced", "wrote"
"""

import copy
import json
import anthropic
from config import AI_CONFIG
from database import Job

_client = anthropic.AsyncAnthropic()

# Skills that strongly imply related knowledge — used to help Claude infer details
SKILL_IMPLICATIONS = {
    "Kubernetes": "knows pods, deployments, services, ingress, namespaces, RBAC, resource limits, health checks, horizontal scaling, kubectl",
    "Helm": "knows chart templating, values files, release management, chart repositories",
    "ArgoCD": "knows GitOps workflow, sync policies, app-of-apps pattern, rollback",
    "Terraform": "knows HCL, state management, modules, workspaces, plan/apply workflow, remote backends",
    "Ansible": "knows playbooks, roles, inventory, idempotency, vault for secrets",
    "Prometheus": "knows PromQL, alerting rules, recording rules, scrape configs, exporters",
    "Grafana": "knows dashboards, data sources, alert management, panels",
    "Datadog": "knows APM, log management, metrics, monitors, dashboards, integrations",
    "GitHub Actions": "knows workflows, jobs, steps, matrix builds, secrets, reusable workflows, self-hosted runners",
    "Docker": "knows Dockerfile, multi-stage builds, layer caching, container networking, volumes",
    "AWS": "knows EC2, S3, IAM, VPC, EKS, RDS, Lambda, CloudWatch, Route53, Load Balancers",
    "GCP": "knows GKE, Cloud Storage, Cloud Run, IAM, VPC, Cloud SQL, Pub/Sub",
    "Azure": "knows AKS, Azure DevOps, Azure SQL, Key Vault, Azure Monitor, App Service",
    "HashiCorp Vault": "knows secrets engines, auth methods, policies, dynamic secrets, secret rotation",
    "PostgreSQL": "knows schema management, query optimization, indexes, replication, backups, pg_dump, connection pooling",
    "MongoDB": "knows aggregation pipeline, indexes, replica sets, sharding, MongoDB Atlas management",
    "Liquibase": "knows changesets, changelogs, rollback, diff commands, database version control",
    "Azure SQL": "knows Azure SQL Database, elastic pools, DTU/vCore pricing, backups, geo-replication",
}


async def adapt_resume(base_resume: dict, job: Job) -> tuple[dict, str]:
    """Returns (adapted_resume, archetype) for the given job. Base is never mutated."""
    resume = copy.deepcopy(base_resume)

    skills_flat = []
    for items in base_resume.get("skills", {}).values():
        if isinstance(items, list):
            skills_flat.extend(items)

    # Build skill implications for skills the candidate has
    implications_text = ""
    for skill in skills_flat:
        if skill in SKILL_IMPLICATIONS:
            implications_text += f"\n- {skill}: {SKILL_IMPLICATIONS[skill]}"

    experience_json = json.dumps(base_resume.get("experience", []), indent=2)

    # Build category keys from the actual resume (flexible per instance)
    skill_categories = ", ".join(base_resume.get("skills", {}).keys())

    prompt = f"""You are helping a DevOps engineer tailor his resume for a job application.

## Target Job
Title: {job.title}
Company: {job.company}
Description:
{job.description[:4500]}

## Candidate's Current Summary
{base_resume['summary']}

## Candidate's Skills
{', '.join(skills_flat)}

## What these skills imply (use this to add relevant details to bullets, but ONLY for skills already listed):
{implications_text}

## Candidate's Experience
{experience_json}

---

## Job Archetypes — choose ONE that best matches this role
- Platform Engineer: internal developer platforms, Kubernetes as a shared service, self-service CI/CD, making other engineers faster
- SRE: uptime SLOs, incident response, MTTR reduction, on-call rotations, reliability metrics
- Cloud Engineer: cloud architecture, migrations, cost optimization, multi-cloud, infrastructure design
- DevOps Engineer: CI/CD pipelines, deployment automation, release velocity, toil reduction
- Infrastructure Engineer: core systems, networking, capacity planning, servers and VMs at scale
- Automation Engineer: scripting, workflow automation, eliminating manual repetitive work

Use the archetype to guide the tone of Task 1 and the angle of bullet rewrites in Task 3.
Same experience, different framing per archetype:
  - "Set up Prometheus monitoring" for SRE → "Built alerting that reduced incident detection time from 15 min to 2 min"
  - Same bullet for Platform → "Deployed shared observability stack adopted by all engineering teams"
  - Same bullet for Cloud → "Implemented cloud-native monitoring across AWS and Azure environments"

---

## Your job — 4 tasks:

### Task 1: "archetype" — identify the role type
Pick exactly one from: Platform Engineer, SRE, Cloud Engineer, DevOps Engineer, Infrastructure Engineer, Automation Engineer

### Task 2: Write a new "summary" (3-4 sentences)
- Start with something like "DevOps Engineer with X years of experience in..."
- Mention 2-3 specific tools or technologies from the job description that the candidate actually has
- Use the archetype framing — e.g. for SRE lead with reliability angle, for Platform lead with developer productivity angle
- Keep it simple and direct — like a real person wrote it
- No buzzwords like "leveraged", "spearheaded", "synergies"
- Use words like: built, managed, worked on, helped, improved, set up, maintained

### Task 3: "adapted_skills" — reorder skills within each category by relevance to THIS job
- Use these exact category keys: {skill_categories}
- Within each category, move the most relevant skills to the front (skills mentioned in the job description go first)
- You may add skills from the job description to the appropriate category IF the candidate clearly has that skill based on their experience and existing skills
- Keep ALL existing skills; only add new ones when clearly implied
- NEVER add tools or skills the candidate has not demonstrated

### Task 4: "adapted_experience" — same bullets, better order + slight improvements
- Move the most relevant bullets to the top for each job
- Reframe bullets using the archetype angle (see examples above) — same facts, different emphasis
- You can expand a bullet slightly if the skill clearly implies more detail
  Example: "Managed MongoDB Atlas clusters" → "Managed MongoDB Atlas clusters, including replica sets, index optimization, and automated backups"
- Keep the same total number of bullets per job
- Do NOT add bullets about tools not mentioned in original experience
- Simple language — no corporate buzzwords
- Real numbers/metrics only if they were in the original bullets
- Do NOT use em-dashes (—) anywhere in bullets or summary. Use commas or colons instead.

Return ONLY valid JSON, no markdown:
{{
  "archetype": "...",
  "summary": "...",
  "adapted_skills": {{
    {', '.join(f'"{k}": [...]' for k in base_resume.get('skills', {}).keys())}
  }},
  "adapted_experience": [
    {{
      "title": "...",
      "company": "...",
      "location": "...",
      "start": "...",
      "end": "...",
      "bullets": ["...", ...]
    }}
  ]
}}"""

    kwargs: dict = {
        "model": AI_CONFIG["model"],
        "max_tokens": 6000,
        "messages": [{"role": "user", "content": prompt}],
    }
    if AI_CONFIG.get("use_thinking"):
        kwargs["thinking"] = {"type": "adaptive"}

    response = await _client.messages.create(**kwargs)
    text = next(b.text for b in response.content if b.type == "text")

    text = text.strip()
    # Strip markdown fences
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("{"):
                text = part
                break
    text = text.strip()
    # Trim any trailing text after the closing brace
    last_brace = text.rfind("}")
    if last_brace != -1:
        text = text[:last_brace + 1]

    data = json.loads(text)

    def _no_emdash(s: str) -> str:
        return s.replace(" — ", ", ").replace("—", ", ")

    # Apply summary
    resume["summary"] = _no_emdash(data["summary"])

    # Apply per-category skill reordering
    adapted_skills = data.get("adapted_skills", {})
    base_categories = list(base_resume.get("skills", {}).keys())
    new_skills = {}
    for cat in base_categories:
        if cat in adapted_skills and isinstance(adapted_skills[cat], list):
            new_skills[cat] = adapted_skills[cat]
        else:
            new_skills[cat] = base_resume["skills"][cat]
    resume["skills"] = new_skills

    # Apply experience — strip em-dashes from every bullet
    adapted_exp = data.get("adapted_experience", [])
    if adapted_exp and len(adapted_exp) == len(resume.get("experience", [])):
        for job_entry in adapted_exp:
            job_entry["bullets"] = [_no_emdash(b) for b in job_entry.get("bullets", [])]
        resume["experience"] = adapted_exp

    archetype = data.get("archetype", "DevOps Engineer")
    return resume, archetype
