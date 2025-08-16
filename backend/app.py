from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
from datetime import datetime, timedelta
import uuid
import requests
import threading
import time
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

# LLM: Google Gemini via LangChain
_use_llm = False
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import StrOutputParser
    _use_llm = True
except Exception:
    _use_llm = False

# News API
_use_news = False
try:
    from newsapi import NewsApiClient
    _use_news = True
except Exception:
    _use_news = False

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend connections

# In-memory storage (replace with actual database in production)
users = {}
profiles = {}
posts = {}
analytics = {}

# Initialize scheduler
scheduler = BackgroundScheduler()
scheduler.start()

def _get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)

def _get_industry_news(industry: str, limit: int = 3) -> list:
    """Fetch recent news for a specific industry"""
    if not _use_news:
        return []
    
    try:
        news_api_key = _get_env("NEWS_API_KEY")
        if not news_api_key:
            return []
        
        newsapi = NewsApiClient(api_key=news_api_key)
        
        # Search for industry-related news
        articles = newsapi.get_everything(
            q=industry,
            language='en',
            sort_by='publishedAt',
            page_size=limit,
            from_param=(datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        )
        
        return articles.get('articles', [])[:limit]
    except Exception as e:
        print(f"Error fetching news: {e}")
        return []

def _web_search(query: str, limit: int = 3) -> list:
    """Simple web search using DuckDuckGo or similar"""
    # For now, return mock data. In production, integrate with SerpAPI or similar
    return [
        {
            "title": f"Article about {query}",
            "snippet": f"Recent insights and trends related to {query} in the industry.",
            "url": "https://example.com"
        }
    ]

def _generate_hashtags(content: str, industry: str = "") -> list:
    """Generate relevant hashtags for content"""
    hashtag_prompt = f"""
    Generate 5-8 relevant LinkedIn hashtags for this content:
    
    Content: {content}
    Industry: {industry}
    
    Return only the hashtags as a comma-separated list (without # symbols).
    Focus on trending and professional hashtags that would increase engagement.
    """
    
    hashtags_text = _generate_with_gemini(hashtag_prompt)
    if not hashtags_text:
        return ["linkedin", "professional", "networking"]
    
    # Parse hashtags from response
    hashtags = [tag.strip().replace('#', '') for tag in hashtags_text.split(',')]
    return [tag for tag in hashtags if tag and len(tag) > 2][:8]

def _analyze_brand_voice(profile_data: dict) -> str:
    """Analyze user profile to determine brand voice"""
    work_history = profile_data.get('work_history', '')
    skills = profile_data.get('skills', [])
    interests = profile_data.get('interests', [])
    brand_prefs = profile_data.get('brand_voice_preferences', '')
    
    if brand_prefs:
        return brand_prefs
    
    # Generate brand voice based on profile
    voice_prompt = f"""
    Based on this professional profile, describe the ideal brand voice for LinkedIn posts:
    
    Work History: {work_history}
    Skills: {', '.join(skills)}
    Interests: {', '.join(interests)}
    
    Describe the tone, style, and personality this person should use in their LinkedIn posts.
    Keep it concise (2-3 sentences).
    """
    
    return _generate_with_gemini(voice_prompt) or "Professional, engaging, and authentic"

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
            max_tokens=int(_get_env("GEN_MAX_TOKENS", "512")),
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

def _generate_enhanced_content(user_id: str, topic: str, tone: str, length: str, include_research: bool = False) -> dict:
    """Enhanced content generation with research and brand voice"""
    
    # Get user profile for brand voice
    profile = profiles.get(user_id, {})
    brand_voice = _analyze_brand_voice(profile)
    
    # Get research if requested
    research_context = ""
    news_articles = []
    if include_research:
        # Try to extract industry from profile or topic
        industry = topic if len(topic.split()) <= 3 else "technology"
        skills = profile.get('skills', [])
        if skills:
            industry = skills[0]  # Use first skill as industry proxy
        
        news_articles = _get_industry_news(industry, 3)
        if news_articles:
            research_context = "\nRecent industry insights:\n"
            for article in news_articles:
                research_context += f"- {article['title']}: {article.get('description', '')[:100]}...\n"
    
    # Build enhanced prompt
    length_guidance = {
        "short": "Keep it under 150 words",
        "medium": "Keep it under 250 words", 
        "long": "Keep it under 400 words"
    }.get(length, "Keep it under 150 words")
    
    tone_guidance = {
        "professional": "professional and authoritative",
        "casual": "conversational and approachable",
        "thought-leadership": "insightful and thought-provoking",
        "storytelling": "narrative-driven and engaging"
    }.get(tone, "professional")
    
    prompt = f"""
    Create a compelling LinkedIn post about: {topic}
    
    Brand Voice Guidelines: {brand_voice}
    Tone: {tone_guidance}
    Length: {length_guidance}
    
    {research_context}
    
    Requirements:
    - Make it engaging and likely to generate comments/discussions
    - Include a clear call-to-action or question for engagement
    - Use professional language appropriate for LinkedIn
    - Focus on providing value to the audience
    - Don't include hashtags in the main content (they'll be added separately)
    
    Write only the post content, nothing else.
    """
    
    content = _generate_with_gemini(prompt)
    if not content:
        content = f"Excited to share insights about {topic}. What are your thoughts on this trend?"
    
    # Generate hashtags
    industry = profile.get('skills', ['professional'])[0] if profile.get('skills') else 'professional'
    hashtags = _generate_hashtags(content, industry)
    
    return {
        'content': content,
        'hashtags': hashtags,
        'research_used': len(news_articles) > 0,
        'brand_voice_applied': bool(brand_voice)
    }

# Scheduling functions
def _schedule_post(post_id: str, scheduled_time: datetime):
    """Schedule a post to be published later"""
    def publish_scheduled_post():
        if post_id in posts and posts[post_id]['status'] == 'scheduled':
            posts[post_id].update({
                'status': 'posted',
                'posted_at': datetime.utcnow().isoformat() + "Z"
            })
            # Store analytics placeholder
            analytics[f"{post_id}_initial"] = {
                'post_id': post_id,
                'likes_count': 0,
                'comments_count': 0,
                'shares_count': 0,
                'reach': 0,
                'fetched_at': datetime.utcnow().isoformat() + "Z"
            }
    
    scheduler.add_job(
        func=publish_scheduled_post,
        trigger='date',
        run_date=scheduled_time,
        id=f"post_{post_id}"
    )

def _generate_mock_analytics(post_id: str) -> dict:
    """Generate mock analytics data for demonstration"""
    import random
    
    # Simulate engagement based on post age
    post = posts.get(post_id)
    if not post or post['status'] != 'posted':
        return {
            'likes_count': 0,
            'comments_count': 0,
            'shares_count': 0,
            'reach': 0
        }
    
    # Mock engagement that grows over time
    posted_at = datetime.fromisoformat(post['posted_at'].replace('Z', ''))
    hours_since_post = (datetime.utcnow() - posted_at).total_seconds() / 3600
    
    base_reach = random.randint(100, 500)
    reach = int(base_reach * (1 + hours_since_post * 0.1))
    likes = int(reach * random.uniform(0.02, 0.08))
    comments = int(likes * random.uniform(0.05, 0.15))
    shares = int(likes * random.uniform(0.01, 0.05))
    
    return {
        'likes_count': likes,
        'comments_count': comments,
        'shares_count': shares,
        'reach': reach
    }

def _fetch_analytics_job():
    """Background job to fetch analytics for posted content"""
    for post_id, post in posts.items():
        if post['status'] == 'posted':
            mock_data = _generate_mock_analytics(post_id)
            analytics[f"{post_id}_{int(time.time())}"] = {
                'post_id': post_id,
                **mock_data,
                'fetched_at': datetime.utcnow().isoformat() + "Z"
            }

# Schedule analytics fetching every 30 minutes
scheduler.add_job(
    func=_fetch_analytics_job,
    trigger=IntervalTrigger(minutes=30),
    id='fetch_analytics',
    replace_existing=True
)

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
    """Generate a LinkedIn post with enhanced AI"""
    data = request.get_json() or {}
    user_id = data.get("userId") or request.headers.get("x-user-id")
    topic = data.get("topic", "an update relevant to my professional audience")
    tone = data.get("tone", "professional")
    length = data.get("length", "short")
    include_research = data.get("includeResearch", False)
    
    if not user_id:
        return jsonify({"error": "Missing userId"}), 400
    
    # Use enhanced content generation
    result = _generate_enhanced_content(user_id, topic, tone, length, include_research)
    
    post_id = str(uuid.uuid4())
    doc_data = {
        "$id": post_id,
        "user_id": user_id,
        "post_type": "text",
        "content_body": result['content'],
        "hashtags": result['hashtags'],
        "status": "draft",
        "scheduled_at": None,
        "posted_at": None,
        "linkedin_post_urn": "",
        "created_at": datetime.utcnow().isoformat() + "Z",
        "metadata": {
            "research_used": result['research_used'],
            "brand_voice_applied": result['brand_voice_applied'],
            "tone": tone,
            "length": length
        }
    }
    
    posts[post_id] = doc_data
    
    return jsonify({
        "postId": doc_data["$id"],
        "content": doc_data.get("content_body", ""),
        "hashtags": doc_data.get("hashtags", []),
        "status": doc_data.get("status", "draft"),
        "metadata": doc_data.get("metadata", {})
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
    
    # Initialize analytics
    analytics[f"{post_id}_initial"] = {
        'post_id': post_id,
        'likes_count': 0,
        'comments_count': 0,
        'shares_count': 0,
        'reach': 0,
        'fetched_at': datetime.utcnow().isoformat() + "Z"
    }
    
    updated = posts[post_id]
    
    return jsonify({
        "postId": updated["$id"],
        "status": updated.get("status", "posted"),
        "posted_at": updated.get("posted_at"),
    })

@app.route('/api/schedule-post', methods=['POST'])
def schedule_post():
    """Schedule a post for later publishing"""
    data = request.get_json() or {}
    post_id = data.get("postId")
    scheduled_at = data.get("scheduledAt")  # ISO format
    user_id = data.get("userId") or request.headers.get("x-user-id")
    
    if not post_id or not scheduled_at or not user_id:
        return jsonify({"error": "Missing postId, scheduledAt, or userId"}), 400
    
    if post_id not in posts:
        return jsonify({"error": "Post not found"}), 404
    
    try:
        scheduled_time = datetime.fromisoformat(scheduled_at.replace('Z', ''))
        
        # Update post status
        posts[post_id].update({
            "status": "scheduled",
            "scheduled_at": scheduled_at
        })
        
        # Schedule the job
        _schedule_post(post_id, scheduled_time)
        
        return jsonify({
            "postId": post_id,
            "status": "scheduled",
            "scheduled_at": scheduled_at
        })
    except Exception as e:
        return jsonify({"error": f"Invalid date format: {str(e)}"}), 400

@app.route('/api/generate-ab-post', methods=['POST'])
def generate_ab_post():
    """Generate two post variations for A/B testing"""
    data = request.get_json() or {}
    user_id = data.get("userId") or request.headers.get("x-user-id")
    topic = data.get("topic", "an update relevant to my professional audience")
    
    if not user_id:
        return jsonify({"error": "Missing userId"}), 400
    
    # Generate two variations with different approaches
    variant_a = _generate_enhanced_content(user_id, topic, "professional", "short", False)
    variant_b = _generate_enhanced_content(user_id, topic, "storytelling", "medium", True)
    
    # Create two post documents
    post_a_id = str(uuid.uuid4())
    post_b_id = str(uuid.uuid4())
    
    base_time = datetime.utcnow().isoformat() + "Z"
    
    post_a = {
        "$id": post_a_id,
        "user_id": user_id,
        "post_type": "text",
        "content_body": variant_a['content'],
        "hashtags": variant_a['hashtags'],
        "status": "draft",
        "scheduled_at": None,
        "posted_at": None,
        "linkedin_post_urn": "",
        "created_at": base_time,
        "ab_test": {
            "test_id": f"ab_{int(time.time())}",
            "variant": "A",
            "partner_post_id": post_b_id
        },
        "metadata": {
            "research_used": variant_a['research_used'],
            "brand_voice_applied": variant_a['brand_voice_applied'],
            "tone": "professional",
            "length": "short"
        }
    }
    
    post_b = {
        "$id": post_b_id,
        "user_id": user_id,
        "post_type": "text",
        "content_body": variant_b['content'],
        "hashtags": variant_b['hashtags'],
        "status": "draft",
        "scheduled_at": None,
        "posted_at": None,
        "linkedin_post_urn": "",
        "created_at": base_time,
        "ab_test": {
            "test_id": f"ab_{int(time.time())}",
            "variant": "B",
            "partner_post_id": post_a_id
        },
        "metadata": {
            "research_used": variant_b['research_used'],
            "brand_voice_applied": variant_b['brand_voice_applied'],
            "tone": "storytelling",
            "length": "medium"
        }
    }
    
    posts[post_a_id] = post_a
    posts[post_b_id] = post_b
    
    return jsonify({
        "testId": post_a["ab_test"]["test_id"],
        "variantA": {
            "postId": post_a_id,
            "content": post_a["content_body"],
            "hashtags": post_a["hashtags"],
            "metadata": post_a["metadata"]
        },
        "variantB": {
            "postId": post_b_id,
            "content": post_b["content_body"],
            "hashtags": post_b["hashtags"],
            "metadata": post_b["metadata"]
        }
    })

@app.route('/api/analytics/<post_id>', methods=['GET'])
def get_post_analytics(post_id):
    """Get analytics for a specific post"""
    if post_id not in posts:
        return jsonify({"error": "Post not found"}), 404
    
    # Get all analytics data for this post
    post_analytics = [
        data for key, data in analytics.items() 
        if data['post_id'] == post_id
    ]
    
    # Sort by fetched_at
    post_analytics.sort(key=lambda x: x['fetched_at'])
    
    # Get latest analytics or generate if none exist
    if not post_analytics and posts[post_id]['status'] == 'posted':
        latest = _generate_mock_analytics(post_id)
        analytics[f"{post_id}_{int(time.time())}"] = {
            'post_id': post_id,
            **latest,
            'fetched_at': datetime.utcnow().isoformat() + "Z"
        }
        post_analytics = [analytics[f"{post_id}_{int(time.time())}"]]
    
    return jsonify({
        "postId": post_id,
        "analytics": post_analytics,
        "latest": post_analytics[-1] if post_analytics else None
    })

@app.route('/api/analytics', methods=['GET'])
def get_user_analytics():
    """Get analytics dashboard data for a user"""
    user_id = request.headers.get("x-user-id") or request.args.get("userId")
    
    if not user_id:
        return jsonify({"error": "Missing userId"}), 400
    
    # Get all user posts
    user_posts = [post for post in posts.values() if post["user_id"] == user_id]
    posted_posts = [post for post in user_posts if post["status"] == "posted"]
    
    # Aggregate analytics
    total_posts = len(posted_posts)
    total_likes = 0
    total_comments = 0
    total_shares = 0
    total_reach = 0
    
    post_performance = []
    
    for post in posted_posts:
        post_id = post["$id"]
        latest_analytics = None
        
        # Find latest analytics for this post
        for key, data in analytics.items():
            if data['post_id'] == post_id:
                if not latest_analytics or data['fetched_at'] > latest_analytics['fetched_at']:
                    latest_analytics = data
        
        if not latest_analytics:
            latest_analytics = _generate_mock_analytics(post_id)
            analytics[f"{post_id}_{int(time.time())}"] = {
                'post_id': post_id,
                **latest_analytics,
                'fetched_at': datetime.utcnow().isoformat() + "Z"
            }
        
        total_likes += latest_analytics['likes_count']
        total_comments += latest_analytics['comments_count']
        total_shares += latest_analytics['shares_count']
        total_reach += latest_analytics['reach']
        
        post_performance.append({
            "postId": post_id,
            "content_preview": post["content_body"][:100] + "...",
            "posted_at": post["posted_at"],
            "analytics": latest_analytics
        })
    
    # Sort by posted date
    post_performance.sort(key=lambda x: x['posted_at'], reverse=True)
    
    return jsonify({
        "summary": {
            "total_posts": total_posts,
            "total_likes": total_likes,
            "total_comments": total_comments,
            "total_shares": total_shares,
            "total_reach": total_reach,
            "avg_engagement": (total_likes + total_comments + total_shares) / max(total_reach, 1) * 100
        },
        "posts": post_performance[:10]  # Limit to 10 most recent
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
