import os
import json
import uuid
from pathlib import Path

from flask import Flask, render_template, request, jsonify, session
from werkzeug.utils import secure_filename
import anthropic
from pdf_parser import extract_text_from_file

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(32).hex())

UPLOAD_FOLDER = Path(__file__).parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "gif", "txt", "docx", "csv", "xlsx"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_session_dir() -> Path:
    if "session_id" not in session:
        session["session_id"] = uuid.uuid4().hex
    d = UPLOAD_FOLDER / session["session_id"]
    d.mkdir(exist_ok=True)
    return d


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload/policy", methods=["POST"])
def upload_policy():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type"}), 400

    filename = secure_filename(file.filename)
    dest = get_session_dir() / f"policy_{filename}"
    file.save(str(dest))

    try:
        text = extract_text_from_file(str(dest))
    except Exception as e:
        return jsonify({"error": f"Could not parse file: {e}"}), 422

    # Store extracted text for later use
    (get_session_dir() / "policy_text.txt").write_text(text, encoding="utf-8")

    return jsonify({
        "success": True,
        "filename": filename,
        "preview": text[:2000] + ("…" if len(text) > 2000 else ""),
        "length": len(text),
    })


@app.route("/upload/checklist", methods=["POST"])
def upload_checklist():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type"}), 400

    filename = secure_filename(file.filename)
    dest = get_session_dir() / f"checklist_{filename}"
    file.save(str(dest))

    try:
        text = extract_text_from_file(str(dest))
    except Exception as e:
        return jsonify({"error": f"Could not parse file: {e}"}), 422

    (get_session_dir() / "checklist_text.txt").write_text(text, encoding="utf-8")

    return jsonify({
        "success": True,
        "filename": filename,
        "preview": text[:2000] + ("…" if len(text) > 2000 else ""),
        "length": len(text),
    })


@app.route("/analyze", methods=["POST"])
def analyze():
    session_dir = get_session_dir()
    policy_path = session_dir / "policy_text.txt"
    checklist_path = session_dir / "checklist_text.txt"

    if not policy_path.exists():
        return jsonify({"error": "Please upload an insurance policy first"}), 400
    if not checklist_path.exists():
        return jsonify({"error": "Please upload a checklist first"}), 400

    policy_text = policy_path.read_text(encoding="utf-8")
    checklist_text = checklist_path.read_text(encoding="utf-8")

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        return jsonify({"error": "ANTHROPIC_API_KEY environment variable is not set"}), 500

    client = anthropic.Anthropic(api_key=api_key)

    prompt = f"""You are an insurance policy analyst. You have been given:

1. An insurance policy document
2. A checklist that needs to be completed based on the policy

Your job is to carefully read the insurance policy and fill out every item on the checklist using information found in the policy.

For each checklist item:
- If you find the relevant information in the policy, fill it in with the specific details (policy numbers, dates, amounts, coverages, etc.)
- If the information is not found in the policy, mark it as "NOT FOUND IN POLICY"
- If the item is partially covered, provide what you can find and note what is missing

Return your response as a JSON array where each element has:
- "item": the original checklist item/question
- "status": one of "complete", "partial", "not_found"
- "answer": your answer with specific details from the policy
- "reference": a brief quote or section reference from the policy that supports your answer (or null if not found)

IMPORTANT: Return ONLY the JSON array, no other text.

---
INSURANCE POLICY:
{policy_text}

---
CHECKLIST:
{checklist_text}
"""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=8192,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = message.content[0].text.strip()

        # Try to parse JSON from the response
        # Handle cases where the model wraps JSON in markdown code blocks
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            # Remove first and last lines (``` markers)
            lines = [l for l in lines if not l.strip().startswith("```")]
            response_text = "\n".join(lines)

        results = json.loads(response_text)

        return jsonify({"success": True, "results": results})

    except json.JSONDecodeError:
        # If JSON parsing fails, return raw text
        return jsonify({
            "success": True,
            "results": None,
            "raw_response": message.content[0].text,
        })
    except anthropic.APIError as e:
        return jsonify({"error": f"API error: {e}"}), 502


@app.route("/reset", methods=["POST"])
def reset():
    session_dir = get_session_dir()
    if session_dir.exists():
        import shutil
        shutil.rmtree(str(session_dir))
    session.clear()
    return jsonify({"success": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
