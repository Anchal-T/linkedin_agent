from flask import Flask, request, jsonify, g
from flask_cors import CORS
import os
import time
from datetime import datetime, timedelta
from contextlib import contextmanager
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

# Import production-ready components
from .config import config
from .logging_config import setup_logging, get_logger, log_request_info, log_error
from .security import (
    require_auth, require_rate_limit, validate_request_data,
    add_security_headers, ValidationError, AuthenticationError,
    generate_jwt_token
)
from .models import (
    create_tables, get_db_session, User, Post, Profile, Analytics,
    UserRepository, PostRepository
)
from .services import ServiceFactory

# Setup logging
setup_logging()
logger = get_logger(__name__)

# Initialize Flask app
app = Flask(__name__)

# Configuration
app.config['SECRET_KEY'] = config.security.secret_key
app.config['MAX_CONTENT_LENGTH'] = config.security.max_content_length

# CORS configuration
CORS(app, origins=config.security.cors_origins)

# Initialize database
create_tables()

# Initialize scheduler
scheduler = BackgroundScheduler()
scheduler.start()

# Service instances
content_service = ServiceFactory.get_content_service()
analytics_service = ServiceFactory.get_analytics_service()

# Middleware
@app.before_request
def before_request():
    """Pre-request processing"""
    g.start_time = time.time()
    
    # Log request
    logger.debug(f"Request: {request.method} {request.url}")

@app.after_request
def after_request(response):
    """Post-request processing"""
    # Add security headers
    response = add_security_headers(response)
    
    # Log request completion
    response_time = time.time() - g.get('start_time', time.time())
    log_request_info(request, response.status_code, response_time)
    
    return response

@app.errorhandler(ValidationError)
def handle_validation_error(error):
    """Handle validation errors"""
    logger.warning(f"Validation error: {error}")
    return jsonify({"error": str(error)}), 400

@app.errorhandler(AuthenticationError)
def handle_auth_error(error):
    """Handle authentication errors"""
    logger.warning(f"Authentication error: {error}")
    return jsonify({"error": "Authentication failed"}), 401

@app.errorhandler(Exception)
def handle_general_error(error):
    """Handle general errors"""
    log_error(error, {"url": request.url, "method": request.method})
    
    if config.debug:
        return jsonify({"error": str(error)}), 500
    else:
        return jsonify({"error": "Internal server error"}), 500

# Health check and monitoring endpoints
@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
        "environment": config.environment
    })

@app.route('/health/detailed')
def detailed_health_check():
    """Detailed health check with dependencies"""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
        "environment": config.environment,
        "dependencies": {
            "database": "healthy",
            "llm_service": "healthy" if content_service.llm_service.enabled else "unavailable",
            "news_service": "healthy" if content_service.news_service.enabled else "unavailable"
        }
    }
    
    # Check database connection
    try:
        with get_db_session() as session:
            session.execute("SELECT 1")
    except Exception as e:
        health_status["dependencies"]["database"] = "unhealthy"
        health_status["status"] = "degraded"
        logger.error(f"Database health check failed: {e}")
    
    status_code = 200 if health_status["status"] == "healthy" else 503
    return jsonify(health_status), status_code

@app.route('/metrics')
def metrics():
    """Basic metrics endpoint"""
    # In production, this would integrate with Prometheus or similar
    return jsonify({
        "requests_total": "N/A",  # Would track this in production
        "response_time_avg": "N/A",
        "error_rate": "N/A",
        "active_users": "N/A"
    })

# Authentication endpoints
@app.route('/api/auth/login', methods=['POST'])
@validate_request_data({
    "required": ["email"],
    "fields": {
        "email": {"type": "string", "length": {"min": 5, "max": 100}},
        "password": {"type": "string", "length": {"min": 1, "max": 100}}
    }
})
@require_rate_limit("10/minute")
def login():
    """User login endpoint"""
    data = g.validated_data
    
    try:
        with get_db_session() as session:
            user_repo = UserRepository(session)
            user = user_repo.get_by_email(data["email"])
            
            if not user:
                # For demo purposes, create user if not exists
                user = user_repo.create(
                    email=data["email"],
                    name=data.get("name", data["email"].split("@")[0])
                )
                logger.info(f"Created new user: {user.id}")
            
            # Generate JWT token
            token = generate_jwt_token(user.id)
            
            return jsonify({
                "token": token,
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "name": user.name
                }
            })
            
    except Exception as e:
        log_error(e, {"action": "login", "email": data["email"]})
        return jsonify({"error": "Login failed"}), 500

# Content generation endpoints
@app.route('/api/generate', methods=['POST'])
@require_auth
@validate_request_data({
    "required": ["topic", "tone", "length"],
    "fields": {
        "topic": {"type": "string", "length": {"min": 1, "max": 200}},
        "tone": {"type": "string"},
        "length": {"type": "string"},
        "includeResearch": {"type": "boolean"}
    }
})
@require_rate_limit("20/hour")
def generate_content():
    """Generate LinkedIn content"""
    data = g.validated_data
    user_id = g.current_user_id
    
    try:
        with get_db_session() as session:
            result = content_service.generate_enhanced_content(
                user_id=user_id,
                topic=data["topic"],
                tone=data["tone"],
                length=data["length"],
                include_research=data.get("includeResearch", False),
                session=session
            )
            
            logger.info(f"Content generated for user {user_id}")
            return jsonify(result)
            
    except Exception as e:
        log_error(e, {"action": "generate_content", "user_id": user_id})
        return jsonify({"error": "Content generation failed"}), 500

@app.route('/api/generate/ab-test', methods=['POST'])
@require_auth
@validate_request_data({
    "required": ["topic", "tone", "length"],
    "fields": {
        "topic": {"type": "string", "length": {"min": 1, "max": 200}},
        "tone": {"type": "string"},
        "length": {"type": "string"},
        "includeResearch": {"type": "boolean"}
    }
})
@require_rate_limit("10/hour")
def generate_ab_test():
    """Generate A/B test variants"""
    data = g.validated_data
    user_id = g.current_user_id
    
    try:
        with get_db_session() as session:
            result = content_service.generate_ab_test_variants(
                user_id=user_id,
                topic=data["topic"],
                tone=data["tone"],
                length=data["length"],
                include_research=data.get("includeResearch", False),
                session=session
            )
            
            logger.info(f"A/B test variants generated for user {user_id}")
            return jsonify(result)
            
    except Exception as e:
        log_error(e, {"action": "generate_ab_test", "user_id": user_id})
        return jsonify({"error": "A/B test generation failed"}), 500

# Post management endpoints
@app.route('/api/posts', methods=['POST'])
@require_auth
@validate_request_data({
    "required": ["content"],
    "fields": {
        "content": {"type": "string", "length": {"min": 1, "max": 3000}},
        "hashtags": {"type": "list"},
        "scheduledFor": {"type": "string"},
        "isABTest": {"type": "boolean"},
        "variant": {"type": "string"},
        "abTestGroupId": {"type": "string"}
    }
})
def create_post():
    """Create new post"""
    data = g.validated_data
    user_id = g.current_user_id
    
    try:
        with get_db_session() as session:
            post_repo = PostRepository(session)
            
            # Parse scheduled time if provided
            scheduled_for = None
            if data.get("scheduledFor"):
                scheduled_for = datetime.fromisoformat(data["scheduledFor"].replace("Z", "+00:00"))
            
            post = post_repo.create(
                user_id=user_id,
                content_body=data["content"],
                hashtags=data.get("hashtags", []),
                scheduled_for=scheduled_for,
                status="scheduled" if scheduled_for else "draft",
                is_ab_test=data.get("isABTest", False),
                ab_test_variant=data.get("variant"),
                ab_test_group_id=data.get("abTestGroupId")
            )
            
            logger.info(f"Post created: {post.id}")
            return jsonify({
                "postId": post.id,
                "status": post.status,
                "scheduledFor": post.scheduled_for.isoformat() if post.scheduled_for else None
            })
            
    except Exception as e:
        log_error(e, {"action": "create_post", "user_id": user_id})
        return jsonify({"error": "Failed to create post"}), 500

@app.route('/api/posts', methods=['GET'])
@require_auth
def get_user_posts():
    """Get user's posts"""
    user_id = g.current_user_id
    
    try:
        with get_db_session() as session:
            post_repo = PostRepository(session)
            posts = post_repo.get_by_user(user_id)
            
            return jsonify({
                "posts": [
                    {
                        "id": post.id,
                        "content_body": post.content_body,
                        "hashtags": post.hashtags,
                        "status": post.status,
                        "scheduled_for": post.scheduled_for.isoformat() if post.scheduled_for else None,
                        "posted_at": post.posted_at.isoformat() if post.posted_at else None,
                        "created_at": post.created_at.isoformat(),
                        "is_ab_test": post.is_ab_test,
                        "ab_test_variant": post.ab_test_variant
                    }
                    for post in posts
                ]
            })
            
    except Exception as e:
        log_error(e, {"action": "get_posts", "user_id": user_id})
        return jsonify({"error": "Failed to get posts"}), 500

@app.route('/api/posts/<post_id>', methods=['PUT'])
@require_auth
@validate_request_data({
    "fields": {
        "content": {"type": "string", "length": {"min": 1, "max": 3000}},
        "hashtags": {"type": "list"},
        "scheduledFor": {"type": "string"}
    }
})
def update_post(post_id):
    """Update post"""
    data = g.validated_data
    user_id = g.current_user_id
    
    try:
        with get_db_session() as session:
            post_repo = PostRepository(session)
            post = post_repo.get_by_id(post_id)
            
            if not post or post.user_id != user_id:
                return jsonify({"error": "Post not found"}), 404
            
            if post.status == "posted":
                return jsonify({"error": "Cannot edit published post"}), 400
            
            # Update fields
            if "content" in data:
                post.content_body = data["content"]
            if "hashtags" in data:
                post.hashtags = data["hashtags"]
            if "scheduledFor" in data:
                post.scheduled_for = datetime.fromisoformat(data["scheduledFor"].replace("Z", "+00:00"))
                post.status = "scheduled"
            
            post.updated_at = datetime.utcnow()
            
            logger.info(f"Post updated: {post_id}")
            return jsonify({"message": "Post updated successfully"})
            
    except Exception as e:
        log_error(e, {"action": "update_post", "user_id": user_id, "post_id": post_id})
        return jsonify({"error": "Failed to update post"}), 500

@app.route('/api/posts/<post_id>/publish', methods=['POST'])
@require_auth
def publish_post(post_id):
    """Publish post immediately"""
    user_id = g.current_user_id
    
    try:
        with get_db_session() as session:
            post_repo = PostRepository(session)
            post = post_repo.get_by_id(post_id)
            
            if not post or post.user_id != user_id:
                return jsonify({"error": "Post not found"}), 404
            
            if post.status == "posted":
                return jsonify({"error": "Post already published"}), 400
            
            # TODO: Integrate with LinkedIn API for actual publishing
            # For now, just mark as posted
            post_repo.update_status(
                post_id,
                "posted",
                posted_at=datetime.utcnow(),
                linkedin_urn=f"urn:li:share:{post_id}"  # Mock URN
            )
            
            logger.info(f"Post published: {post_id}")
            return jsonify({
                "message": "Post published successfully",
                "linkedinUrn": f"urn:li:share:{post_id}"
            })
            
    except Exception as e:
        log_error(e, {"action": "publish_post", "user_id": user_id, "post_id": post_id})
        return jsonify({"error": "Failed to publish post"}), 500
    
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
# Analytics endpoints
@app.route('/api/analytics', methods=['GET'])
@require_auth
def get_analytics():
    """Get user analytics"""
    user_id = g.current_user_id
    
    # Parse date parameters
    from_date_str = request.args.get("from", (datetime.utcnow() - timedelta(days=30)).isoformat())
    to_date_str = request.args.get("to", datetime.utcnow().isoformat())
    
    try:
        from_date = datetime.fromisoformat(from_date_str.replace("Z", "+00:00"))
        to_date = datetime.fromisoformat(to_date_str.replace("Z", "+00:00"))
    except ValueError:
        return jsonify({"error": "Invalid date format"}), 400
    
    try:
        with get_db_session() as session:
            result = analytics_service.calculate_user_analytics(
                user_id, from_date, to_date, session
            )
            
            return jsonify(result)
            
    except Exception as e:
        log_error(e, {"action": "get_analytics", "user_id": user_id})
        return jsonify({"error": "Failed to get analytics"}), 500

# Background tasks
def publish_scheduled_posts():
    """Background task to publish scheduled posts"""
    try:
        with get_db_session() as session:
            post_repo = PostRepository(session)
            due_posts = post_repo.get_scheduled_posts(datetime.utcnow())
            
            for post in due_posts:
                try:
                    # TODO: Integrate with LinkedIn API
                    post_repo.update_status(
                        post.id,
                        "posted",
                        posted_at=datetime.utcnow(),
                        linkedin_urn=f"urn:li:share:{post.id}"
                    )
                    logger.info(f"Published scheduled post: {post.id}")
                    
                except Exception as e:
                    post_repo.update_status(
                        post.id,
                        "failed",
                        publish_error=str(e)
                    )
                    log_error(e, {"action": "publish_scheduled", "post_id": post.id})
                    
    except Exception as e:
        log_error(e, {"action": "publish_scheduled_posts"})

# Schedule background tasks
scheduler.add_job(
    func=publish_scheduled_posts,
    trigger=IntervalTrigger(minutes=5),
    id='publish_scheduled_posts',
    name='Publish scheduled posts',
    replace_existing=True
)

# Application factory
def create_app(config_name=None):
    """Application factory"""
    return app

if __name__ == '__main__':
    logger.info(f"Starting LinkedIn Agent on {config.host}:{config.port}")
    logger.info(f"Environment: {config.environment}")
    
    try:
        app.run(
            host=config.host,
            port=config.port,
            debug=config.debug
        )
    except KeyboardInterrupt:
        logger.info("Application shutting down...")
    except Exception as e:
        log_error(e, {"action": "app_startup"})
        raise
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)
