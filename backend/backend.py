import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from transformers import pipeline

app = FastAPI(title="AI Policy Advisor")

# Lets the React app (port 3000) call this API (port 8000)
app.add_middleware(
    CORSMiddleware,
    # any localhost port, so it still works if React starts on 3001, 3002...
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# Pinned model so it behaves the same on every machine
sentiment_model = pipeline(
    "sentiment-analysis",
    model="distilbert-base-uncased-finetuned-sst-2-english",
)

NEUTRAL_THRESHOLD = 0.65  # below this confidence we call the text NEUTRAL

# keyword lists -> actions and base risk for each policy area
TOPICS: Dict[str, Dict[str, Any]] = {
    "traffic": {
        "keywords": ["traffic", "congestion", "road", "signal", "transport", "bus", "commute"],
        "actions": [
            "Expand public transportation options",
            "Optimize traffic signal timing",
            "Introduce a congestion pricing pilot",
        ],
        "risk": "medium",
        "recommendation": "Increase public transport and improve traffic signals.",
    },
    "water": {
        "keywords": ["water", "drinking water", "leak", "leakage", "pipeline", "sewage", "drainage"],
        "actions": [
            "Assess water infrastructure",
            "Repair leaking mains",
            "Implement water conservation programs",
        ],
        "risk": "medium",
        "recommendation": "Improve water supply and fix leakages.",
    },
    "electricity": {
        "keywords": ["power", "electricity", "outage", "blackout", "grid", "power cut", "load shedding"],
        "actions": [
            "Inspect grid reliability",
            "Increase maintenance funding",
            "Consider distributed renewable generation",
        ],
        "risk": "high",
        "recommendation": "Upgrade power infrastructure.",
    },
    "waste": {
        "keywords": ["garbage", "waste", "trash", "litter", "dumping", "sanitation"],
        "actions": [
            "Increase garbage collection frequency",
            "Add segregation and recycling bins",
            "Penalise illegal dumping",
        ],
        "risk": "medium",
        "recommendation": "Improve waste collection and recycling.",
    },
    "healthcare": {
        "keywords": ["hospital", "health", "doctor", "medicine", "clinic", "ambulance"],
        "actions": [
            "Review staffing at public clinics",
            "Improve medicine supply",
            "Reduce patient waiting times",
        ],
        "risk": "high",
        "recommendation": "Strengthen public healthcare services.",
    },
}

RISK_ORDER = ["low", "medium", "high"]


class Feedback(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class PolicyRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
    context: Optional[str] = Field(default=None, max_length=5000)


class PolicyAdvice(BaseModel):
    topic: str
    summary: str
    actions: List[str]
    risk_level: str
    sentiment: Dict[str, Any]
    recommendation: str
    id: Optional[int] = None
    created_at: Optional[str] = None
    feedback: Optional[str] = None


# ---------- SQLite storage (file: policy.db next to this script) ----------
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "policy.db")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                topic TEXT NOT NULL,
                feedback TEXT,
                summary TEXT NOT NULL,
                actions TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                sentiment_label TEXT NOT NULL,
                sentiment_score REAL NOT NULL,
                recommendation TEXT NOT NULL
            )"""
        )
        conn.commit()


def save_analysis(advice: PolicyAdvice, feedback: Optional[str]) -> PolicyAdvice:
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(get_db()) as conn:
        cur = conn.execute(
            """INSERT INTO analyses
               (created_at, topic, feedback, summary, actions, risk_level,
                sentiment_label, sentiment_score, recommendation)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                created_at, advice.topic, feedback, advice.summary,
                json.dumps(advice.actions), advice.risk_level,
                advice.sentiment["label"], advice.sentiment["score"],
                advice.recommendation,
            ),
        )
        conn.commit()
        advice.id = cur.lastrowid
    advice.created_at = created_at
    advice.feedback = feedback
    return advice


def row_to_advice(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "topic": row["topic"],
        "feedback": row["feedback"],
        "summary": row["summary"],
        "actions": json.loads(row["actions"]),
        "risk_level": row["risk_level"],
        "sentiment": {"label": row["sentiment_label"], "score": row["sentiment_score"]},
        "recommendation": row["recommendation"],
    }


init_db()


def analyze_sentiment(text: str) -> Dict[str, Any]:
    result = sentiment_model(text, truncation=True)[0]
    label = result["label"].upper()
    score = float(result["score"])
    if score < NEUTRAL_THRESHOLD:
        label = "NEUTRAL"
    return {"label": label, "score": round(score, 4)}


def detect_topic(text: str) -> Optional[str]:
    """Return the policy area with the most whole-word keyword matches."""
    text = text.lower()
    best, best_hits = None, 0
    for name, info in TOPICS.items():
        hits = sum(
            1 for kw in info["keywords"]
            if re.search(rf"\b{re.escape(kw)}s?\b", text)
        )
        if hits > best_hits:
            best, best_hits = name, hits
    return best


def bump_risk(risk: str) -> str:
    i = RISK_ORDER.index(risk)
    return RISK_ORDER[min(i + 1, len(RISK_ORDER) - 1)]


def generate_policy_advice(text: str, topic: str) -> PolicyAdvice:
    sentiment = analyze_sentiment(text)
    area = detect_topic(f"{topic} {text}")

    if area:
        info = TOPICS[area]
        actions = list(info["actions"])
        risk = info["risk"]
        recommendation = info["recommendation"]
    elif sentiment["label"] == "NEGATIVE":
        actions = ["Investigate complaints", "Engage stakeholders", "Publish timeline for remediation"]
        risk = "medium"
        recommendation = "Investigate the issue and take necessary action."
    else:
        actions = ["Monitor feedback", "Keep stakeholders informed"]
        risk = "low"
        recommendation = "No urgent action needed; keep monitoring."

    # very negative feedback raises the risk one level
    if sentiment["label"] == "NEGATIVE" and sentiment["score"] >= 0.95:
        risk = bump_risk(risk)

    summary = (
        f"{(area or topic).title()}: {sentiment['label'].lower()} public sentiment "
        f"({sentiment['score'] * 100:.0f}% confidence), {risk} risk."
    )

    return PolicyAdvice(
        topic=area or topic,
        summary=summary,
        actions=actions,
        risk_level=risk,
        sentiment=sentiment,
        recommendation=recommendation,
    )


@app.get("/")
def home():
    return {"message": "API is running"}


@app.post("/analyze")
def analyze(feedback: Feedback):
    sentiment = analyze_sentiment(feedback.text)
    area = detect_topic(feedback.text)
    recommendation = (
        TOPICS[area]["recommendation"] if area
        else "Investigate the issue and take necessary action."
    )
    return {"feedback": feedback.text, "sentiment": sentiment, "recommendation": recommendation}


@app.post("/advise")
def advise(req: PolicyRequest):
    text = req.context if req.context else req.topic
    advice = generate_policy_advice(text, req.topic)
    advice = save_analysis(advice, req.context)
    return advice.model_dump()


@app.get("/history")
def history(limit: int = 50):
    limit = max(1, min(limit, 200))
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [row_to_advice(r) for r in rows]


@app.delete("/history/{analysis_id}")
def delete_one(analysis_id: int):
    with closing(get_db()) as conn:
        cur = conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return {"deleted": analysis_id}


@app.delete("/history")
def delete_all():
    with closing(get_db()) as conn:
        conn.execute("DELETE FROM analyses")
        conn.commit()
    return {"deleted": "all"}
