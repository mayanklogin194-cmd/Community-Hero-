# Community Hero

**See it. Report it. Verify it. Fix it. Together.**

AI-powered civic engagement platform built with Flask, MongoDB, OpenCV, and Leaflet.js.

## Features

- User registration & login with gamification (points, badges, leaderboard)
- Issue reporting with photo upload and GPS/map pinning
- AI categorization (NLP + computer vision heuristics; optional Gemini/YOLO)
- Duplicate detection for nearby similar reports
- Community verification (upvote/downvote with trust score)
- Status tracking with public audit trail
- Interactive map dashboard with heatmap-style markers
- Impact dashboard with predictive maintenance hotspots

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
copy .env.example .env
```

Edit `.env` with your MongoDB URI. For local MongoDB:

```
MONGODB_URI=mongodb://localhost:27017/community_hero
```

For MongoDB Atlas, use your Atlas connection string.

### 3. Start MongoDB

Local: install and run MongoDB, or use Docker:

```bash
docker run -d -p 27017:27017 --name community-mongo mongo:7
```

### 4. Seed demo data (optional)

```bash
python seed.py
```

Demo accounts: `priya@demo.com`, `rahul@demo.com`, `anita@demo.com` (password: `demo123`)

### 5. Run the app

```bash
python run.py
```

Open http://localhost:5000

## Project Structure

```
community_hero/
├── app.py              # Flask app factory
├── run.py              # Entry point
├── config.py           # Settings
├── routes/             # Auth, issues, dashboard
├── models/             # User, Issue, Verification
├── ai/                 # Classification, duplicates, predictions
├── templates/          # HTML (Bootstrap + Leaflet)
├── static/             # CSS, uploads
└── database/           # MongoDB connection
```

## Optional: Gemini Vision

Add your API key to `.env` for better image classification:

```
GEMINI_API_KEY=your-key-here
```

## Hackathon Demo Flow

1. Register / login with demo account
2. Report an issue with photo + map location
3. Show AI classification result
4. Login as another user → verify the issue
5. Show map, dashboard, and leaderboard
