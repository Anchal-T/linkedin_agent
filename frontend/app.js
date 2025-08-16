(function() {
  const sdk = Appwrite;
  const cfg = window.APPWRITE_CONFIG || {};
  const client = new sdk.Client()
    .setEndpoint(cfg.endpoint || "")
    .setProject(cfg.projectId || "");

  const account = new sdk.Account(client);
  const functions = new sdk.Functions(client);
  const databases = new sdk.Databases(client);

  const $ = (id) => document.getElementById(id);
  const statusEl = $("status");
  const opStatusEl = $("opStatus");
  const editor = $("editor");
  const topicInput = $("topic");

  let currentUser = null;
  let lastPostId = null;

  async function refreshSession() {
    try {
      const session = await account.get();
      currentUser = session;
      statusEl.textContent = `Logged in as ${session.name || session.email || session.$id}`;
      // Auto-sync a minimal profile document on login (Phase 1 requirement)
      try {
        await syncProfile();
      } catch (e) {
        console.warn('Profile sync failed', e);
      }
    } catch (e) {
      currentUser = null;
      statusEl.textContent = "Not logged in";
    }
  }

  async function login() {
    try {
      // Use OAuth2: LinkedIn provider
      await account.createOAuth2Session("linkedin", window.location.origin, window.location.origin);
    } catch (e) {
      console.error(e);
      alert("Login failed: " + (e.message || e.toString()))
    }
  }

  async function logout() {
    try {
      await account.deleteSession("current");
      currentUser = null;
      await refreshSession();
    } catch (e) {
      console.error(e);
    }
  }

  async function syncProfile() {
    if (!currentUser || !cfg.functions.syncProfile) return;
    const payload = {
      userId: currentUser.$id,
      work_history: "",
      skills: [],
      interests: [],
      brand_voice_preferences: "",
    };
    try {
      await functions.createExecution(cfg.functions.syncProfile, JSON.stringify(payload), false);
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
        topic: topicInput.value || undefined,
      };
      const exec = await functions.createExecution(cfg.functions.generatePost, JSON.stringify(payload), false);
      // Wait for result is not necessary; createExecution returns output if sync
      let response;
      try { response = JSON.parse(exec.response); } catch { response = exec.response; }
      if (response && response.postId) {
        lastPostId = response.postId;
        editor.value = response.content || "";
        opStatusEl.textContent = "Draft created";
      } else {
        opStatusEl.textContent = "Failed to generate";
      }
    } catch (e) {
      console.error(e);
      opStatusEl.textContent = "Error generating";
    }
  }

  async function saveDraft() {
    if (!currentUser || !lastPostId) return alert("Generate a draft first");
    opStatusEl.textContent = "Saving...";
    try {
      await databases.updateDocument(
        cfg.databaseId,
        cfg.collections.contentPosts,
        lastPostId,
        { content_body: editor.value, status: "draft" }
      );
      opStatusEl.textContent = "Draft saved";
    } catch (e) {
      console.error(e);
      opStatusEl.textContent = "Error saving";
    }
  }

  async function publish() {
    if (!currentUser || !lastPostId) return alert("Generate a draft first");
    opStatusEl.textContent = "Publishing...";
    try {
      const payload = { userId: currentUser.$id, postId: lastPostId };
      const exec = await functions.createExecution(cfg.functions.publishPost, JSON.stringify(payload), false);
      let response;
      try { response = JSON.parse(exec.response); } catch { response = exec.response; }
      if (response && response.status === "posted") {
        opStatusEl.textContent = "Published";
      } else {
        opStatusEl.textContent = "Failed to publish";
      }
    } catch (e) {
      console.error(e);
      opStatusEl.textContent = "Error publishing";
    }
  }

  $("login").addEventListener("click", login);
  $("logout").addEventListener("click", logout);
  $("generate").addEventListener("click", generate);
  $("saveDraft").addEventListener("click", saveDraft);
  $("publish").addEventListener("click", publish);

  refreshSession();
})();
