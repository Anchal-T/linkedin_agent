"""
Service layer for LinkedIn Agent business logic
"""
import json
import time
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import requests
from sqlalchemy.orm import Session

from .config import config
from .models import User, Post, Profile, Analytics, PostRepository, UserRepository
from .logging_config import get_logger
from .security import ValidationError

logger = get_logger(__name__)

# LLM Service
class LLMService:
    """Service for LLM operations"""
    
    def __init__(self):
        self.enabled = config.llm.google_api_key is not None
        self.client = None
        
        if self.enabled:
            try:
                from langchain_google_genai import ChatGoogleGenerativeAI
                from langchain_core.prompts import ChatPromptTemplate
                from langchain_core.output_parsers import StrOutputParser
                
                self.client = ChatGoogleGenerativeAI(
                    model=config.llm.model_name,
                    google_api_key=config.llm.google_api_key,
                    temperature=config.llm.temperature,
                    max_output_tokens=config.llm.max_tokens
                )
                self.prompt_template = ChatPromptTemplate.from_template("{prompt}")
                self.parser = StrOutputParser()
                
                logger.info("LLM service initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize LLM service: {e}")
                self.enabled = False
    
    def generate_content(self, prompt: str) -> str:
        """Generate content using LLM"""
        if not self.enabled:
            logger.warning("LLM service not available, returning fallback content")
            return self._generate_fallback_content(prompt)
        
        try:
            chain = self.prompt_template | self.client | self.parser
            result = chain.invoke({"prompt": prompt})
            
            logger.info("Content generated successfully")
            return result.strip()
            
        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            return self._generate_fallback_content(prompt)
    
    def _generate_fallback_content(self, prompt: str) -> str:
        """Generate fallback content when LLM is unavailable"""
        return f"""🚀 Exciting developments ahead!

I've been thinking about the latest trends and wanted to share some insights with my network.

{prompt[:200]}...

What are your thoughts on this? I'd love to hear your perspective in the comments!

#Innovation #Growth #Future"""

# News Service
class NewsService:
    """Service for fetching industry news"""
    
    def __init__(self):
        self.enabled = config.news.enabled
        self.client = None
        
        if self.enabled:
            try:
                from newsapi import NewsApiClient
                self.client = NewsApiClient(api_key=config.news.api_key)
                logger.info("News service initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize news service: {e}")
                self.enabled = False
    
    def get_industry_news(self, industry: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Fetch recent news for industry"""
        if not self.enabled:
            return []
        
        try:
            # Map common industries to search terms
            search_terms = {
                "technology": "technology OR tech OR AI OR artificial intelligence",
                "marketing": "marketing OR advertising OR digital marketing",
                "finance": "finance OR fintech OR banking",
                "healthcare": "healthcare OR medical OR health tech",
                "education": "education OR edtech OR learning"
            }
            
            query = search_terms.get(industry.lower(), industry)
            
            articles = self.client.get_everything(
                q=query,
                language="en",
                sort_by="publishedAt",
                page_size=limit,
                domains="techcrunch.com,forbes.com,harvard.edu,medium.com"
            )
            
            return [
                {
                    "title": article["title"],
                    "description": article["description"],
                    "url": article["url"],
                    "published_at": article["publishedAt"],
                    "source": article["source"]["name"]
                }
                for article in articles.get("articles", [])
                if article["title"] and article["description"]
            ]
            
        except Exception as e:
            logger.error(f"Failed to fetch news: {e}")
            return []

# Content Generation Service
class ContentService:
    """Service for content generation and management"""
    
    def __init__(self, llm_service: LLMService, news_service: NewsService):
        self.llm_service = llm_service
        self.news_service = news_service
    
    def generate_enhanced_content(
        self,
        user_id: str,
        topic: str,
        tone: str,
        length: str,
        include_research: bool = False,
        session: Session = None
    ) -> Dict[str, Any]:
        """Generate enhanced LinkedIn content"""
        
        # Get user profile for brand voice
        profile = session.query(Profile).filter(Profile.user_id == user_id).first()
        brand_voice = self._analyze_brand_voice(profile) if profile else "professional and engaging"
        
        # Get research if requested
        research_context = ""
        news_articles = []
        if include_research:
            industry = self._extract_industry(topic, profile)
            news_articles = self.news_service.get_industry_news(industry, 3)
            
            if news_articles:
                research_context = "\nRecent industry insights:\n"
                for article in news_articles:
                    research_context += f"- {article['title']}: {article.get('description', '')[:100]}...\n"
        
        # Build enhanced prompt
        prompt = self._build_content_prompt(topic, tone, length, brand_voice, research_context)
        
        # Generate content
        content = self.llm_service.generate_content(prompt)
        
        # Generate hashtags
        hashtags = self._generate_hashtags(topic, content)
        
        # Calculate readability and engagement score
        metadata = self._analyze_content(content)
        
        return {
            "content": content,
            "hashtags": hashtags,
            "metadata": {
                **metadata,
                "research_included": include_research,
                "news_articles_count": len(news_articles),
                "brand_voice": brand_voice
            }
        }
    
    def generate_ab_test_variants(
        self,
        user_id: str,
        topic: str,
        tone: str,
        length: str,
        include_research: bool = False,
        session: Session = None
    ) -> Dict[str, Any]:
        """Generate A/B test variants"""
        
        # Generate variant A with original parameters
        variant_a = self.generate_enhanced_content(
            user_id, topic, tone, length, include_research, session
        )
        
        # Generate variant B with different approach
        alternative_tone = self._get_alternative_tone(tone)
        variant_b = self.generate_enhanced_content(
            user_id, topic, alternative_tone, length, include_research, session
        )
        
        return {
            "variant_a": {
                **variant_a,
                "variant": "A",
                "tone": tone
            },
            "variant_b": {
                **variant_b,
                "variant": "B", 
                "tone": alternative_tone
            }
        }
    
    def _analyze_brand_voice(self, profile: Profile) -> str:
        """Analyze user's brand voice from profile"""
        if not profile or not profile.brand_voice:
            return "professional and engaging"
        
        return profile.brand_voice.get("description", "professional and engaging")
    
    def _extract_industry(self, topic: str, profile: Profile) -> str:
        """Extract industry from topic and profile"""
        if profile and profile.industry:
            return profile.industry
        
        # Simple keyword matching
        tech_keywords = ["ai", "technology", "software", "data", "digital"]
        marketing_keywords = ["marketing", "brand", "advertising", "content"]
        
        topic_lower = topic.lower()
        
        if any(keyword in topic_lower for keyword in tech_keywords):
            return "technology"
        elif any(keyword in topic_lower for keyword in marketing_keywords):
            return "marketing"
        else:
            return "business"
    
    def _build_content_prompt(self, topic: str, tone: str, length: str, brand_voice: str, research_context: str) -> str:
        """Build content generation prompt"""
        
        length_guidance = {
            "short": "Keep it under 150 words, punchy and engaging",
            "medium": "Keep it around 200-250 words with good depth",
            "long": "Write a comprehensive post of 300-400 words with detailed insights"
        }.get(length, "Keep it under 150 words")
        
        tone_guidance = {
            "professional": "professional and authoritative",
            "casual": "conversational and approachable",
            "thought-leadership": "insightful and thought-provoking",
            "storytelling": "narrative-driven and engaging"
        }.get(tone, "professional")
        
        prompt = f"""
Create a compelling LinkedIn post about: {topic}

Brand Voice: {brand_voice}
Tone: {tone_guidance}
Length: {length_guidance}

{research_context}

Requirements:
- Start with an engaging hook
- Provide valuable insights or perspectives
- Include a clear call-to-action
- Use appropriate emojis sparingly
- Make it shareable and comment-worthy
- Avoid excessive hashtags in the main content

Write a post that would generate meaningful engagement and discussions.
"""
        return prompt
    
    def _generate_hashtags(self, topic: str, content: str) -> List[str]:
        """Generate relevant hashtags"""
        # Simple hashtag generation based on topic and content
        hashtags = []
        
        # Common professional hashtags
        base_hashtags = ["#LinkedIn", "#Professional", "#Career"]
        
        # Topic-specific hashtags
        topic_lower = topic.lower()
        content_lower = content.lower()
        
        hashtag_mapping = {
            "ai": ["#AI", "#ArtificialIntelligence", "#MachineLearning"],
            "technology": ["#Technology", "#Tech", "#Innovation"],
            "marketing": ["#Marketing", "#DigitalMarketing", "#BrandStrategy"],
            "leadership": ["#Leadership", "#Management", "#TeamBuilding"],
            "finance": ["#Finance", "#Fintech", "#Investment"],
            "healthcare": ["#Healthcare", "#HealthTech", "#MedicalInnovation"],
            "education": ["#Education", "#Learning", "#Development"]
        }
        
        for keyword, tags in hashtag_mapping.items():
            if keyword in topic_lower or keyword in content_lower:
                hashtags.extend(tags[:2])  # Add max 2 tags per category
        
        # Add trending hashtags
        trending = ["#Growth", "#Innovation", "#Future", "#Networking"]
        hashtags.extend(trending[:2])
        
        # Remove duplicates and limit to 8 hashtags
        unique_hashtags = list(dict.fromkeys(hashtags))[:8]
        
        return unique_hashtags
    
    def _analyze_content(self, content: str) -> Dict[str, Any]:
        """Analyze content for metadata"""
        word_count = len(content.split())
        char_count = len(content)
        
        # Simple engagement score based on content characteristics
        engagement_score = 50  # Base score
        
        # Bonus for optimal length
        if 100 <= word_count <= 200:
            engagement_score += 20
        
        # Bonus for questions
        if "?" in content:
            engagement_score += 15
        
        # Bonus for emojis (but not too many)
        emoji_count = sum(1 for char in content if ord(char) > 127)
        if 1 <= emoji_count <= 5:
            engagement_score += 10
        
        # Bonus for call to action words
        cta_words = ["share", "comment", "thoughts", "experience", "opinion"]
        if any(word in content.lower() for word in cta_words):
            engagement_score += 15
        
        engagement_score = min(100, engagement_score)  # Cap at 100
        
        return {
            "word_count": word_count,
            "character_count": char_count,
            "estimated_read_time": max(1, word_count // 200),  # Minutes
            "engagement_score": engagement_score
        }
    
    def _get_alternative_tone(self, original_tone: str) -> str:
        """Get alternative tone for A/B testing"""
        alternatives = {
            "professional": "thought-leadership",
            "casual": "storytelling",
            "thought-leadership": "professional",
            "storytelling": "casual"
        }
        return alternatives.get(original_tone, "professional")

# Analytics Service
class AnalyticsService:
    """Service for analytics operations"""
    
    def __init__(self):
        pass
    
    def generate_mock_analytics(self, post_id: str) -> Dict[str, Any]:
        """Generate realistic mock analytics"""
        import random
        
        # Base engagement rates (realistic for LinkedIn)
        base_reach = random.randint(100, 2000)
        impression_rate = random.uniform(2.0, 5.0)  # 2-5x reach
        engagement_rate = random.uniform(0.02, 0.08)  # 2-8% engagement rate
        
        impressions = int(base_reach * impression_rate)
        total_engagement = int(impressions * engagement_rate)
        
        # Distribute engagement
        likes = int(total_engagement * random.uniform(0.6, 0.8))
        comments = int(total_engagement * random.uniform(0.1, 0.25))
        shares = total_engagement - likes - comments
        
        # Clicks (subset of impressions)
        clicks = int(impressions * random.uniform(0.01, 0.03))
        
        return {
            "likes_count": max(0, likes),
            "comments_count": max(0, comments),
            "shares_count": max(0, shares),
            "reach": base_reach,
            "impressions": impressions,
            "clicks": clicks
        }
    
    def fetch_post_analytics(self, post_id: str, linkedin_urn: str = None) -> Dict[str, Any]:
        """Fetch real analytics from LinkedIn API (placeholder)"""
        # TODO: Implement real LinkedIn API integration
        logger.info(f"Fetching analytics for post {post_id}")
        
        # For now, return mock data
        return self.generate_mock_analytics(post_id)
    
    def calculate_user_analytics(
        self, 
        user_id: str, 
        from_date: datetime, 
        to_date: datetime,
        session: Session
    ) -> Dict[str, Any]:
        """Calculate aggregated analytics for user"""
        
        # Get user posts in date range
        posts = (session.query(Post)
                .filter(Post.user_id == user_id)
                .filter(Post.posted_at >= from_date)
                .filter(Post.posted_at <= to_date)
                .filter(Post.status == "posted")
                .all())
        
        if not posts:
            return {
                "summary": {
                    "total_posts": 0,
                    "total_likes": 0,
                    "total_comments": 0,
                    "total_shares": 0,
                    "total_reach": 0,
                    "avg_engagement": 0.0
                },
                "posts": []
            }
        
        # Aggregate analytics
        total_posts = len(posts)
        total_likes = 0
        total_comments = 0
        total_shares = 0
        total_reach = 0
        
        post_performance = []
        
        for post in posts:
            # Get latest analytics for post
            latest_analytics = (session.query(Analytics)
                              .filter(Analytics.post_id == post.id)
                              .order_by(Analytics.fetched_at.desc())
                              .first())
            
            if not latest_analytics:
                # Generate and store mock analytics
                mock_data = self.generate_mock_analytics(post.id)
                latest_analytics = Analytics(
                    user_id=user_id,
                    post_id=post.id,
                    **mock_data,
                    data_source="mock"
                )
                session.add(latest_analytics)
                session.flush()
            
            total_likes += latest_analytics.likes_count
            total_comments += latest_analytics.comments_count
            total_shares += latest_analytics.shares_count
            total_reach += latest_analytics.reach
            
            post_performance.append({
                "post_id": post.id,
                "content_preview": post.content_body[:100] + "...",
                "posted_at": post.posted_at.isoformat() if post.posted_at else None,
                "analytics": {
                    "likes_count": latest_analytics.likes_count,
                    "comments_count": latest_analytics.comments_count,
                    "shares_count": latest_analytics.shares_count,
                    "reach": latest_analytics.reach,
                    "impressions": latest_analytics.impressions,
                    "clicks": latest_analytics.clicks
                }
            })
        
        # Sort by posted date
        post_performance.sort(key=lambda x: x['posted_at'] or '', reverse=True)
        
        # Calculate averages
        avg_engagement = (total_likes + total_comments + total_shares) / max(total_reach, 1) * 100
        
        return {
            "summary": {
                "total_posts": total_posts,
                "total_likes": total_likes,
                "total_comments": total_comments,
                "total_shares": total_shares,
                "total_reach": total_reach,
                "avg_engagement": round(avg_engagement, 2)
            },
            "posts": post_performance[:10]  # Limit to 10 most recent
        }

# Service Factory
class ServiceFactory:
    """Factory for creating service instances"""
    
    _instances = {}
    
    @classmethod
    def get_llm_service(cls) -> LLMService:
        if "llm" not in cls._instances:
            cls._instances["llm"] = LLMService()
        return cls._instances["llm"]
    
    @classmethod
    def get_news_service(cls) -> NewsService:
        if "news" not in cls._instances:
            cls._instances["news"] = NewsService()
        return cls._instances["news"]
    
    @classmethod
    def get_content_service(cls) -> ContentService:
        if "content" not in cls._instances:
            llm_service = cls.get_llm_service()
            news_service = cls.get_news_service()
            cls._instances["content"] = ContentService(llm_service, news_service)
        return cls._instances["content"]
    
    @classmethod
    def get_analytics_service(cls) -> AnalyticsService:
        if "analytics" not in cls._instances:
            cls._instances["analytics"] = AnalyticsService()
        return cls._instances["analytics"]
