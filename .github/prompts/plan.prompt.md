---
mode: ask
---
Of course. Here is the revised project plan, updated to leverage Appwrite for the backend, database, authentication, and other services.

This plan replaces the custom Python backend (FastAPI, PostgreSQL, Celery) with Appwrite's integrated services, simplifying infrastructure management and accelerating development.

***

## Requirements checklist (Appwrite Edition)

* **Appwrite Project**: Fully configured instance on Appwrite Cloud or self-hosted.
* **Appwrite Auth**: LinkedIn OAuth 2.0 login and session management handled by Appwrite.
* **Appwrite Database**: Collections for users, profiles, posts, and analytics implemented.
* **Appwrite Functions**: All backend logic, including profile analysis, AI generation, and posting, implemented as serverless functions.
* **Core AI**: Generate a simple text post from a user's profile using gemini via LangChain within an Appwrite Function.
* **Frontend**: Basic frontend (React/Next.js) with a dashboard and post-generation flow, using the Appwrite Web SDK for all backend communication.
* **Workflow**: Post review/edit and publishing to LinkedIn via an Appwrite Function.
* **Advanced Features**: Industry research, content scheduling (via scheduled functions), hashtag optimization, and brand voice consistency.
* **Analytics**: Performance metrics collection (via scheduled functions) and display from the Appwrite Database.
* **A/B Testing Support**: Logic for creating and comparing post variants.
* **Documentation**: README, deployment guide (for functions), technical report, and demo video.
* **Deployment**: Appwrite project configuration and deployed functions via the Appwrite CLI.

**Status**: pending (plan below outlines the path to Done for each).

---

## Phase-by-phase plan and timeline

### Phase 1: Foundation & Core AI (MVP) — 1–1.5 weeks

**Deliverables:**
* A configured Appwrite project (Cloud or self-hosted).
* Appwrite collections (`users`, `user_profiles`, `content_posts`, `performance_analytics`) created.
* Working LinkedIn OAuth 2.0 login managed entirely by Appwrite Auth.
* An Appwrite Function to fetch a user's profile and save it to the `user_profiles` collection.
* A core Appwrite Function that uses LangChain to generate a simple text post from the profile data.

**Key tasks:**
1.  **Project Scaffolding**: Initialize the Appwrite project. Set up the frontend project with the Appwrite Web SDK.
2.  **Authentication**: In the Appwrite console, enable the LinkedIn OAuth provider and configure the necessary credentials and callback URLs.
3.  **Database Setup**: Create the required collections and define their attributes as per the data model below. Set up permissions and rules.
4.  **Profile Service Function**: Write a Python Appwrite Function that triggers after a successful login. This function will use the user's LinkedIn token (provided by Appwrite) to fetch their profile and populate the `user_profiles` collection.
5.  **AI Service Function**: Create a Python Appwrite Function that takes a user ID as input, reads their profile from the database, and uses a minimal LangChain chain to generate a post draft.

**Success criteria:**
* A new user can sign up/log in using their LinkedIn account.
* After login, their basic profile data is successfully fetched and stored in the Appwrite Database.
* The frontend can execute the AI function and receive a generated draft post.

**Risks and mitigations:**
* **Function Cold Starts**: Initial function execution might be slow. Optimize function dependencies and consider keeping a function warm if performance is critical. Appwrite's execution environment is generally fast, but this is a common serverless consideration.
* **Permissions**: Incorrectly configured database/function permissions can be complex to debug. Plan and test permissions thoroughly (e.g., user can only read/write their own data).

---

### Phase 2: Frontend & Workflow — 1–1.5 weeks

**Deliverables:**
* Next.js or React app with login state managed by the Appwrite SDK.
* A dashboard page showing the user's connection status.
* A "Generate Post" page that calls the AI function and displays the draft in an editable textarea.
* A fully functional "Post to LinkedIn" flow.

**Key tasks:**
1.  **Auth UX**: Use the Appwrite SDK's `account` service to manage user sessions and display connection status (logged in/out).
2.  **Draft Flow**: Create a UI to trigger the `generate-post` function. The returned content should be displayed in an editor. Save any user edits back to the `content_posts` collection with a status of `'draft'`.
3.  **Publish Flow**: Create a "Publish" button that executes a `publish-post` Appwrite Function. This function will read the final content from the database and use the LinkedIn API to post it, then update the document's status to `'posted'`.

**Success criteria:**
* **End-to-End Flow**: A user can log in, generate a post, edit it, and successfully publish it to their LinkedIn profile.

**Risks:**
* **State Management**: Managing auth state and user data from Appwrite requires a clear client-side state management strategy (e.g., React Context, Redux).

---

### Phase 3: Advanced AI & Strategy — 2 weeks

**Deliverables:**
* Research integration (news API/web search) providing context to the AI function.
* A content calendar UI powered by a scheduled Appwrite Function for posting.
* Enhanced AI function for hashtag optimization and brand voice consistency.
* LangGraph agent loop implemented within an Appwrite Function.

**Key tasks:**
1.  **News Integration**: Enhance the AI function to call a news API or perform a search based on the user's industry before generating content.
2.  **Scheduler**: Create a `scheduled-poster` Appwrite Function. Set its schedule (e.g., every 5 minutes) using a CRON expression in the Appwrite console. The function will query the `content_posts` collection for posts scheduled to be published.
3.  **Prompt Engineering**: Refine the prompt sent to the LLM to include persona/voice instructions stored in the user's `brand_voice_preferences`.
4.  **LangGraph**: Implement the `AgentState` and node-based logic within a single, more powerful Appwrite Function. This function can be triggered to perform the entire cycle of research, strategy, and generation.

**Success criteria:**
* Scheduled posts are published automatically at the correct time.
* Generated content reflects recent industry trends and adheres to the user's defined brand voice.

**Risks:**
* **Function Timeouts**: Complex LangGraph agent loops or extensive web scraping could exceed the maximum execution time for an Appwrite Function (typically 15 minutes). Break down long-running tasks into smaller, chained, or asynchronous functions if needed.

---

### Phase 4: Analytics & Optimization — 1.5 weeks

**Deliverables:**
* A scheduled Appwrite Function to ingest post-performance metrics.
* Dashboard charts displaying likes, comments, shares, and reach.
* A simple A/B testing workflow.

**Key tasks:**
1.  **Metrics Ingestion**: Create a scheduled Appwrite Function (`fetch-analytics`) that runs periodically (e.g., hourly). It will query for recently published posts, use the LinkedIn API to get their stats, and update the `performance_analytics` collection.
2.  **UI for Analytics**: On the frontend, use the Appwrite SDK's `databases` service to query the analytics data and display it using a charting library like Chart.js.
3.  **A/B Testing**: Create a function that generates two post variations. Allow the user to publish one, and then compare their performance in the analytics dashboard.

**Success criteria:**
* The analytics dashboard accurately reflects the performance of posts published through the app.
* Metrics are updated automatically without user intervention.

**Risks:**
* **API Rate Limits**: Both LinkedIn and news APIs have rate limits. Ensure scheduled functions run at a reasonable cadence and include error handling for rate-limiting responses.

---

### Phase 5: Docs, Deployment & Submission — 1 week

**Deliverables:**
* A fully deployed set of Appwrite Functions.
* A live URL for the frontend application.
* A comprehensive README, a guide for setting up the Appwrite project, a technical report, and a demo video.

**Key tasks:**
1.  **Function Deployment**: Use the **Appwrite CLI** to deploy all your functions to your Appwrite project. Manage environment variables (like API keys) securely within the Appwrite console.
2.  **Frontend Deployment**: Deploy the React/Next.js frontend to a platform like Vercel or Netlify. Configure the environment variables to point to your Appwrite project instance.
3.  **Documentation**: Record the demo video. Finalize the README, technical report, and the setup guide, which should include steps to configure Appwrite collections and functions.

**Success criteria:**
* The live application is fully functional.
* An external person can follow the documentation to set up a new instance of the project.

---

## Architecture overview (Appwrite)

* **Backend**: **Appwrite**
    * **Authentication**: Appwrite Auth (LinkedIn Provider)
    * **Database**: Appwrite Databases
    * **Business Logic**: Appwrite Functions (Python runtime)
    * **Scheduling**: Appwrite Functions (CRON Triggers)
* **AI**: LangChain + Google Gemini (e.g., gemini-2.5-flash) running inside Appwrite Functions.
* **Frontend**: Next.js (App Router) or React, using the **Appwrite Web SDK**.
* **Infra**: Appwrite Cloud or a self-hosted Docker instance of Appwrite.

---

## Data model mapping (Appwrite Database)

Create the following **collections**:

**1. `users` (Handled by Appwrite Auth)**
* Appwrite automatically manages this collection. You can access user info like `\$id`, `email`, name, and OAuth tokens via the SDK.

**2. `user_profiles` Collection**
* **Purpose**: Stores professional data analyzed from a user's LinkedIn profile.
* **Permissions**: Document-level, allowing only the user to read/write their own profile.
* **Attributes**:
    * `work_history` (String, stores JSON)
    * `skills` (String Array)
    * `interests` (String Array)
    * `brand_voice_preferences` (String, stores JSON)

**3. `content_posts` Collection**
* **Purpose**: Stores all content generated by the AI agent.
* **Permissions**: Document-level, user read/write.
* **Attributes**:
    * `post_type` (String)
    * `content_body` (String, full-text index enabled)
    * `hashtags` (String Array)
    * `status` (String: e.g., 'draft', 'scheduled', 'posted', 'error')
    * `scheduled_at` (Datetime)
    * `posted_at` (Datetime)
    * `linkedin_post_urn` (String, unique)

**4. `performance_analytics` Collection**
* **Purpose**: Stores engagement metrics for each post.
* **Permissions**: Document-level, user read/write.
* **Attributes**:
    * `post_id` (String, refers to a document in `content_posts`)
    * `likes_count` (Integer)
    * `comments_count` (Integer)
    * `shares_count` (Integer)
    * `reach` (Integer)
    * `fetched_at` (Datetime)

---

## Core contracts (Appwrite Functions)

The frontend will use the Appwrite SDK to execute these functions:

* `syncProfile()`: Triggered on user login. Fetches LinkedIn profile and updates the `user_profiles` collection.
* `generatePost({ topic? })`: Generates a new post draft and returns the document ID from the `content_posts` collection.
* `publishPost({ postId })`: Publishes a post to LinkedIn and updates its status.
* `schedulePost({ postId, scheduledAt })`: Sets the `scheduled_at` time for a post.
* `generateAbPost()`: Creates two post variations for A/B testing.

Scheduled Functions (CRON):
* `scheduledPoster()`: Runs every few minutes to find and publish scheduled posts.
* `fetchAnalytics()`: Runs periodically to update post-performance metrics.