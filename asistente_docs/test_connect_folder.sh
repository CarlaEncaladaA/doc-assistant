#!/bin/bash
# ============================================================
# TEST SCRIPT: Connect Local Folder of PDFs Feature
# ============================================================
#
# This script demonstrates how to use the new POST /documents/connect-folder
# endpoint to ingest multiple PDFs from a local folder into a chat session.
#
# REQUIREMENTS:
# 1. Backend running: python -m uvicorn src.api.app:app --reload
# 2. PDF_ROOT_DIR environment variable set (or default: data/pdf_library/)
# 3. Folder with PDFs created inside PDF_ROOT_DIR
#
# ============================================================

BASE_URL="http://localhost:8000"

# Step 1: Create a new chat (if needed)
echo "============================================================"
echo "Step 1: Creating a new chat"
echo "============================================================"

CHAT_RESPONSE=$(curl -s -X POST "$BASE_URL/chats" \
  -H "Content-Type: application/json" \
  -d '{}')

echo "Chat Response:"
echo "$CHAT_RESPONSE" | jq .

CHAT_ID=$(echo "$CHAT_RESPONSE" | jq -r '.[0].chat_id' 2>/dev/null || echo "")

if [ -z "$CHAT_ID" ] || [ "$CHAT_ID" == "null" ]; then
  echo "Error: Could not create chat. Please create one manually."
  exit 1
fi

echo "Created Chat ID: $CHAT_ID"
echo ""

# Step 2: Connect folder of PDFs to the chat
echo "============================================================"
echo "Step 2: Connecting folder of PDFs to chat"
echo "============================================================"
echo "Chat ID: $CHAT_ID"
echo "Folder: 'research/papers' (relative to PDF_ROOT_DIR)"
echo ""

FOLDER_RESPONSE=$(curl -s -X POST "$BASE_URL/documents/connect-folder" \
  -H "Content-Type: application/json" \
  -d "{
    \"chat_id\": \"$CHAT_ID\",
    \"relative_folder\": \"research/papers\",
    \"collection\": \"Research Papers\",
    \"recursive\": true,
    \"reindex\": false
  }")

echo "Folder Connection Response:"
echo "$FOLDER_RESPONSE" | jq .

echo ""

# Step 3: Extract response details
ADDED=$(echo "$FOLDER_RESPONSE" | jq '.added' 2>/dev/null || echo "0")
ASSOCIATED=$(echo "$FOLDER_RESPONSE" | jq '.associated_existing' 2>/dev/null || echo "0")
ERRORS=$(echo "$FOLDER_RESPONSE" | jq '.errors' 2>/dev/null || echo "[]")

echo "============================================================"
echo "Summary"
echo "============================================================"
echo "New documents added: $ADDED"
echo "Existing documents associated: $ASSOCIATED"
echo "Errors: $ERRORS"
echo ""

# Step 4: List documents for the chat (if endpoint exists)
echo "============================================================"
echo "Step 4: Querying the chat with ingested documents"
echo "============================================================"

QUERY_RESPONSE=$(curl -s -X POST "$BASE_URL/chats/$CHAT_ID/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the main topics covered in these papers?"
  }')

echo "Query Response:"
echo "$QUERY_RESPONSE" | jq .

echo ""
echo "============================================================"
echo "Test Complete!"
echo "============================================================"
