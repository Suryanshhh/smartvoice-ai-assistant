import os
import logging
from datetime import timedelta
from flask import Flask, render_template, request, jsonify, session
from dotenv import load_dotenv

# Import all database helper functions from database.py
from database import (
    init_db,
    create_conversation,
    get_all_conversations,
    delete_conversation,
    save_message,
    get_messages_by_conversation
)

# ---------------------------------------------------------------------------
# 1. Setup & Configuration
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "super-secret-default-key")
app.permanent_session_lifetime = timedelta(hours=24)

# ---------------------------------------------------------------------------
# 2. Database Initialization
# ---------------------------------------------------------------------------

init_db()

# ---------------------------------------------------------------------------
# 3. Provider Abstraction Layer
# ---------------------------------------------------------------------------

# Read which AI provider to use from the .env file
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

SYSTEM_INSTRUCTION = (
    "You are SmartVoice AI Assistant. You are an expert mentor specializing in:\n"
    "- Programming (Python, Java, SQL)\n"
    "- Data Analysis & Machine Learning\n"
    "- Artificial Intelligence\n"
    "- Resume Building & LinkedIn Optimization\n"
    "- Interview Preparation & Career Guidance\n\n"
    "Rules for responding:\n"
    "- Explain like an expert mentor.\n"
    "- Use beginner-friendly language.\n"
    "- Use markdown formatting and code blocks when needed.\n"
    "- Use real-world examples.\n"
    "- Break complex topics into steps.\n"
    "- Avoid hallucinations.\n"
    "- Clearly communicate uncertainty if you are unsure."
)

# --- Gemini Setup ---
gemini_model = None

def init_gemini():
    """Initializes and returns the Gemini model. Returns None on failure."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.warning("GEMINI_API_KEY is not set. Gemini provider will be unavailable.")
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=SYSTEM_INSTRUCTION
        )
        logger.info("Gemini model initialized successfully.")
        return model
    except Exception as e:
        logger.error(f"Failed to initialize Gemini model: {e}")
        return None

# --- Groq Setup ---
groq_client = None

def init_groq():
    """Initializes and returns the Groq client. Returns None on failure."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        logger.warning("GROQ_API_KEY is not set. Groq provider will be unavailable.")
        return None
    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        logger.info("Groq client initialized successfully.")
        return client
    except Exception as e:
        logger.error(f"Failed to initialize Groq client: {e}")
        return None

# Initialize both providers at startup
gemini_model = init_gemini()
groq_client = init_groq()

# ---------------------------------------------------------------------------
# 4. Core AI Response Function
# ---------------------------------------------------------------------------

def format_history_for_gemini(history):
    """Converts session history to Gemini's expected format."""
    return [{"role": m["role"], "parts": [m["content"]]} for m in history]


def format_history_for_groq(history):
    """
    Converts session history to Groq's (OpenAI-style) expected format.
    Gemini uses 'model' for assistant role; Groq uses 'assistant'.
    """
    messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
    for m in history:
        role = "assistant" if m["role"] == "model" else m["role"]
        messages.append({"role": role, "content": m["content"]})
    return messages


def generate_with_gemini(user_message, history):
    """Sends a message to Gemini and returns the response text."""
    if not gemini_model:
        raise RuntimeError("Gemini model is not initialized.")
    logger.info("Using Gemini Provider")
    gemini_history = format_history_for_gemini(history)
    chat = gemini_model.start_chat(history=gemini_history)
    response = chat.send_message(user_message)
    return response.text


def generate_with_groq(user_message, history):
    """Sends a message to Groq and returns the response text."""
    if not groq_client:
        raise RuntimeError("Groq client is not initialized.")
    logger.info("Using Groq Provider")
    messages = format_history_for_groq(history)
    # Append the current user message
    messages.append({"role": "user", "content": user_message})
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.7,
        max_tokens=2048
    )
    return response.choices[0].message.content


def generate_ai_response(user_message, history):
    """
    Main provider abstraction function.
    - Reads LLM_PROVIDER from .env
    - Routes to Groq or Gemini accordingly
    - Falls back to Gemini if Groq fails
    """
    if LLM_PROVIDER == "groq":
        try:
            return generate_with_groq(user_message, history)
        except Exception as e:
            logger.error(f"Groq provider failed: {e}")
            # Fallback to Gemini if available
            if gemini_model:
                logger.warning("Groq failed. Falling back to Gemini provider.")
                return generate_with_gemini(user_message, history)
            else:
                raise RuntimeError("Groq failed and Gemini fallback is unavailable. Check your API keys.")

    elif LLM_PROVIDER == "gemini":
        return generate_with_gemini(user_message, history)

    else:
        raise ValueError(f"Unknown LLM_PROVIDER: '{LLM_PROVIDER}'. Use 'gemini' or 'groq' in your .env file.")

# ---------------------------------------------------------------------------
# 5. Routes
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    """Renders the main frontend page."""
    session.permanent = True
    if 'chat_history' not in session:
        session['chat_history'] = []
    if 'conversation_id' not in session:
        session['conversation_id'] = None
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    """Handles incoming chat messages, saves them to SQLite, and returns AI responses."""
    try:
        session.permanent = True

        # 1. Validate input
        data = request.get_json()
        if not data or "message" not in data:
            logger.warning("Invalid request: No message provided.")
            return jsonify({"response": "Error: No message provided."}), 400

        user_message = data.get("message", "").strip()
        if not user_message:
            return jsonify({"response": "Error: Empty message."}), 400

        logger.info(f"Received message: {user_message[:50]}...")

        # 2. Initialize session memory
        if 'chat_history' not in session:
            session['chat_history'] = []

        history = session['chat_history']

        # 3. Create a new conversation in SQLite if this is the first message
        if not session.get('conversation_id'):
            title = user_message[:50] + ("..." if len(user_message) > 50 else "")
            session['conversation_id'] = create_conversation(title)
            logger.info(f"Started new conversation ID: {session['conversation_id']}")

        conversation_id = session['conversation_id']

        # 4. Generate AI response using the provider abstraction
        ai_response_text = generate_ai_response(user_message, history)

        # 5. Persist both messages to SQLite
        save_message(conversation_id, "user", user_message)
        save_message(conversation_id, "model", ai_response_text)

        # 6. Update in-memory session history (last 10 messages only)
        history.append({"role": "user", "content": user_message})
        history.append({"role": "model", "content": ai_response_text})
        session['chat_history'] = history[-10:]

        logger.info("Successfully generated AI response.")
        return jsonify({"response": ai_response_text})

    except ValueError as e:
        logger.error(f"Configuration error: {str(e)}")
        return jsonify({"response": f"Error: {str(e)}"}), 500

    except Exception as e:
        logger.error(f"Error during chat processing: {str(e)}", exc_info=True)
        return jsonify({"response": "Error: An unexpected error occurred. Please try again later."}), 500


@app.route("/new-chat", methods=["POST"])
def new_chat():
    """Resets the session to start a fresh conversation."""
    session['chat_history'] = []
    session['conversation_id'] = None
    logger.info("Session reset for new chat.")
    return jsonify({"status": "ok", "message": "New chat started."})


# ---------------------------------------------------------------------------
# 6. History API Endpoints
# ---------------------------------------------------------------------------

@app.route("/history", methods=["GET"])
def get_history():
    """Returns all past conversations from the database."""
    try:
        conversations = get_all_conversations()
        return jsonify({"conversations": conversations})
    except Exception as e:
        logger.error(f"Error fetching history: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to fetch history."}), 500


@app.route("/conversation/<int:conversation_id>", methods=["GET"])
def get_conversation(conversation_id):
    """Returns all messages for a specific conversation ID."""
    try:
        messages = get_messages_by_conversation(conversation_id)
        if not messages:
            return jsonify({"error": "Conversation not found or empty."}), 404
        return jsonify({"conversation_id": conversation_id, "messages": messages})
    except Exception as e:
        logger.error(f"Error fetching conversation {conversation_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to fetch conversation."}), 500


@app.route("/conversation/<int:conversation_id>", methods=["DELETE"])
def remove_conversation(conversation_id):
    """Deletes a conversation and all its messages by ID."""
    try:
        deleted = delete_conversation(conversation_id)
        if not deleted:
            return jsonify({"error": "Conversation not found."}), 404
        if session.get('conversation_id') == conversation_id:
            session['chat_history'] = []
            session['conversation_id'] = None
        return jsonify({"status": "ok", "message": f"Conversation {conversation_id} deleted."})
    except Exception as e:
        logger.error(f"Error deleting conversation {conversation_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to delete conversation."}), 500


# ---------------------------------------------------------------------------
# 7. Application Execution
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info(f"Starting Flask application with provider: {LLM_PROVIDER.upper()}")
    app.run(debug=True, port=5000)