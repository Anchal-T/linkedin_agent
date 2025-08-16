# LinkedIn Agent - Local Backend

This project has been converted from using Appwrite functions to a local Flask backend API with a frontend that connects to it.

## Architecture

- **Backend**: Flask API server (`backend/app.py`) that replaces Appwrite functions
- **Frontend**: Static HTML/JavaScript that connects to the backend API
- **Database**: In-memory storage (can be replaced with actual database)

## Features

- Generate LinkedIn posts using AI (Google Gemini)
- Save drafts and publish posts
- Simple user authentication (mock implementation)
- Profile management

## Setup

1. **Install Dependencies**:
   ```bash
   ./setup.sh
   ```

2. **Configure Environment**:
   - Edit `backend/.env` and add your `GOOGLE_API_KEY`
   - Get your API key from [Google AI Studio](https://aistudio.google.com/)

3. **Start the Application**:
   ```bash
   ./start.sh
   ```

## Usage

1. Open your browser to `http://localhost:8080`
2. Click "Login" and enter your name and email
3. Enter a topic and click "Generate" to create a LinkedIn post
4. Edit the generated content if needed
5. Click "Publish" to mark the post as published

## API Endpoints

- `POST /api/auth/login` - Mock user authentication
- `POST /api/sync-profile` - Sync user profile data
- `POST /api/generate-post` - Generate LinkedIn post content
- `POST /api/publish-post` - Publish a post
- `GET /api/posts` - Get user's posts
- `GET /api/posts/<id>` - Get specific post

## Development

### Backend Structure
```
backend/
├── app.py              # Main Flask application
├── requirements.txt    # Python dependencies
├── .env.example       # Environment variables template
└── .env               # Your environment variables
```

### Frontend Structure
```
frontend/
├── index.html         # Main HTML page
├── app.js            # JavaScript application logic
└── config.js         # API configuration
```

### Adding Features

1. **New API Endpoints**: Add routes to `backend/app.py`
2. **Database Integration**: Replace in-memory storage with SQLite/PostgreSQL
3. **Authentication**: Implement proper OAuth with LinkedIn
4. **LinkedIn API**: Add actual LinkedIn publishing integration

## Environment Variables

- `GOOGLE_API_KEY`: Your Google Gemini API key
- `GEMINI_MODEL`: AI model to use (default: gemini-2.5-flash)
- `GEN_TEMPERATURE`: AI generation temperature (default: 0.7)
- `GEN_MAX_TOKENS`: Maximum tokens for generation (default: 256)
- `PORT`: Backend server port (default: 5000)
- `DEBUG`: Enable debug mode (default: true)

## Production Deployment

For production deployment:

1. Use a proper database (PostgreSQL, MongoDB)
2. Implement proper authentication and authorization
3. Add rate limiting and security headers
4. Use a production WSGI server (Gunicorn, uWSGI)
5. Set up proper logging and monitoring
6. Configure HTTPS and CORS properly
