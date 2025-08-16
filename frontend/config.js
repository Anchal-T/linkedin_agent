// Configuration for LinkedIn Agent Frontend

const CONFIG = {
  // API Configuration
  API_BASE_URL: window.location.hostname === 'localhost' 
    ? 'http://localhost:5000'
    : '', // Use relative URLs in production
  
  // Authentication
  AUTH_STORAGE_KEY: 'linkedin_agent_token',
  USER_STORAGE_KEY: 'linkedin_agent_user',
  
  // Rate limiting info for UI
  RATE_LIMITS: {
    generate: '20/hour',
    abTest: '10/hour',
    login: '10/minute'
  },
  
  // Content generation options
  TONES: [
    { value: 'professional', label: 'Professional' },
    { value: 'casual', label: 'Casual' },
    { value: 'thought-leadership', label: 'Thought Leadership' },
    { value: 'storytelling', label: 'Storytelling' }
  ],
  
  LENGTHS: [
    { value: 'short', label: 'Short (150 words)' },
    { value: 'medium', label: 'Medium (250 words)' },
    { value: 'long', label: 'Long (400 words)' }
  ],
  
  // UI Configuration
  MAX_CONTENT_LENGTH: 3000,
  MAX_HASHTAGS: 10,
  
  // Analytics date ranges
  ANALYTICS_RANGES: [
    { value: 7, label: 'Last 7 days' },
    { value: 30, label: 'Last 30 days' },
    { value: 90, label: 'Last 90 days' }
  ]
};

// Utility functions
const utils = {
  // API request helper with authentication
  async apiRequest(endpoint, options = {}) {
    const token = localStorage.getItem(CONFIG.AUTH_STORAGE_KEY);
    
    const defaultOptions = {
      headers: {
        'Content-Type': 'application/json',
        ...(token && { 'Authorization': `Bearer ${token}` })
      }
    };
    
    const finalOptions = {
      ...defaultOptions,
      ...options,
      headers: { ...defaultOptions.headers, ...options.headers }
    };
    
    const response = await fetch(`${CONFIG.API_BASE_URL}/api${endpoint}`, finalOptions);
    
    // Handle authentication errors
    if (response.status === 401) {
      utils.logout();
      throw new Error('Authentication required');
    }
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.error || `HTTP ${response.status}`);
    }
    
    return response.json();
  },
  
  // Authentication helpers
  isAuthenticated() {
    const token = localStorage.getItem(CONFIG.AUTH_STORAGE_KEY);
    if (!token) return false;
    
    try {
      // Simple JWT expiration check (decode payload)
      const payload = JSON.parse(atob(token.split('.')[1]));
      return payload.exp * 1000 > Date.now();
    } catch {
      return false;
    }
  },
  
  getCurrentUser() {
    const userStr = localStorage.getItem(CONFIG.USER_STORAGE_KEY);
    return userStr ? JSON.parse(userStr) : null;
  },
  
  setAuthData(token, user) {
    localStorage.setItem(CONFIG.AUTH_STORAGE_KEY, token);
    localStorage.setItem(CONFIG.USER_STORAGE_KEY, JSON.stringify(user));
  },
  
  logout() {
    localStorage.removeItem(CONFIG.AUTH_STORAGE_KEY);
    localStorage.removeItem(CONFIG.USER_STORAGE_KEY);
    window.location.reload();
  },
  
  // Date helpers
  formatDate(dateString) {
    return new Date(dateString).toLocaleDateString();
  },
  
  formatDateTime(dateString) {
    return new Date(dateString).toLocaleString();
  },
  
  // Analytics helpers
  formatNumber(num) {
    if (num >= 1000000) {
      return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
      return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
  },
  
  formatPercentage(num) {
    return num.toFixed(1) + '%';
  },
  
  // Content helpers
  countWords(text) {
    return text.trim().split(/\s+/).length;
  },
  
  validateHashtags(hashtags) {
    return hashtags.filter(tag => 
      tag.startsWith('#') && 
      tag.length > 1 && 
      tag.length <= 50 &&
      /^#[a-zA-Z0-9_]+$/.test(tag)
    );
  },
  
  // Error handling
  showError(message, duration = 5000) {
    // Create or update error display
    let errorDiv = document.getElementById('error-notification');
    if (!errorDiv) {
      errorDiv = document.createElement('div');
      errorDiv.id = 'error-notification';
      errorDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: #dc2626;
        color: white;
        padding: 12px 20px;
        border-radius: 4px;
        z-index: 1000;
        max-width: 400px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
      `;
      document.body.appendChild(errorDiv);
    }
    
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
    
    setTimeout(() => {
      errorDiv.style.display = 'none';
    }, duration);
  },
  
  showSuccess(message, duration = 3000) {
    // Create or update success display
    let successDiv = document.getElementById('success-notification');
    if (!successDiv) {
      successDiv = document.createElement('div');
      successDiv.id = 'success-notification';
      successDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: #059669;
        color: white;
        padding: 12px 20px;
        border-radius: 4px;
        z-index: 1000;
        max-width: 400px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
      `;
      document.body.appendChild(successDiv);
    }
    
    successDiv.textContent = message;
    successDiv.style.display = 'block';
    
    setTimeout(() => {
      successDiv.style.display = 'none';
    }, duration);
  }
};

// Make config and utils globally available
window.CONFIG = CONFIG;
window.utils = utils;
