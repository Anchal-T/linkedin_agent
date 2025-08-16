import os
import json
from datetime import datetime

try:
    from appwrite.client import Client
    from appwrite.services.databases import Databases
except Exception:
    Client = None
    Databases = None

try:
    from openai import OpenAI
except Exception:
    OpenAI = None


def _get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _generate_with_openai(prompt: str) -> str:
    api_key = _get_env("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return f"[Draft]\n{prompt}\n\nHere are some insights and a concise post about the topic."
    client = OpenAI(api_key=api_key)
    # Use a short, cost-effective call
    completion = client.chat.completions.create(
        model=_get_env("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role": "system", "content": "You are a helpful LinkedIn content assistant."},
                 {"role": "user", "content": prompt}],
        temperature=float(_get_env("GEN_TEMPERATURE", "0.7")),
        max_tokens=int(_get_env("GEN_MAX_TOKENS", "256")),
    )
    return completion.choices[0].message.content.strip()


def _ensure_clients():
    client = Client()
    endpoint = _get_env("APPWRITE_ENDPOINT")
    project_id = _get_env("APPWRITE_PROJECT_ID")
    key = _get_env("APPWRITE_FUNCTION_API_KEY") or _get_env("APPWRITE_API_KEY")

    if not (endpoint and project_id and key):
        raise RuntimeError("Missing Appwrite config: endpoint/project/key.")

    client.set_endpoint(endpoint)
    client.set_project(project_id)
    client.set_key(key)
    db = Databases(client)
    return db


def main(context):
    try:
        body = context.req.body_json or {}
    except Exception:
        try:
            body = json.loads(context.req.body_text or "{}")
        except Exception:
            body = {}

    user_id = body.get("userId") or context.req.headers.get("x-appwrite-user-id")
    topic = body.get("topic", "an update relevant to my professional audience")

    if not user_id:
        return context.res.json({"error": "Missing userId"}, 400)

    db = _ensure_clients()

    database_id = _get_env("APPWRITE_DATABASE_ID")
    posts_col = _get_env("APPWRITE_COLLECTION_CONTENT_POSTS")

    # Simple prompt using topic only (profile enhancements can be added later)
    prompt = f"Generate a concise, professional LinkedIn post about {topic}. Keep it under 120 words."
    content = _generate_with_openai(prompt)

    doc_data = {
        "user_id": user_id,
        "post_type": "text",
        "content_body": content,
        "hashtags": [],
        "status": "draft",
        "scheduled_at": None,
        "posted_at": None,
        "linkedin_post_urn": "",
        "created_at": datetime.utcnow().isoformat() + "Z",
    }

    created = db.create_document(database_id, posts_col, document_id="unique()", data=doc_data)

    return context.res.json({
        "postId": created["$id"],
        "content": created.get("content_body", ""),
        "status": created.get("status", "draft"),
    })
