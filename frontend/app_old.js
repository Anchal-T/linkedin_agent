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
      // Simple mock login - in production, implement proper authentication
      const email = prompt("Enter your email:") || "user@example.com";
      const name = prompt("Enter your name:") || "Test User";
      
      currentUser = await apiCall('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, name })
      });
      
      await refreshSession();
    } catch (e) {
      console.error(e);
      alert("Login failed: " + (e.message || e.toString()));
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
      work_history: "",
      skills: [],
      interests: [],
      brand_voice_preferences: "",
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

  async function generate() {
    if (!currentUser) return alert("Please login first");
    opStatusEl.textContent = "Generating...";
    
    try {
      const payload = {
        userId: currentUser.$id,
        topic: topicInput.value || "an update relevant to my professional audience",
      };
      
      const response = await apiCall('/generate-post', {
        method: 'POST',
        body: JSON.stringify(payload)
      });
      
      if (response && response.postId) {
        lastPostId = response.postId;
        editor.value = response.content || "";
        opStatusEl.textContent = "Draft created";
      } else {
        opStatusEl.textContent = "Failed to generate";
      }
    } catch (e) {
      console.error(e);
      opStatusEl.textContent = "Error generating: " + e.message;
    }
  }

  async function saveDraft() {
    if (!currentUser || !lastPostId) return alert("Generate a draft first");
    opStatusEl.textContent = "Saving...";
    
    try {
      // For now, just update the in-memory content
      // In a full implementation, you'd have an update endpoint
      opStatusEl.textContent = "Draft saved (local)";
    } catch (e) {
      console.error(e);
      opStatusEl.textContent = "Error saving";
    }
  }

  async function publish() {
    if (!currentUser || !lastPostId) return alert("Generate a draft first");
    opStatusEl.textContent = "Publishing...";
    
    try {
      const payload = { 
        userId: currentUser.$id, 
        postId: lastPostId 
      };
      
      const response = await apiCall('/publish-post', {
        method: 'POST',
        body: JSON.stringify(payload)
      });
      
      if (response && response.status === "posted") {
        opStatusEl.textContent = "Published";
      } else {
        opStatusEl.textContent = "Failed to publish";
      }
    } catch (e) {
      console.error(e);
      opStatusEl.textContent = "Error publishing: " + e.message;
    }
  }

  $("login").addEventListener("click", login);
  $("logout").addEventListener("click", logout);
  $("generate").addEventListener("click", generate);
  $("saveDraft").addEventListener("click", saveDraft);
  $("publish").addEventListener("click", publish);

  refreshSession();
})();
