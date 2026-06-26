from flask import Flask, render_template, request, redirect, session, jsonify
from dotenv import dotenv_values
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from groq import Groq

# Load env
env = dotenv_values(".env")

app = Flask(__name__)
app.secret_key = env.get("SECRET_KEY", "defaultsecret")

api_key = env.get("GROQ_API_KEY")
if not api_key:
    raise ValueError("❌ GROQ_API_KEY missing in .env file!")

client = Groq(api_key=api_key)

SYSTEM_PROMPT = """
You are an advanced AI assistant like ChatGPT.
You can answer any topic: coding, maths, general knowledge, engineering, etc.
Give correct and helpful answers.
Be friendly and clear.
"""


# Database connection
def get_db():
    conn = sqlite3.connect("ingres_chatbot.db")
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        try:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, hashed_password)
            )
            conn.commit()
            conn.close()
            return redirect("/login")
        except:
            return "❌ Email already exists!"

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email=?", (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect("/chat")

        return "❌ Invalid login credentials!"

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/chat")
def chat_page():
    if "user_id" not in session:
        return redirect("/login")

    return render_template("chat.html", name=session["name"])


@app.route("/chat_history")
def chat_history():
    if "user_id" not in session:
        return jsonify([])

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT message, reply, timestamp FROM chats WHERE user_id=? ORDER BY id ASC",
        (session["user_id"],)
    )
    chats = cursor.fetchall()
    conn.close()

    history = []
    for row in chats:
        history.append({
            "message": row["message"],
            "reply": row["reply"],
            "timestamp": row["timestamp"]
        })

    return jsonify(history)


# Sidebar history (last 20 messages)
@app.route("/chat_sessions")
def chat_sessions():
    if "user_id" not in session:
        return jsonify([])

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, message, timestamp
        FROM chats
        WHERE user_id=?
        ORDER BY id DESC
        LIMIT 20
    """, (session["user_id"],))

    chats = cursor.fetchall()
    conn.close()

    sessions = []
    for row in chats:
        sessions.append({
            "id": row["id"],
            "title": row["message"][:30] + ("..." if len(row["message"]) > 30 else ""),
            "timestamp": row["timestamp"]
        })

    return jsonify(sessions)


# Load one chat when clicking sidebar item
@app.route("/load_chat/<int:chat_id>")
def load_chat(chat_id):
    if "user_id" not in session:
        return jsonify({})

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT message, reply, timestamp
        FROM chats
        WHERE id=? AND user_id=?
    """, (chat_id, session["user_id"]))

    chat = cursor.fetchone()
    conn.close()

    if chat:
        return jsonify({
            "message": chat["message"],
            "reply": chat["reply"],
            "timestamp": chat["timestamp"]
        })

    return jsonify({})


@app.route("/ask", methods=["POST"])
def ask():
    if "user_id" not in session:
        return jsonify({"reply": "❌ Please login first."})

    user_message = request.json.get("message")

    completion = client.chat.completions.create(
        model="llama3-70b-8192",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        temperature=0.7,
        max_tokens=400
    )

    bot_reply = completion.choices[0].message.content.strip()

    # Save to DB
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chats (user_id, message, reply) VALUES (?, ?, ?)",
        (session["user_id"], user_message, bot_reply)
    )
    conn.commit()
    conn.close()

    return jsonify({"reply": bot_reply})


if __name__ == "__main__":
    app.run(debug=True)