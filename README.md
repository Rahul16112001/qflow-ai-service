# Qflow AI Service - AGI-Like System

## Features
- Natural Language Understanding (English + Hinglish)
- Context Memory
- Smart Recommendations
- Self-Learning
- Mood Detection
- Sentiment Analysis

## Setup
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
uvicorn app.main:app --reload --port 5001
```

## API Endpoints
- POST `/ai/process` - Process message
- POST `/ai/feedback` - Send feedback
- GET `/ai/profile/{chat_id}` - Get user profile
- POST `/ai/reset/{chat_id}` - Reset context