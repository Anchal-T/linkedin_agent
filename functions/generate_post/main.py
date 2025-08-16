import os
import json
from datetime import datetime

try:
    from appwrite.client import Client
    from appwrite.services.databases import Databases
    from appwrite.query import Query
except Exception:
    Client = None
    Databases = None
    Query = None

# Optional LangChain path
_use_langchain = False
try:
    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate
    _use_langchain = True
except Exception:
    _use_langchain = False

try:
    from openai import OpenAI
except Exception:
    OpenAI = None


def _get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _generate_with_langchain(prompt: str) -> str:
    if not _use_langchain:
        return ""
    llm = ChatOpenAI(
        model=_get_env("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=float(_get_env("GEN_TEMPERATURE", "0.7")),
        max_tokens=int(_get_env("GEN_MAX_TOKENS", "256")),
        api_key=_get_env("OPENAI_API_KEY"),
    )
    tpl = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful LinkedIn content assistant."),
        ("user", "{prompt}")
    ])
    chain = tpl | llm
    res = chain.invoke({"prompt": prompt})
    try:
        return res.content.strip()
    except Exception:
        return str(res)


def _generate_with_openai(prompt: str) -> str:
    api_key = _get_env("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return ""
    client = OpenAI(api_key=api_key)
    completion = client.chat.completions.create(
        model=_get_env("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role": "system", "content": "You are a helpful LinkedIn content assistant."},
                 {"role": "user", "content": prompt}],
        temperature=float(_get_env("GEN_TEMPERATURE", "0.7")),
        max_tokens=int(_get_env("GEN_MAX_TOKENS", "256")),
    )
    return completion.choices[0].message.content.strip()


def _generate_text(prompt: str) -> str:
    text = _generate_with_langchain(prompt)
    if not text:
        text = _generate_with_openai(prompt)
    if not text:
        text = f"[Draft]\n{prompt}\n\nHere are some insights and a concise post about the topic."
    return text


def _ensure_db():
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
    # Parse body robustly across runtimes
    body = {}
    try:
        body = getattr(context.req, 'body_json', None) or {}
    except Exception:
        pass
    if not body:
        try:
            raw = getattr(context.req, 'body_text', None) or ''
            if raw:
                body = json.loads(raw)
        except Exception:
            body = {}

    headers = getattr(context.req, 'headers', {}) or {}
    user_id = body.get("userId") or headers.get("x-appwrite-user-id")
    topic = body.get("topic", "an update relevant to my professional audience")

    if not user_id:
        return context.res.json({"error": "Missing userId"}, 400)

    db = _ensure_db()

    database_id = _get_env("APPWRITE_DATABASE_ID")
    posts_col = _get_env("APPWRITE_COLLECTION_CONTENT_POSTS")

    prompt = f"Generate a concise, professional LinkedIn post about {topic}. Keep it under 120 words."
    content = _generate_text(prompt)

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
