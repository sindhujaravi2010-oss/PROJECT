from flask import Flask, request, jsonify, send_from_directory
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
import os

from retriever import load_documents
from test_embedding import create_embedding
from similarity import cosine_similarity


# Project folder
BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

# Load environment variables
load_dotenv(BASE_DIR / ".env")


# Flask application
app = Flask(
    __name__,
    static_folder="frontend",
    static_url_path=""
)


# Load book documents
documents = load_documents()

# Create embeddings for documents
document_embeddings = {}

for filename, content in documents.items():
    if content.strip():
        document_embeddings[filename] = create_embedding(content)


# Chat model connection
client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)


# Homepage
@app.route("/")
def home():
    return send_from_directory("frontend", "index.html")


# Ask question from website
@app.route("/ask", methods=["POST"])
def ask():

    try:
        data = request.get_json()
        question = data.get("question", "").strip()

        if not question:
            return jsonify({
                "error": "Please enter a question."
            }), 400

        # Create question embedding
        question_embedding = create_embedding(question)

        # Calculate similarity scores
        scored_docs = []

        for filename, embedding in document_embeddings.items():
            score = cosine_similarity(
                question_embedding,
                embedding
            )

            scored_docs.append((score, filename))

        # Sort documents by similarity
        scored_docs.sort(reverse=True)

        # Select top 2 documents
        top_documents = scored_docs[:2]

        # Prepare context
        context = ""

        for score, filename in top_documents:
            context += f"\nDocument: {filename}\n"
            context += documents[filename]
            context += "\n\n"

        # Create prompt
        prompt = f"""
        Answer the customer's question using only
        the following bookstore information.

        If the information is not available in the
        documents, clearly say that you don't have
        that information.

        Context:
        {context}

        Customer Question:
        {question}
        """

        # Generate AI answer
        response = client.chat.completions.create(
            model=os.getenv("MODEL"),
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        answer = response.choices[0].message.content

        return jsonify({
            "answer": answer
        })

    except Exception as e:
        print("Error:", e)

        return jsonify({
            "error": "Unable to process your question."
        }), 500
# Run Flask server
if __name__ == "__main__":
    print("Bookstall Flask server is starting...")
    app.run(host="127.0.0.1", port=5000, debug=False)