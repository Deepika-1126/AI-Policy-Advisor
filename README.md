# AI Policy Advisor

A full-stack web app that analyses citizen feedback on civic issues (traffic, water, electricity, waste, healthcare) and suggests policy actions with a low, medium or high risk level. Every analysis is saved to a database, so the history survives restarts.

## Screenshots

Add your screenshots to a `screenshots` folder and update the file names below.

![Home page](screenshots/home.png)
![Advice result](screenshots/result.png)
![Saved analyses](screenshots/history.png)

## Features

- Enter a topic and optional citizen feedback, then get advice in one click
- Sentiment analysis (positive, negative or neutral) with a confidence score, using a Hugging Face DistilBERT model
- Topic detection for five policy areas, with suggested actions and a recommendation for each
- Risk level (low, medium, high) shown on a colour-coded meter; very negative feedback raises the risk by one level
- Saved analyses stored in SQLite, with options to view, delete one, or delete all
- Friendly error message if the backend is not running

## Tech stack

| Part | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| NLP model | Hugging Face Transformers (`distilbert-base-uncased-finetuned-sst-2-english`), PyTorch |
| Database | SQLite |
| Frontend | React |

## How it works

1. The React app sends the topic and feedback to the FastAPI backend (`POST /advise`).
2. The backend runs the sentiment model and matches keywords to a policy area.
3. It picks the actions, recommendation and risk level for that area, saves the result in `policy.db`, and returns it.
4. React shows the advice and loads the saved history from the database.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Check that the API is running |
| POST | `/analyze` | Sentiment and a one-line recommendation for a piece of feedback |
| POST | `/advise` | Full policy advice with risk level (saved to the database) |
| GET | `/history` | List saved analyses, newest first |
| DELETE | `/history/{id}` | Delete one saved analysis |
| DELETE | `/history` | Delete all saved analyses |

Interactive API docs are available at `http://localhost:8000/docs` when the backend is running.

## Run it locally

You need Python 3.9+ and Node.js installed.

**Backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows (on Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn backend:app --reload
```

The first run downloads the sentiment model, which can take a few minutes. The API runs at `http://localhost:8000`.

**Frontend** (in a second terminal)

```bash
cd frontend/frontend
npm install
npm start
```

The app opens at `http://localhost:3000`.

## Project structure

```
AI-Policy-Advisor/
├── backend/
│   ├── backend.py          # FastAPI app, sentiment model, SQLite storage
│   └── requirements.txt
└── frontend/frontend/
    └── src/
        ├── App.js          # React interface
        └── App.css
```

## Limitations

- Actions and risk levels come from fixed rules for five policy areas, not from generated advice. Topics outside those areas get a general response.
- The sentiment model is trained on English movie reviews, so its accuracy on civic feedback has not been measured.
- The backend only accepts requests from localhost, so it is meant for local use.

## Future improvements

- Use a language model to write advice for any topic
- Add a chart of low, medium and high risk counts
- Support regional languages such as Kannada
- User login and deployment

## Author

Deepika P L, B.E. CSE (AI & ML), Sai Vidya Institute of Technology
