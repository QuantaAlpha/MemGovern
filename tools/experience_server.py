#!/usr/bin/env python3
"""
Experience Server
Provides semantic search and experience retrieval endpoints.
"""
from flask import Flask, request, jsonify
import chromadb
from chromadb import Documents, EmbeddingFunction, Embeddings
from sentence_transformers import SentenceTransformer
import json
import os
import logging

# ================= Configuration =================
# NOTE: All paths are configurable via environment variables so the server can be
# started from any working directory.
DB_DIR = os.environ.get("DB_DIR", "./chroma_db_experience")
JSON_DATA_PATH = os.environ.get("JSON_DATA_PATH", "./experience_data.json")
MODEL_PATH = os.environ.get("MODEL_PATH", "./models/Qwen3-Embedding-0.6B")
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "9030"))
# =================================================

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Global resources
collection = None
experience_data = {}

# Custom embedding class for standalone server operation
class LocalQwenEmbedding(EmbeddingFunction):
    def __init__(self, model_path):
        self.model = SentenceTransformer(model_path, trust_remote_code=True)

    def __call__(self, input: Documents) -> Embeddings:
        embeddings = self.model.encode(input, normalize_embeddings=True)
        return embeddings.tolist()

def init_service():
    """Load resources"""
    global collection, experience_data
    try:
        logger.info("Loading Knowledge Base JSON...")
        logger.info(f"JSON_DATA_PATH={JSON_DATA_PATH}")
        if os.path.exists(JSON_DATA_PATH):
            with open(JSON_DATA_PATH, 'r', encoding='utf-8') as f:
                experience_data = json.load(f)
        else:
            logger.error(f"JSON file not found at {JSON_DATA_PATH}")
            return False

        logger.info("Initializing ChromaDB...")
        logger.info(f"DB_DIR={DB_DIR}")
        logger.info(f"MODEL_PATH={MODEL_PATH}")
        # Initialize embedding model (CPU inference)
        emb_fn = LocalQwenEmbedding(MODEL_PATH)
        
        client = chromadb.PersistentClient(path=DB_DIR)
        collection = client.get_collection(
            name="experience_knowledge",
            embedding_function=emb_fn
        )
        logger.info("Service Initialized Successfully.")
        return True
    except Exception as e:
        logger.error(f"Initialization Failed: {e}")
        return False

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "docs_count": collection.count() if collection else 0})

@app.route('/search', methods=['POST'])
def search():
    """
    Tool 1 endpoint: Semantic search
    Input: {"query": "...", "top_k": 5}
    """
    try:
        data = request.get_json()
        query = data.get('query', '')
        top_k = data.get('top_k', 5)

        if not query:
            return jsonify({"success": False, "error": "Missing query"}), 400
        if collection is None:
            return jsonify({"success": False, "error": "Server not initialized"}), 500

        # Trace tool calls in the server logs (useful for reproducing runs)
        try:
            logger.info(f"[TOOL] /search top_k={top_k} query={str(query)[:200]!r}")
        except Exception:
            pass

        results = collection.query(
            query_texts=[query],
            n_results=top_k
        )

        formatted = []
        if results['ids']:
            for i, doc_id in enumerate(results['ids'][0]):
                meta = results['metadatas'][0][i]
                score = results['distances'][0][i]
                exp_item = experience_data.get(doc_id, {}) if isinstance(experience_data, dict) else {}
                
                formatted.append({
                    "id": doc_id,  # repo + issue_id
                    "score": score,
                    "content_preview": meta.get('content_preview', 'No preview available'),
                    "bug_description": exp_item.get("bug_description"),
                })

        return jsonify({
            "success": True,
            "results": formatted
        })
    except Exception as e:
        logger.error(f"Search Error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/get_experience', methods=['GET'])
def get_experience():
    """
    Tool 2 endpoint: Get detailed experience (fix_experience)
    Input: URL param ?id=...
    """
    unique_id = request.args.get('id')
    if not unique_id:
        return jsonify({"success": False, "error": "Missing id parameter"}), 400
    try:
        logger.info(f"[TOOL] /get_experience id={str(unique_id)[:200]!r}")
    except Exception:
        pass

    item = experience_data.get(unique_id)
    if item:
        # Return fix_experience and basic metadata
        return jsonify({
            "success": True, 
            "data": {
                "id": unique_id,
                "bug_description": item.get("bug_description"),
                "fix_experience": item.get("fix_experience"),
                "repo": item.get("repo"),
                "issue_id": item.get("issue_id")
            }
        })
    else:
        return jsonify({"success": False, "error": "ID not found"}), 404

if __name__ == '__main__':
    if init_service():
        logger.info(f"Starting Experience Server on {HOST}:{PORT}")
        app.run(host=HOST, port=PORT)
    else:
        logger.error("Failed to start service.")
