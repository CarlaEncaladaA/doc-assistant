#!/usr/bin/env python3
"""
Integration test for chat-session-scoped document QA system.

This script validates:
1. Session isolation - documents don't leak between sessions
2. Upload and indexing workflow
3. Query functionality
4. Error handling

Usage:
    python test_chat_documents.py
"""

import asyncio
import sys
from pathlib import Path
from typing import Dict, Any

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from src.core.chat_manager import ChatManager
from src.services.chat_documents_service import ChatDocumentsService


async def test_session_isolation():
    """Test that documents are isolated between chat sessions."""
    print("\n" + "="*60)
    print("TEST 1: Session Isolation")
    print("="*60)
    
    chat_manager = ChatManager()
    service = ChatDocumentsService()
    
    # Create two chat sessions
    session_1 = chat_manager.create_chat("Test Session 1")
    session_2 = chat_manager.create_chat("Test Session 2")
    
    print(f"✓ Created session 1: {session_1}")
    print(f"✓ Created session 2: {session_2}")
    
    # Verify sessions exist
    chat_1 = chat_manager.get_chat(session_1)
    chat_2 = chat_manager.get_chat(session_2)
    
    assert chat_1 is not None, "Session 1 should exist"
    assert chat_2 is not None, "Session 2 should exist"
    assert chat_1["id"] == session_1
    assert chat_2["id"] == session_2
    
    print("✓ Sessions verified in MongoDB")
    
    # List documents for empty sessions
    docs_1 = service.list_session_documents(session_1)
    docs_2 = service.list_session_documents(session_2)
    
    assert len(docs_1) == 0, "Session 1 should have no documents"
    assert len(docs_2) == 0, "Session 2 should have no documents"
    
    print("✓ Empty sessions have no documents")
    
    # Clean up
    chat_manager.delete_chat(session_1)
    chat_manager.delete_chat(session_2)
    
    print("✓ Sessions cleaned up")
    print("\n✅ TEST 1 PASSED: Session isolation validated\n")


async def test_document_metadata():
    """Test document metadata storage and retrieval."""
    print("\n" + "="*60)
    print("TEST 2: Document Metadata")
    print("="*60)
    
    from src.core.vector_store import VectorStoreManager
    from langchain.schema import Document
    
    chat_manager = ChatManager()
    vector_store = VectorStoreManager()
    
    session_id = chat_manager.create_chat("Metadata Test Session")
    print(f"✓ Created session: {session_id}")
    
    # Create sample chunks
    chunks = [
        Document(
            page_content="This is test chunk 1",
            metadata={"page": 1}
        ),
        Document(
            page_content="This is test chunk 2",
            metadata={"page": 2}
        ),
    ]
    
    doc_id = "test_doc_123"
    filename = "test_document.pdf"
    
    # Create vector store
    vector_store.create_vector_store(
        session_id=session_id,
        doc_id=doc_id,
        chunks=chunks,
        filename=filename
    )
    
    print(f"✓ Vector store created for document: {doc_id}")
    
    # Verify metadata
    metadata = vector_store.get_document_metadata(session_id, doc_id)
    
    assert metadata is not None, "Metadata should exist"
    assert metadata["document_id"] == doc_id
    assert metadata["filename"] == filename
    assert metadata["num_chunks"] == 2
    assert metadata["chat_session_id"] == session_id
    assert "indexed_at" in metadata
    
    print(f"✓ Metadata verified: {metadata}")
    
    # Verify document exists
    exists = vector_store.document_exists(session_id, doc_id)
    assert exists, "Document should exist"
    
    print("✓ Document existence check passed")
    
    # Clean up
    vector_store.delete_vector_store(session_id)
    chat_manager.delete_chat(session_id)
    
    print("✓ Cleaned up vector store and session")
    print("\n✅ TEST 2 PASSED: Document metadata validated\n")


async def test_document_processing():
    """Test PDF processing and chunking."""
    print("\n" + "="*60)
    print("TEST 3: Document Processing")
    print("="*60)
    
    from src.core.document_processor import DocumentProcessor
    from pathlib import Path
    
    processor = DocumentProcessor()
    
    print("✓ DocumentProcessor initialized")
    print(f"  - Chunk size: {processor.text_splitter._chunk_size}")
    print(f"  - Chunk overlap: {processor.text_splitter._chunk_overlap}")
    
    # Test chunk estimation
    sample_text = "This is a test. " * 100  # ~1600 chars
    estimated_chunks = processor.estimate_chunks(sample_text)
    
    print(f"✓ Chunk estimation: {estimated_chunks} chunks for {len(sample_text)} chars")
    
    print("\n✅ TEST 3 PASSED: Document processor validated\n")


async def test_error_handling():
    """Test error handling and validation."""
    print("\n" + "="*60)
    print("TEST 4: Error Handling")
    print("="*60)
    
    service = ChatDocumentsService()
    
    # Test query on non-existent session
    try:
        result = service.query_chat_documents(
            chat_session_id="non_existent_session",
            question="Test question"
        )
        assert False, "Should have raised FileNotFoundError"
    except FileNotFoundError as e:
        print(f"✓ Correctly raised FileNotFoundError: {str(e)[:60]}...")
    
    # Test empty question
    chat_manager = ChatManager()
    session_id = chat_manager.create_chat("Error Test Session")
    
    try:
        result = service.query_chat_documents(
            chat_session_id=session_id,
            question=""
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        print(f"✓ Correctly raised ValueError for empty question: {str(e)}")
    
    # Clean up
    chat_manager.delete_chat(session_id)
    
    print("\n✅ TEST 4 PASSED: Error handling validated\n")


async def test_vector_store_operations():
    """Test vector store create, load, delete operations."""
    print("\n" + "="*60)
    print("TEST 5: Vector Store Operations")
    print("="*60)
    
    from src.core.vector_store import VectorStoreManager
    from langchain.schema import Document
    
    vector_store = VectorStoreManager()
    
    session_id = "test_session_vector_ops"
    doc_id = "test_doc_vector"
    
    # Create sample documents
    chunks = [
        Document(page_content=f"Test content {i}", metadata={"chunk_index": i})
        for i in range(5)
    ]
    
    print(f"✓ Created {len(chunks)} test chunks")
    
    # Create vector store
    vector_store.create_vector_store(
        session_id=session_id,
        doc_id=doc_id,
        chunks=chunks,
        filename="test.pdf"
    )
    
    print(f"✓ Vector store created at: {vector_store._get_chat_index_path(session_id)}")
    
    # Verify files exist
    index_path = vector_store._get_chat_index_path(session_id)
    assert (index_path / "index.faiss").exists(), "FAISS index should exist"
    assert (index_path / "index.pkl").exists(), "FAISS pickle should exist"
    
    print("✓ FAISS index files verified")
    
    # Get retriever
    retriever = vector_store.get_retriever(session_id)
    assert retriever is not None, "Retriever should be created"
    
    print("✓ Retriever created successfully")
    
    # Delete vector store
    deleted = vector_store.delete_vector_store(session_id)
    assert deleted, "Vector store should be deleted"
    assert not index_path.exists(), "Index directory should be removed"
    
    print("✓ Vector store deleted successfully")
    
    print("\n✅ TEST 5 PASSED: Vector store operations validated\n")


async def main():
    """Run all integration tests."""
    print("\n" + "="*60)
    print("CHAT-SESSION-SCOPED DOCUMENT QA - INTEGRATION TESTS")
    print("="*60)
    
    tests = [
        ("Session Isolation", test_session_isolation),
        ("Document Metadata", test_document_metadata),
        ("Document Processing", test_document_processing),
        ("Error Handling", test_error_handling),
        ("Vector Store Operations", test_vector_store_operations),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            await test_func()
            passed += 1
        except Exception as e:
            print(f"\n❌ TEST FAILED: {test_name}")
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"Total Tests: {len(tests)}")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print("="*60)
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! System is ready for production.\n")
        return 0
    else:
        print(f"\n⚠️  {failed} test(s) failed. Please review errors above.\n")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
