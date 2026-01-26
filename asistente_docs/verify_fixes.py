#!/usr/bin/env python3
"""
Verification script to ensure all fixes have been properly applied.
Run this after deploying the fixes to confirm everything is in place.
"""

import os
import sys
from pathlib import Path

# Color codes for output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"
BOLD = "\033[1m"

def check_file_contains(file_path: Path, search_strings: list, description: str) -> bool:
    """Check if a file contains all the given strings."""
    if not file_path.exists():
        print(f"{RED}✗{RESET} {description}: FILE NOT FOUND ({file_path})")
        return False
    
    try:
        content = file_path.read_text(encoding='utf-8')
        
        missing = []
        for search_str in search_strings:
            if search_str not in content:
                missing.append(search_str)
        
        if missing:
            print(f"{RED}✗{RESET} {description}")
            for s in missing:
                print(f"    Missing: '{s[:60]}...'")
            return False
        
        print(f"{GREEN}✓{RESET} {description}")
        return True
    except Exception as e:
        print(f"{RED}✗{RESET} {description}: ERROR - {e}")
        return False


def check_file_exists(file_path: Path, description: str) -> bool:
    """Check if a file exists."""
    if file_path.exists():
        print(f"{GREEN}✓{RESET} {description}")
        return True
    else:
        print(f"{RED}✗{RESET} {description}: FILE NOT FOUND")
        return False


def main():
    print(f"\n{BOLD}{'='*70}{RESET}")
    print(f"{BOLD}VERIFICATION: Chat Persistence & Multi-PDF Retrieval Fixes{RESET}")
    print(f"{BOLD}{'='*70}{RESET}\n")
    
    root = Path(__file__).parent
    results = []
    
    # =========================================================
    # A) FRONTEND: Refresh behavior fix
    # =========================================================
    print(f"\n{BOLD}A) Frontend - Refresh Behavior Fix{RESET}")
    print("-" * 70)
    
    home_jsx = root / "frontend-react/src/pages/Home.jsx"
    results.append(check_file_contains(
        home_jsx,
        [
            "setIsCreatingChat(false); // ✅ NO crear chat automáticamente en refresh",
            "NO cargar automáticamente el último chat del localStorage",
            "Mostrar chat en blanco por defecto"
        ],
        "Frontend: Remove localStorage auto-load on refresh"
    ))
    
    # =========================================================
    # B) BACKEND: Message persistence with sources
    # =========================================================
    print(f"\n{BOLD}B) Backend - Message Persistence with Sources{RESET}")
    print("-" * 70)
    
    routes_py = root / "src/api/routes.py"
    results.append(check_file_contains(
        routes_py,
        [
            '"sources": source_details',
            'chat_manager.add_message(chat_id, {',
            '"filename": filename,',
            '"page_number": page_number,',
            '"doc_id": doc_id,',
            '"chunk_index": s.metadata.get("chunk_index", 0),'
        ],
        "Backend: Add sources persistence in routes.py"
    ))
    
    # =========================================================
    # C) DOCUMENT PROCESSOR: Metadata enrichment
    # =========================================================
    print(f"\n{BOLD}C) Document Processor - Metadata Enrichment{RESET}")
    print("-" * 70)
    
    doc_processor = root / "src/core/document_processor.py"
    results.append(check_file_contains(
        doc_processor,
        [
            'doc.metadata["doc_id"] = doc_id',
            'doc.metadata["filename"] = filename',
            'doc.metadata["page_number"] = page_number',
            'doc.metadata["chunk_index"] = idx',
            'doc.metadata["source"] = str(file_path)',
            "Enriquece cada chunk con metadata"
        ],
        "Document Processor: Enrich chunks with metadata"
    ))
    
    # =========================================================
    # D) MONGODB REPOSITORY: Sources support
    # =========================================================
    print(f"\n{BOLD}D) MongoDB Repository - Sources Support{RESET}")
    print("-" * 70)
    
    chat_repo_mongo = root / "src/core/chat_repository_mongo.py"
    results.append(check_file_contains(
        chat_repo_mongo,
        [
            'if msg.get("sources"):',
            'message_obj["sources"] = msg.get("sources", [])',
            "Si hay sources, persistirlos (para citations)"
        ],
        "MongoDB: Support sources in messages"
    ))
    
    # =========================================================
    # E) JSON REPOSITORY: Sources support (consistency)
    # =========================================================
    print(f"\n{BOLD}E) JSON Repository - Sources Support (Consistency){RESET}")
    print("-" * 70)
    
    chat_repo_json = root / "src/core/chat_repository_json.py"
    results.append(check_file_contains(
        chat_repo_json,
        [
            'if msg.get("sources"):',
            'message_obj["sources"] = msg.get("sources", [])',
            "Si hay sources, persistirlos (para citations)"
        ],
        "JSON: Support sources in messages"
    ))
    
    # =========================================================
    # F) OLLAMA WARMUP: Resilient retry logic
    # =========================================================
    print(f"\n{BOLD}F) Ollama Warmup - Resilient Retry Logic{RESET}")
    print("-" * 70)
    
    main_py = root / "main.py"
    results.append(check_file_contains(
        main_py,
        [
            "import time",
            "max_retries = 3",
            "retry_delay = 2",
            'for attempt in range(max_retries):',
            'timeout=(connect_timeout, read_timeout)',
            "Reintentando",
            "Timeout persistente"
        ],
        "Ollama Warmup: Retry logic with backoff"
    ))
    
    # =========================================================
    # G) E2E TESTS: Comprehensive test suite
    # =========================================================
    print(f"\n{BOLD}G) E2E Tests - Comprehensive Test Suite{RESET}")
    print("-" * 70)
    
    e2e_tests = root / "tests_e2e.py"
    results.append(check_file_exists(
        e2e_tests,
        "E2E Test file exists"
    ))
    
    if e2e_tests.exists():
        results.append(check_file_contains(
            e2e_tests,
            [
                "def e2e_test_1():",
                "def e2e_test_2():",
                "def e2e_test_3():",
                "E2E-1: Create chat → upload 1 PDF",
                "E2E-2: Same chat + 2 PDFs",
                "E2E-3: Verify retrieval is scoped"
            ],
            "E2E Tests: All three test scenarios present"
        ))
    
    # =========================================================
    # H) DOCUMENTATION: Guides and summaries
    # =========================================================
    print(f"\n{BOLD}H) Documentation{RESET}")
    print("-" * 70)
    
    fixes_summary = root / "FIXES_SUMMARY.md"
    testing_guide = root / "TESTING_GUIDE.md"
    impl_complete = root / "IMPLEMENTATION_COMPLETE.md"
    
    results.append(check_file_exists(
        fixes_summary,
        "Documentation: FIXES_SUMMARY.md"
    ))
    results.append(check_file_exists(
        testing_guide,
        "Documentation: TESTING_GUIDE.md"
    ))
    results.append(check_file_exists(
        impl_complete,
        "Documentation: IMPLEMENTATION_COMPLETE.md"
    ))
    
    # =========================================================
    # SUMMARY
    # =========================================================
    print(f"\n{BOLD}{'='*70}{RESET}")
    print(f"{BOLD}VERIFICATION SUMMARY{RESET}")
    print(f"{BOLD}{'='*70}{RESET}\n")
    
    passed = sum(results)
    total = len(results)
    
    print(f"Tests Passed: {passed}/{total}")
    
    if passed == total:
        print(f"\n{GREEN}{BOLD}✓ ALL CHECKS PASSED{RESET}")
        print(f"{GREEN}All fixes have been properly implemented.{RESET}\n")
        return 0
    else:
        failed = total - passed
        print(f"\n{RED}{BOLD}✗ {failed} CHECK(S) FAILED{RESET}")
        print(f"{RED}Some fixes are missing or incomplete. Please review.{RESET}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
