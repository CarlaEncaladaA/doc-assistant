#!/usr/bin/env python3
"""
Simple test script to verify MongoDB chat repository operations
"""
import sys
import os
sys.path.append('src')

# Mock the settings
class MockSettings:
    MONGO_URI = "mongodb://localhost:27017"
    MONGO_DB_NAME = "asistente_docs"
    MONGO_CHAT_COLLECTION = "chats"

# Mock the config module
sys.modules['src.core.config'] = type('module', (), {'settings': MockSettings()})()

# Mock langchain_community to avoid import errors
sys.modules['langchain_community'] = type('module', (), {})
sys.modules['langchain_community.document_loaders'] = type('module', (), {})
sys.modules['langchain_text_splitters'] = type('module', (), {})
sys.modules['langchain.schema'] = type('module', (), {})

try:
    from pymongo import MongoClient
    from src.core.chat_repository_mongo import ChatRepositoryMongo

    # Test MongoDB connection
    client = MongoClient("mongodb://localhost:27017")
    db = client['asistente_docs']
    chats_col = db['chats']

    print("Connected to MongoDB")
    print(f"Database: {db.name}")
    print(f"Collection: {chats_col.name}")

    # Count existing chats
    count = chats_col.count_documents({})
    print(f"Total chats in DB: {count}")

    # List all chats
    for chat in chats_col.find({}, {"_id": 0}):
        print(f"Chat ID: {chat.get('id')}")
        print(f"  Title: {chat.get('title')}")
        print(f"  Documents: {len(chat.get('documents', []))}")
        print(f"  Document IDs: {chat.get('document_ids', [])}")
        if chat.get('documents'):
            for doc in chat['documents']:
                print(f"    - {doc.get('filename')} (id: {doc.get('id')})")
        print()

    # Test repository methods
    repo = ChatRepositoryMongo()

    # Create a test chat
    test_chat_id = "test_chat_123"
    print(f"Creating test chat: {test_chat_id}")
    repo.create_chat(test_chat_id, "Test Chat")

    # Add a test document
    test_doc = {
        "id": "test_doc_456",
        "filename": "test.pdf",
        "chunks": 10,
        "added_at": "2024-01-01T00:00:00Z"
    }
    print(f"Adding document to chat: {test_doc}")
    repo.add_document(test_chat_id, test_doc)

    # Get the chat back
    chat = repo.get_chat(test_chat_id)
    print(f"Retrieved chat: {chat}")

    # Get documents for chat
    docs = repo.get_documents_for_chat(test_chat_id)
    print(f"Documents for chat: {docs}")

    # Clean up
    print("Cleaning up test data")
    chats_col.delete_one({"id": test_chat_id})

    print("Test completed successfully")

except ImportError as e:
    print(f"Import error: {e}")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()