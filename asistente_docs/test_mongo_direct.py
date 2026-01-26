#!/usr/bin/env python3
"""
Direct MongoDB test to check chat document association
"""
from pymongo import MongoClient
from datetime import datetime

# Connect to MongoDB
client = MongoClient("mongodb://localhost:27017")
db = client['asistente_docs']
chats_col = db['chats']

print("Connected to MongoDB")
print(f"Database: {db.name}")
print(f"Collection: {chats_col.name}")

# Count existing chats
count = chats_col.count_documents({})
print(f"Total chats in DB: {count}")

# List all chats and their documents
print("\nExisting chats:")
for chat in chats_col.find({}, {"_id": 0}):
    print(f"Chat ID: {chat.get('id')}")
    print(f"  Title: {chat.get('title')}")
    print(f"  Documents: {len(chat.get('documents', []))}")
    print(f"  Document IDs: {chat.get('document_ids', [])}")
    if chat.get('documents'):
        for doc in chat['documents']:
            print(f"    - {doc.get('filename')} (id: {doc.get('id')}, chunks: {doc.get('chunks')})")
    print()

# Test document association
test_chat_id = "test_chat_" + str(int(datetime.now().timestamp()))
print(f"Creating test chat: {test_chat_id}")

# Create chat
chat_doc = {
    "id": test_chat_id,
    "title": "Test Chat for Document Association",
    "created_at": datetime.now().isoformat(),
    "updated_at": datetime.now().isoformat(),
    "last_used_at": datetime.now().isoformat(),
    "messages": [],
    "documents": [],
    "document_ids": []
}

result = chats_col.insert_one(chat_doc)
print(f"Inserted chat with _id: {result.inserted_id}")

# Add a document to the chat
test_doc = {
    "id": "test_doc_" + str(int(datetime.now().timestamp())),
    "filename": "test_document.pdf",
    "chunks": 25,
    "added_at": datetime.now().isoformat()
}

print(f"Adding document: {test_doc}")

# Update the chat to add the document
update_result = chats_col.update_one(
    {"id": test_chat_id},
    {
        "$push": {"documents": test_doc},
        "$addToSet": {"document_ids": test_doc["id"]},
        "$set": {
            "updated_at": datetime.now().isoformat(),
            "last_used_at": datetime.now().isoformat()
        }
    }
)

print(f"Update result: {update_result.modified_count} document(s) modified")

# Retrieve the chat to verify
updated_chat = chats_col.find_one({"id": test_chat_id}, {"_id": 0})
print(f"Updated chat: {updated_chat}")
print(f"Documents in chat: {len(updated_chat.get('documents', []))}")
print(f"Document IDs: {updated_chat.get('document_ids', [])}")

# Clean up
print("Cleaning up test data")
chats_col.delete_one({"id": test_chat_id})
print("Test completed successfully")