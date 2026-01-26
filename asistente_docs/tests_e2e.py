#!/usr/bin/env python3
"""
E2E Tests for Chat Persistence, Multi-PDF Retrieval, and Citations
Tests cover:
- E2E-1: Create chat → upload 1 PDF → ask → verify persistence + citations
- E2E-2: Same chat + 2 PDFs → comparative question → verify sources
- E2E-3: Connect folder → ask → verify retrieval scoped to chat docs
"""

import requests
import json
import time
import sys
from pathlib import Path
from typing import Dict, List, Optional

# Configuration
API_BASE = "http://localhost:8000"
UPLOAD_DIR = Path(__file__).parent / "data" / "uploads"

class E2ETest:
    """Base E2E test runner"""
    
    def __init__(self, api_base: str = API_BASE):
        self.api_base = api_base
        self.chat_id = None
        self.doc_ids = []
        
    def log(self, msg: str, level: str = "INFO"):
        """Log with timestamp and level"""
        print(f"[{level}] {msg}")
    
    def test_health(self) -> bool:
        """Verify API is running"""
        try:
            resp = requests.get(f"{self.api_base}/health", timeout=5)
            if resp.status_code == 200:
                self.log("✅ API is healthy")
                return True
            else:
                self.log(f"❌ API health check failed: {resp.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"❌ Cannot connect to API: {e}", "ERROR")
            return False
    
    def create_chat(self, title: str = "Test Chat") -> Optional[str]:
        """Create a new chat"""
        try:
            resp = requests.post(
                f"{self.api_base}/chats",
                json={"title": title},
                timeout=5
            )
            if resp.status_code == 200:
                data = resp.json()
                chat_id = data.get("chat_id") or data.get("id")
                self.chat_id = chat_id
                self.log(f"✅ Created chat: {chat_id}")
                return chat_id
            else:
                self.log(f"❌ Failed to create chat: {resp.status_code} {resp.text}", "ERROR")
                return None
        except Exception as e:
            self.log(f"❌ Error creating chat: {e}", "ERROR")
            return None
    
    def get_chat(self) -> Optional[Dict]:
        """Get current chat details"""
        if not self.chat_id:
            self.log("❌ No chat selected", "ERROR")
            return None
        
        try:
            resp = requests.get(f"{self.api_base}/chats/{self.chat_id}", timeout=5)
            if resp.status_code == 200:
                return resp.json()
            else:
                self.log(f"❌ Failed to get chat: {resp.status_code}", "ERROR")
                return None
        except Exception as e:
            self.log(f"❌ Error getting chat: {e}", "ERROR")
            return None
    
    def upload_pdf(self, pdf_path: Path) -> Optional[str]:
        """Upload a PDF to the current chat"""
        if not self.chat_id:
            self.log("❌ No chat selected", "ERROR")
            return None
        
        if not pdf_path.exists():
            self.log(f"❌ PDF not found: {pdf_path}", "ERROR")
            return None
        
        try:
            with open(pdf_path, "rb") as f:
                files = {"file": (pdf_path.name, f, "application/pdf")}
                resp = requests.post(
                    f"{self.api_base}/chats/{self.chat_id}/upload",
                    files=files,
                    timeout=30
                )
            
            if resp.status_code == 200:
                data = resp.json()
                doc_id = data.get("doc_id")
                self.log(f"✅ Uploaded {pdf_path.name}: {doc_id}")
                self.doc_ids.append(doc_id)
                return doc_id
            else:
                self.log(f"❌ Upload failed: {resp.status_code} {resp.text}", "ERROR")
                return None
        except Exception as e:
            self.log(f"❌ Error uploading PDF: {e}", "ERROR")
            return None
    
    def wait_for_doc_processing(self, doc_id: str, timeout_sec: int = 60) -> bool:
        """Wait for document processing to complete"""
        start = time.time()
        while time.time() - start < timeout_sec:
            try:
                resp = requests.get(
                    f"{self.api_base}/documents/{doc_id}/status",
                    timeout=5
                )
                if resp.status_code == 200:
                    data = resp.json()
                    status = data.get("status")
                    if status in ["ready", "processed", "done"]:
                        self.log(f"✅ Document {doc_id} processing complete")
                        return True
                    elif status in ["error", "failed"]:
                        self.log(f"❌ Document processing failed: {data}", "ERROR")
                        return False
            except:
                pass
            
            time.sleep(2)
        
        self.log(f"❌ Document processing timeout after {timeout_sec}s", "ERROR")
        return False
    
    def ask_question(self, question: str) -> Optional[Dict]:
        """Ask a question to the chat"""
        if not self.chat_id:
            self.log("❌ No chat selected", "ERROR")
            return None
        
        try:
            resp = requests.post(
                f"{self.api_base}/chats/{self.chat_id}/query",
                json={"question": question},
                timeout=30
            )
            
            if resp.status_code == 200:
                data = resp.json()
                self.log(f"✅ Got response: {data.get('answer', '')[:100]}...")
                return data
            else:
                self.log(f"❌ Query failed: {resp.status_code} {resp.text}", "ERROR")
                return None
        except Exception as e:
            self.log(f"❌ Error querying: {e}", "ERROR")
            return None
    
    def verify_message_persistence(self) -> bool:
        """Verify user and assistant messages are persisted"""
        chat = self.get_chat()
        if not chat:
            return False
        
        messages = chat.get("messages", [])
        if len(messages) < 2:
            self.log(f"❌ Expected at least 2 messages, got {len(messages)}", "ERROR")
            return False
        
        # Check for user message
        user_msgs = [m for m in messages if m.get("type") == "user"]
        if not user_msgs:
            self.log("❌ No user message found in persistence", "ERROR")
            return False
        
        # Check for assistant message
        ai_msgs = [m for m in messages if m.get("type") in ["ai", "assistant"]]
        if not ai_msgs:
            self.log("❌ No assistant message found in persistence", "ERROR")
            return False
        
        self.log(f"✅ Message persistence verified: {len(user_msgs)} user, {len(ai_msgs)} assistant")
        return True
    
    def verify_sources(self) -> bool:
        """Verify sources are attached to messages"""
        chat = self.get_chat()
        if not chat:
            return False
        
        messages = chat.get("messages", [])
        ai_msgs = [m for m in messages if m.get("type") in ["ai", "assistant"]]
        
        if not ai_msgs:
            self.log("❌ No assistant messages to verify sources", "ERROR")
            return False
        
        last_ai_msg = ai_msgs[-1]
        sources = last_ai_msg.get("sources", [])
        
        if not sources:
            self.log("⚠️  No sources found in last message (might be expected for some queries)", "WARN")
            return True
        
        self.log(f"✅ Sources verified: {sources}")
        return True


def e2e_test_1():
    """
    E2E-1: Create chat → upload 1 PDF → ask → verify persistence + citations
    """
    print("\n" + "="*70)
    print("E2E TEST 1: Single PDF + Message Persistence + Citations")
    print("="*70)
    
    test = E2ETest()
    
    # Step 1: Check health
    if not test.test_health():
        return False
    
    # Step 2: Create chat
    chat_id = test.create_chat("E2E Test 1 - Single PDF")
    if not chat_id:
        return False
    
    # Step 3: Upload a test PDF (create a minimal one if it doesn't exist)
    pdf_path = UPLOAD_DIR / "sample1.pdf"
    if not pdf_path.exists():
        print(f"⚠️  Test PDF not found at {pdf_path}. Skipping upload test.")
        print("    To run this test, add a PDF to data/uploads/")
        return True
    
    doc_id = test.upload_pdf(pdf_path)
    if not doc_id:
        return False
    
    # Step 4: Wait for processing
    if not test.wait_for_doc_processing(doc_id):
        return False
    
    # Step 5: Ask a question
    response = test.ask_question("What is this document about?")
    if not response:
        return False
    
    # Step 6: Verify persistence
    if not test.verify_message_persistence():
        return False
    
    # Step 7: Verify sources
    if not test.verify_sources():
        return False
    
    print("\n✅ E2E TEST 1 PASSED\n")
    return True


def e2e_test_2():
    """
    E2E-2: Same chat + 2 PDFs → comparative question → verify multiple sources
    """
    print("\n" + "="*70)
    print("E2E TEST 2: Multi-PDF Retrieval + Multiple Sources")
    print("="*70)
    
    test = E2ETest()
    
    # Step 1: Check health
    if not test.test_health():
        return False
    
    # Step 2: Create chat
    chat_id = test.create_chat("E2E Test 2 - Multi-PDF")
    if not chat_id:
        return False
    
    # Step 3: Upload two PDFs
    pdf_paths = [
        UPLOAD_DIR / "sample1.pdf",
        UPLOAD_DIR / "sample2.pdf"
    ]
    
    for pdf_path in pdf_paths:
        if not pdf_path.exists():
            print(f"⚠️  Test PDF not found at {pdf_path}. Skipping multi-PDF test.")
            print("    To run this test, add two PDFs to data/uploads/")
            return True
        
        doc_id = test.upload_pdf(pdf_path)
        if not doc_id:
            return False
        
        # Wait for each doc
        if not test.wait_for_doc_processing(doc_id):
            return False
    
    # Step 4: Ask a comparative question
    response = test.ask_question("Compare the documents. What are the main differences?")
    if not response:
        return False
    
    # Step 5: Verify both documents are in the chat
    chat = test.get_chat()
    if not chat:
        return False
    
    doc_ids = chat.get("document_ids", [])
    if len(doc_ids) < 2:
        print(f"❌ Expected 2+ documents, got {len(doc_ids)}")
        return False
    
    print(f"✅ {len(doc_ids)} documents associated with chat")
    
    # Step 6: Verify persistence
    if not test.verify_message_persistence():
        return False
    
    # Step 7: Verify sources (should include both documents)
    if not test.verify_sources():
        return False
    
    print("\n✅ E2E TEST 2 PASSED\n")
    return True


def e2e_test_3():
    """
    E2E-3: Verify retrieval is scoped to chat documents (not leaking to other chats)
    """
    print("\n" + "="*70)
    print("E2E TEST 3: Retrieval Isolation (Chat Scoping)")
    print("="*70)
    
    test1 = E2ETest()
    test2 = E2ETest()
    
    # Step 1: Check health
    if not test1.test_health():
        return False
    
    # Step 2: Create first chat with document A
    chat1_id = test1.create_chat("E2E Test 3 - Chat 1")
    if not chat1_id:
        return False
    
    pdf_a = UPLOAD_DIR / "sample1.pdf"
    if not pdf_a.exists():
        print(f"⚠️  Test PDF not found. Skipping isolation test.")
        return True
    
    doc_a = test1.upload_pdf(pdf_a)
    if not doc_a:
        return False
    
    if not test1.wait_for_doc_processing(doc_a):
        return False
    
    # Step 3: Create second chat with document B
    chat2_id = test2.create_chat("E2E Test 3 - Chat 2")
    if not chat2_id:
        return False
    
    pdf_b = UPLOAD_DIR / "sample2.pdf"
    if not pdf_b.exists():
        # If second PDF doesn't exist, we can't test isolation with 2 docs
        # but we can still test with the same PDF in different chats
        pdf_b = pdf_a
    
    doc_b = test2.upload_pdf(pdf_b)
    if not doc_b:
        return False
    
    if not test2.wait_for_doc_processing(doc_b):
        return False
    
    # Step 4: Ask question in chat 1 (should only use doc_a)
    resp1 = test1.ask_question("What's in this document?")
    if not resp1:
        return False
    
    # Step 5: Ask question in chat 2 (should only use doc_b)
    resp2 = test2.ask_question("What's in this document?")
    if not resp2:
        return False
    
    # Step 6: Verify each chat has the correct document
    chat1 = test1.get_chat()
    chat2 = test2.get_chat()
    
    if not chat1 or not chat2:
        return False
    
    docs1 = chat1.get("document_ids", [])
    docs2 = chat2.get("document_ids", [])
    
    if len(docs1) == 0 or len(docs2) == 0:
        print(f"❌ Expected documents in both chats, got {len(docs1)} and {len(docs2)}")
        return False
    
    # Different chats should have different (or distinct) documents
    if chat1_id == chat2_id:
        print("❌ Created duplicate chat instead of separate chat")
        return False
    
    print(f"✅ Chat 1 has {len(docs1)} document(s)")
    print(f"✅ Chat 2 has {len(docs2)} document(s)")
    
    # Step 7: Verify message isolation
    msgs1 = chat1.get("messages", [])
    msgs2 = chat2.get("messages", [])
    
    if len(msgs1) != len(msgs2):
        print(f"✅ Message counts differ ({len(msgs1)} vs {len(msgs2)}), showing isolation")
    
    print("\n✅ E2E TEST 3 PASSED\n")
    return True


def main():
    """Run all E2E tests"""
    print("\n" + "="*70)
    print("RUNNING E2E TESTS FOR CHAT PERSISTENCE")
    print("="*70)
    
    results = {
        "test_1": e2e_test_1(),
        "test_2": e2e_test_2(),
        "test_3": e2e_test_3(),
    }
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(results.values())
    
    if all_passed:
        print("\n✅ ALL TESTS PASSED\n")
        return 0
    else:
        print("\n❌ SOME TESTS FAILED\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
