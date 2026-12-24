from flask import Blueprint, jsonify, request
from app.security.auth import require_auth
from app.services.rag_assistant import answer_engineering_question, get_assistant_status

assistant_bp = Blueprint("assistant", __name__, url_prefix="/api/assistant")

EXAMPLE_PROMPTS = [
    "Which component currently has the highest risk?",
    "Why has the cooling system been flagged?",
    "What caused the abnormal vibration alert?",
    "Is this a mechanical anomaly or a suspected cyber incident?",
    "Which components should be inspected first?",
    "How has component health changed over recent simulated sessions?",
]


@assistant_bp.get("/status")
@require_auth
def status():
    return jsonify({**get_assistant_status(), "example_prompts": EXAMPLE_PROMPTS})


@assistant_bp.post("/ask")
@require_auth
def ask():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    if not question:
        return jsonify({"error": "Question is required"}), 400
    if len(question) > 600:
        return jsonify({"error": "Question must be under 600 characters"}), 400
    result = answer_engineering_question(question)
    return jsonify({"question": question, **result})
