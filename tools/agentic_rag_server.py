#!/usr/bin/env python3
"""
ChromaDB Retrieval Service
Provides /search (semantic search) and /get_patch (exact retrieval) endpoints
Running on port 9012
"""

from flask import Flask, request, jsonify
import chromadb
from chromadb.utils import embedding_functions
import logging
import json
import os

# ================= Service Configuration =================
# Vector database configuration
LOCAL_MODEL_PATH = './data/issue_pr_v0/embedding'
DB_DIR = "./data/agentic_issue_db"
# Key-value mapping file path (ensure build_key_value_map.py has been run)
PATCH_MAP_PATH = './data/repo_pr_patch_map.json' 
# =========================================================

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Global variables
chroma_client = None
collection = None
embedding_function = None
repo_pr_patch_map = {}  # Memory mapping for exact queries

def load_patch_map():
    """Load Repo/PR# -> Patch key-value mapping file"""
    global repo_pr_patch_map
    try:
        if os.path.exists(PATCH_MAP_PATH):
            with open(PATCH_MAP_PATH, 'r', encoding='utf-8') as f:
                repo_pr_patch_map = json.load(f)
            logger.info(f"Loaded {len(repo_pr_patch_map)} patch records from {PATCH_MAP_PATH}")
            return True
        else:
            logger.error(f"Patch map file not found at {PATCH_MAP_PATH}. /get_patch will fail.")
            return False
    except Exception as e:
        logger.error(f"Failed to load patch map: {e}")
        return False

def init_chromadb():
    """Initialize ChromaDB"""
    global chroma_client, collection, embedding_function
    
    try:
        # Create embedding function
        embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=LOCAL_MODEL_PATH,
            device="cpu"
        )
        
        # Connect to database
        chroma_client = chromadb.PersistentClient(path=DB_DIR)
        collection = chroma_client.get_collection(
            name="github_pr_patch_data",
            embedding_function=embedding_function
        )
        
        logger.info("ChromaDB initialized successfully")
        return True
        
    except Exception as e:
        logger.error(f"Failed to initialize ChromaDB: {e}")
        return False

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "healthy", 
        "chromadb_connected": collection is not None,
        "patch_map_loaded": len(repo_pr_patch_map) > 0
    })

@app.route('/search', methods=['POST'])
def search_patches():
    """Tool 1 endpoint: Semantic search"""
    try:
        data = request.get_json()
        query = data.get('query', '')
        topk = data.get('topk', 3)
        
        if not query:
            return jsonify({"success": False, "error": "query parameter is required"}), 400
        
        # Execute search
        results = collection.query(
            query_texts=[query],
            n_results=topk
        )
        
        # Format results (return Repo, PR Number, Score only)
        formatted_results = []
        if results['metadatas']:
            for i, metadata in enumerate(results['metadatas'][0]):
                result = {
                    'repo': metadata.get('repo', ''),
                    'pr_number': str(metadata.get('pr_number', '')), 
                    "issue_content": str(metadata.get('issue_content', '')), 
                    "pr_title": str(metadata.get('pr_title', '')), 
                    "pr_content": str(metadata.get('pr_content', '')), 
                    'similarity_score': results['distances'][0][i] if results['distances'] else 0
                }
                formatted_results.append(result)
        
        return jsonify({
            "success": True,
            "results": formatted_results,
            "total_results": len(formatted_results)
        })
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/get_patch', methods=['POST'])
def get_patch_by_meta():
    """Tool 2 endpoint: Get patch by Repo and PR Number (using memory mapping)"""
    try:
        data = request.get_json()
        repo = data.get('repo')
        pr_number = data.get('pr_number')

        if not repo or not pr_number:
            return jsonify({"success": False, "error": "repo and pr_number are required"}), 400

        # Construct key: owner/repo#pr_number
        key = f"{repo}#{pr_number}"
        
        # Fast lookup from memory mapping
        patch_content = repo_pr_patch_map.get(key)

        if patch_content is not None:
            return jsonify({
                "success": True,
                "results": [{
                    'repo': repo,
                    'pr_number': pr_number,
                    'patch': patch_content
                }],
                "count": 1
            })
        else:
            return jsonify({
                "success": True,
                "results": [],
                "count": 0
            })

    except Exception as e:
        logger.error(f"Get patch error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

if __name__ == '__main__':
    # 1. Load patch mapping
    load_patch_map() 
    
    # 2. Initialize ChromaDB
    if not init_chromadb():
        exit(1)
    
    # 3. Start service
    logger.info("Starting ChromaDB Service on port 9012")
    app.run(host='0.0.0.0', port=9012, debug=False)
