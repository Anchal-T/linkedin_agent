(function() {
  const cfg = window.API_CONFIG || {};
  const baseUrl = cfg.baseUrl || "http://localhost:5000/api";

  const $ = (id) => document.getElementById(id);
  
  // Get UI elements
  const statusEl = $("status");
  const opStatusEl = $("opStatus");
  const editor = $("editor");
  const topicInput = $("topic");
  const toneSelect = $("tone");
  const lengthSelect = $("length");
  const includeResearchCheck = $("includeResearch");

  let currentUser = null;
  let lastPostId = null;
  let currentABTest = null;
  let engagementChart = null;

  // Tab management
  function initTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
      tab.addEventListener('click', () => {
        // Remove active class from all tabs and content
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        
        // Add active class to clicked tab
        tab.classList.add('active');
        const tabName = tab.dataset.tab;
        const content = document.getElementById(`${tabName}-tab`);
        if (content) {
          content.classList.add('active');
          
          // Load content based on tab
          if (tabName === 'analytics') {
            loadAnalytics();
          } else if (tabName === 'schedule') {
            loadScheduledPosts();
          }
        }
      });
    });
  }

  // API helper function
  async function apiCall(endpoint, options = {}) {
    const url = `${baseUrl}${endpoint}`;
    const defaultHeaders = {
      'Content-Type': 'application/json',
    };
    
    if (currentUser) {
      defaultHeaders['x-user-id'] = currentUser.$id;
    }

    const response = await fetch(url, {
      headers: { ...defaultHeaders, ...options.headers },
      ...options,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: 'Network error' }));
      throw new Error(error.error || `HTTP ${response.status}`);
    }

    return response.json();
  }

  async function refreshSession() {
    if (currentUser) {
      statusEl.textContent = `Logged in as ${currentUser.name || currentUser.email || currentUser.$id}`;
      // Auto-sync a minimal profile document on login
      try {
        await syncProfile();
      } catch (e) {
        console.warn('Profile sync failed', e);
      }
    } else {
      statusEl.textContent = "Not logged in";
    }
  }

  async function login() {
    try {
      const response = await apiCall('/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          email: 'user@example.com',
          name: 'Test User'
        })
      });
      
      currentUser = response;
      await refreshSession();
    } catch (e) {
      console.error(e);
    }
  }

  async function logout() {
    try {
      currentUser = null;
      await refreshSession();
    } catch (e) {
      console.error(e);
    }
  }

  async function syncProfile() {
    if (!currentUser) return;
    
    const payload = {
      userId: currentUser.$id,
      work_history: "Software developer with 5+ years experience in web development",
      skills: ["JavaScript", "Python", "React", "AI/ML"],
      interests: ["Technology", "Innovation", "Professional Development"],
      brand_voice_preferences: "Professional yet approachable, focus on sharing insights and helping others",
    };
    
    try {
      await apiCall('/sync-profile', {
        method: 'POST',
        body: JSON.stringify(payload)
      });
    } catch (e) {
      // Non-blocking for MVP
      console.warn('syncProfile error', e);
    }
  }

  async function generatePost() {
    if (!currentUser) {
      opStatusEl.textContent = "Please log in first";
      opStatusEl.className = "error";
      return;
    }

    const topic = topicInput.value.trim();
    if (!topic) {
      opStatusEl.textContent = "Please enter a topic";
      opStatusEl.className = "error";
      return;
    }

    opStatusEl.textContent = "Generating enhanced post...";
    opStatusEl.className = "muted";

    try {
      const result = await apiCall('/generate-post', {
        method: 'POST',
        body: JSON.stringify({
          userId: currentUser.$id,
          topic: topic,
          tone: toneSelect.value,
          length: lengthSelect.value,
          includeResearch: includeResearchCheck.checked
        })
      });

      lastPostId = result.postId;
      editor.value = result.content;
      
      // Display hashtags
      const hashtagsEl = $("hashtags");
      if (result.hashtags && result.hashtags.length > 0) {
        hashtagsEl.textContent = result.hashtags.map(tag => `#${tag}`).join(' ');
        hashtagsEl.style.display = 'block';
      }
      
      // Display metadata
      const metadataEl = $("metadata");
      if (result.metadata) {
        const features = [];
        if (result.metadata.research_used) features.push("Industry research included");
        if (result.metadata.brand_voice_applied) features.push("Brand voice applied");
        metadataEl.textContent = features.join(" • ");
      }
      
      // Show the generated content section
      $("generatedContent").style.display = 'block';
      
      opStatusEl.textContent = "Post generated successfully!";
      opStatusEl.className = "success";
    } catch (e) {
      opStatusEl.textContent = `Error: ${e.message}`;
      opStatusEl.className = "error";
      console.error(e);
    }
  }

  async function generateABTest() {
    if (!currentUser) {
      opStatusEl.textContent = "Please log in first";
      opStatusEl.className = "error";
      return;
    }

    const topic = topicInput.value.trim();
    if (!topic) {
      opStatusEl.textContent = "Please enter a topic for A/B testing";
      opStatusEl.className = "error";
      return;
    }

    opStatusEl.textContent = "Generating A/B test variants...";
    opStatusEl.className = "muted";

    try {
      const result = await apiCall('/generate-ab-post', {
        method: 'POST',
        body: JSON.stringify({
          userId: currentUser.$id,
          topic: topic
        })
      });

      currentABTest = result;
      
      // Switch to A/B testing tab
      document.querySelector('[data-tab="ab-test"]').click();
      
      // Populate A/B test results
      $("variantAContent").textContent = result.variantA.content;
      $("variantAHashtags").textContent = result.variantA.hashtags.map(tag => `#${tag}`).join(' ');
      $("variantBContent").textContent = result.variantB.content;
      $("variantBHashtags").textContent = result.variantB.hashtags.map(tag => `#${tag}`).join(' ');
      
      $("abTestResults").style.display = 'block';
      
      opStatusEl.textContent = "A/B test variants generated!";
      opStatusEl.className = "success";
    } catch (e) {
      opStatusEl.textContent = `Error: ${e.message}`;
      opStatusEl.className = "error";
      console.error(e);
    }
  }

  async function publishPost(postId = null) {
    const idToPublish = postId || lastPostId;
    if (!idToPublish) {
      opStatusEl.textContent = "No post to publish";
      opStatusEl.className = "error";
      return;
    }

    opStatusEl.textContent = "Publishing...";
    opStatusEl.className = "muted";

    try {
      await apiCall('/publish-post', {
        method: 'POST',
        body: JSON.stringify({
          postId: idToPublish,
          userId: currentUser.$id
        })
      });

      opStatusEl.textContent = "Post published successfully!";
      opStatusEl.className = "success";
      
      // Refresh analytics if on that tab
      if (document.querySelector('[data-tab="analytics"]').classList.contains('active')) {
        setTimeout(loadAnalytics, 1000);
      }
    } catch (e) {
      opStatusEl.textContent = `Publish error: ${e.message}`;
      opStatusEl.className = "error";
    }
  }

  async function schedulePost() {
    if (!lastPostId) {
      opStatusEl.textContent = "No post to schedule";
      opStatusEl.className = "error";
      return;
    }
    
    $("scheduleModal").style.display = 'block';
  }

  async function confirmSchedule() {
    const dateTime = $("scheduleDateTime").value;
    if (!dateTime) {
      opStatusEl.textContent = "Please select a date and time";
      opStatusEl.className = "error";
      return;
    }

    opStatusEl.textContent = "Scheduling post...";
    opStatusEl.className = "muted";

    try {
      await apiCall('/schedule-post', {
        method: 'POST',
        body: JSON.stringify({
          postId: lastPostId,
          scheduledAt: new Date(dateTime).toISOString(),
          userId: currentUser.$id
        })
      });

      $("scheduleModal").style.display = 'none';
      opStatusEl.textContent = "Post scheduled successfully!";
      opStatusEl.className = "success";
      
      // Refresh scheduled posts if on that tab
      if (document.querySelector('[data-tab="schedule"]').classList.contains('active')) {
        loadScheduledPosts();
      }
    } catch (e) {
      opStatusEl.textContent = `Schedule error: ${e.message}`;
      opStatusEl.className = "error";
    }
  }

  async function loadScheduledPosts() {
    if (!currentUser) return;
    
    try {
      const result = await apiCall('/posts');
      const scheduledPosts = result.posts.filter(post => post.status === 'scheduled');
      
      const container = $("scheduledPosts");
      if (scheduledPosts.length === 0) {
        container.innerHTML = '<p class="muted">No scheduled posts</p>';
        return;
      }
      
      container.innerHTML = scheduledPosts.map(post => `
        <div class="card">
          <div style="display: flex; justify-content: space-between; align-items: flex-start;">
            <div style="flex: 1;">
              <div style="font-weight: bold;">Scheduled for: ${new Date(post.scheduled_at).toLocaleString()}</div>
              <div style="margin: 0.5rem 0; color: #666;">${post.content_body.substring(0, 100)}...</div>
              ${post.hashtags && post.hashtags.length > 0 ? 
                `<div class="hashtags">${post.hashtags.map(tag => `#${tag}`).join(' ')}</div>` : ''}
            </div>
            <button class="btn primary" onclick="publishNow('${post.$id}')">Publish Now</button>
          </div>
        </div>
      `).join('');
    } catch (e) {
      console.error('Error loading scheduled posts:', e);
    }
  }

  async function loadAnalytics() {
    if (!currentUser) return;
    
    try {
      const result = await apiCall('/analytics');
      
      // Update overview stats
      $("totalPosts").textContent = result.summary.total_posts;
      $("totalLikes").textContent = result.summary.total_likes;
      $("totalComments").textContent = result.summary.total_comments;
      $("totalReach").textContent = result.summary.total_reach;
      
      // Display recent posts
      const container = $("recentPosts");
      if (result.posts.length === 0) {
        container.innerHTML = '<p class="muted">No published posts yet</p>';
        return;
      }
      
      container.innerHTML = result.posts.map(post => `
        <div class="card">
          <div style="display: flex; justify-content: space-between;">
            <div style="flex: 1;">
              <div style="font-weight: bold;">Posted: ${new Date(post.posted_at).toLocaleString()}</div>
              <div style="margin: 0.5rem 0; color: #666;">${post.content_preview}</div>
            </div>
            <div style="text-align: right;">
              <div>👍 ${post.analytics.likes_count}</div>
              <div>💬 ${post.analytics.comments_count}</div>
              <div>🔄 ${post.analytics.shares_count}</div>
              <div>👀 ${post.analytics.reach}</div>
            </div>
          </div>
        </div>
      `).join('');
      
      // Create engagement chart
      createEngagementChart(result.posts);
      
    } catch (e) {
      console.error('Error loading analytics:', e);
    }
  }

  function createEngagementChart(posts) {
    const ctx = $("engagementChart").getContext('2d');
    
    // Destroy existing chart if it exists
    if (engagementChart) {
      engagementChart.destroy();
    }
    
    const labels = posts.slice(0, 7).reverse().map(post => 
      new Date(post.posted_at).toLocaleDateString()
    );
    
    const likes = posts.slice(0, 7).reverse().map(post => post.analytics.likes_count);
    const comments = posts.slice(0, 7).reverse().map(post => post.analytics.comments_count);
    const shares = posts.slice(0, 7).reverse().map(post => post.analytics.shares_count);
    
    engagementChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Likes',
            data: likes,
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            tension: 0.4
          },
          {
            label: 'Comments',
            data: comments,
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.1)',
            tension: 0.4
          },
          {
            label: 'Shares',
            data: shares,
            borderColor: '#f59e0b',
            backgroundColor: 'rgba(245, 158, 11, 0.1)',
            tension: 0.4
          }
        ]
      },
      options: {
        responsive: true,
        scales: {
          y: {
            beginAtZero: true
          }
        }
      }
    });
  }

  // Global function for scheduled posts
  window.publishNow = async function(postId) {
    await publishPost(postId);
    loadScheduledPosts();
  };

  // Event listeners
  function setupEventListeners() {
    $("login").addEventListener("click", login);
    $("logout").addEventListener("click", logout);
    $("generate").addEventListener("click", generatePost);
    $("generateAB").addEventListener("click", generateABTest);
    $("saveDraft").addEventListener("click", saveDraft);
    $("publish").addEventListener("click", () => publishPost());
    $("scheduleBtn").addEventListener("click", schedulePost);
    $("confirmSchedule").addEventListener("click", confirmSchedule);
    $("cancelSchedule").addEventListener("click", () => {
      $("scheduleModal").style.display = 'none';
    });
    
    // A/B Test publish buttons
    $("publishA").addEventListener("click", () => {
      if (currentABTest) publishPost(currentABTest.variantA.postId);
    });
    $("publishB").addEventListener("click", () => {
      if (currentABTest) publishPost(currentABTest.variantB.postId);
    });
  }

  async function saveDraft() {
    if (!currentUser || !lastPostId) {
      opStatusEl.textContent = "Generate a draft first";
      opStatusEl.className = "error";
      return;
    }
    
    opStatusEl.textContent = "Draft saved (local)";
    opStatusEl.className = "success";
  }

  // Initialize everything
  function init() {
    initTabs();
    setupEventListeners();
    refreshSession();
  }

  // Start the app when DOM is loaded
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
