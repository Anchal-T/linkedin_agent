from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
from datetime import datetime
import uuid

# LLM: Google Gemini via LangChain
_use_llm = False
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.prompts import ChatPromptTemplate
    _use_llm = True
except Exception:
    _use_llm = False

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend connections

# In-memory storage (replace with actual database in production)
users = {}
profiles = {}
posts = {}

def _get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)

def _generate_with_gemini(prompt: str) -> str:
    if not _use_llm:
        return ""
    # Ensure GOOGLE_API_KEY is available to the integration
    google_key = _get_env("GOOGLE_API_KEY")
    if google_key and not os.environ.get("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = google_key

    try:
        llm = ChatGoogleGenerativeAI(
            model=_get_env("GEMINI_MODEL", "gemini-2.5-flash"),
            temperature=float(_get_env("GEN_TEMPERATURE", "0.7")),
            max_tokens=int(_get_env("GEN_MAX_TOKENS", "256")),
        )
        tpl = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful LinkedIn content assistant."),
            ("user", "{prompt}")
        ])
        chain = tpl | llm
        res = chain.invoke({"prompt": prompt})
        return res.content.strip()
    except Exception as e:
        print(f"Error generating with Gemini: {e}")
        return ""

def _generate_text(prompt: str) -> str:
    text = _generate_with_gemini(prompt)
    if not text:
        text = f"[Draft]\n{prompt}\n\nHere are some insights and a concise post about the topic."
    return text

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "timestamp": datetime.utcnow().isoformat()})

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Simple mock authentication"""
    data = request.get_json() or {}
    email = data.get('email', 'user@example.com')
    user_id = str(uuid.uuid4())
    
    user = {
        "$id": user_id,
        "email": email,
        "name": data.get('name', 'Test User'),
        "created_at": datetime.utcnow().isoformat() + "Z"
    }
    
    users[user_id] = user
    return jsonify(user)

@app.route('/api/sync-profile', methods=['POST'])
def sync_profile():
    """Sync user profile data"""
    data = request.get_json() or {}
    user_id = data.get("userId") or request.headers.get("x-user-id")
    
    if not user_id:
        return jsonify({"error": "Missing userId"}), 400
    
    work_history = data.get("work_history", "")
    skills = data.get("skills", [])
    interests = data.get("interests", [])
    brand_voice = data.get("brand_voice_preferences", "")
    
    profile = {
        "$id": user_id,
        "user_id": user_id,
        "work_history": work_history,
        "skills": skills,
        "interests": interests,
        "brand_voice_preferences": brand_voice,
        "updated_at": datetime.utcnow().isoformat() + "Z"
    }
    
    profiles[user_id] = profile
    
    return jsonify({
        "profileId": profile["$id"],
        "ok": True,
    })

@app.route('/api/generate-post', methods=['POST'])
def generate_post():
    """Generate a LinkedIn post"""
    data = request.get_json() or {}
    user_id = data.get("userId") or request.headers.get("x-user-id")
    topic = data.get("topic", "an update relevant to my professional audience")
    tone = data.get("tone", "professional")
    length = data.get("length", "short")
    
    if not user_id:
        return jsonify({"error": "Missing userId"}), 400
    
    # Build prompt based on tone and length
    length_guidance = {
        "short": "Keep it under 120 words",
        "medium": "Keep it under 200 words", 
        "long": "Keep it under 300 words"
    }.get(length, "Keep it under 120 words")
    
    tone_guidance = {
        "professional": "professional and engaging",
        "casual": "conversational and friendly",
        "thought-leadership": "insightful and thought-provoking"
    }.get(tone, "professional")
    
    prompt = f"Generate a concise, {tone_guidance} LinkedIn post about {topic}. {length_guidance}. Make it engaging and include relevant insights."
    content = _generate_text(prompt)
    
    post_id = str(uuid.uuid4())
    doc_data = {
        "$id": post_id,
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
    
    posts[post_id] = doc_data
    
    return jsonify({
        "postId": doc_data["$id"],
        "content": doc_data.get("content_body", ""),
        "status": doc_data.get("status", "draft"),
    })

@app.route('/api/publish-post', methods=['POST'])
def publish_post():
    """Publish a LinkedIn post"""
    data = request.get_json() or {}
    post_id = data.get("postId")
    user_id = data.get("userId") or request.headers.get("x-user-id")
    
    if not post_id or not user_id:
        return jsonify({"error": "Missing postId or userId"}), 400
    
    if post_id not in posts:
        return jsonify({"error": "Post not found"}), 404
    
    # TODO: Integrate LinkedIn API. For now, mark as posted and timestamp.
    posts[post_id].update({
        "status": "posted",
        "posted_at": datetime.utcnow().isoformat() + "Z",
    })
    
    updated = posts[post_id]
    
    return jsonify({
        "postId": updated["$id"],
        "status": updated.get("status", "posted"),
        "posted_at": updated.get("posted_at"),
    })

@app.route('/api/posts', methods=['GET'])
def get_posts():
    """Get all posts for a user"""
    user_id = request.headers.get("x-user-id") or request.args.get("userId")
    
    if not user_id:
        return jsonify({"error": "Missing userId"}), 400
    
    user_posts = [post for post in posts.values() if post["user_id"] == user_id]
    return jsonify({"posts": user_posts})

@app.route('/api/posts/<post_id>', methods=['GET'])
def get_post(post_id):
    """Get a specific post"""
    if post_id not in posts:
        return jsonify({"error": "Post not found"}), 404
    
    return jsonify(posts[post_id])

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'false').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)
