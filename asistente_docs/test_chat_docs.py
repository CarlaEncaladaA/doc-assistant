#!/usr/bin/env python3
"""
Test script to check document association with chats
"""
from src.core.chat_manager import chat_manager
from src.core.config import settings

print(f'CHAT_STORAGE: {settings.CHAT_STORAGE}')
print(f'Repository type: {type(chat_manager.repo)}')

# Create a test chat
chat_id = chat_manager.create_chat('Test Chat')
print(f'Created chat: {chat_id}')

# Try to attach a document
chat_manager.attach_document_to_chat(chat_id, 'test-doc-123', 'test.pdf', 5)
print('Attached document')

# Check documents
docs = chat_manager.get_documents_for_chat(chat_id)
print(f'Documents for chat: {docs}')

# Get full chat
chat = chat_manager.get_chat(chat_id)
print(f'Full chat documents: {chat.get("documents", [])}')
print(f'Chat document_ids: {chat.get("document_ids", [])}')