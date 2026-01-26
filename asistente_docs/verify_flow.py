"""
Complete flow verification for the Document Assistant.
Tests all major features in sequence.
"""
import requests
import json
import time
from pathlib import Path

API_BASE = "http://localhost:8000"

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'

def print_step(step_num, description):
    print(f"\n{Colors.BLUE}{'='*60}{Colors.RESET}")
    print(f"{Colors.BLUE}PASO {step_num}: {description}{Colors.RESET}")
    print(f"{Colors.BLUE}{'='*60}{Colors.RESET}\n")

def print_success(msg):
    print(f"{Colors.GREEN}✅ {msg}{Colors.RESET}")

def print_error(msg):
    print(f"{Colors.RED}❌ {msg}{Colors.RESET}")

def print_info(msg):
    print(f"{Colors.YELLOW}ℹ️  {msg}{Colors.RESET}")

# ============================================================
# PASO 1: Crear Chat (Sesión)
# ============================================================
def test_create_chat():
    print_step(1, "Crear Chat (Sesión)")
    
    try:
        response = requests.post(
            f"{API_BASE}/chats",
            json={"title": "Chat de Prueba"}
        )
        
        if response.status_code != 200:
            print_error(f"Error: {response.status_code} - {response.text}")
            return None
        
        data = response.json()
        chat_id = data.get("chat_id")
        
        print_success(f"Chat creado: {chat_id}")
        print_info(f"Título: {data.get('title')}")
        
        return chat_id
    except Exception as e:
        print_error(f"Error al crear chat: {e}")
        return None

# ============================================================
# PASO 2: Subir PDF Individual
# ============================================================
def test_upload_pdf(chat_id):
    print_step(2, "Subir PDF Individual")
    
    # Create a test PDF file
    test_pdf = Path("test_document.pdf")
    if not test_pdf.exists():
        print_info("Creando archivo PDF de prueba...")
        # Minimal PDF content
        pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>\nendobj\n4 0 obj\n<< >>\nstream\nBT\n/F1 12 Tf\n100 700 Td\n(Este es un documento de prueba) Tj\nET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\n0000000273 00000 n\ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n340\n%%EOF"
        with open(test_pdf, "wb") as f:
            f.write(pdf_content)
        print_success(f"Archivo de prueba creado: {test_pdf}")
    
    try:
        with open(test_pdf, "rb") as f:
            files = {"file": (test_pdf.name, f, "application/pdf")}
            response = requests.post(
                f"{API_BASE}/chats/{chat_id}/upload",
                files=files
            )
        
        if response.status_code != 200:
            print_error(f"Error: {response.status_code} - {response.text}")
            return None
        
        data = response.json()
        doc_id = data.get("doc_id")
        
        print_success(f"PDF subido: {doc_id}")
        print_info(f"Nombre: {test_pdf.name}")
        print_info(f"Estado: {data.get('status')}")
        
        return doc_id
    except Exception as e:
        print_error(f"Error al subir PDF: {e}")
        return None

# ============================================================
# PASO 3: Verificar Vectorización
# ============================================================
def test_verify_vectorization(chat_id, doc_id):
    print_step(3, "Verificar Vectorización del PDF")
    
    try:
        # Wait for processing
        print_info("Esperando procesamiento del documento...")
        time.sleep(3)
        
        # Check document status
        response = requests.get(
            f"{API_BASE}/documents/{doc_id}/status"
        )
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            print_success(f"Estado del documento: {status}")
            
            if status in ["ready", "processed", "done"]:
                print_success("✓ Documento vectorizado correctamente")
                return True
        
        # Get chat documents
        response = requests.get(
            f"{API_BASE}/chats/{chat_id}/documents"
        )
        
        if response.status_code == 200:
            data = response.json()
            documents = data.get("documents", [])
            print_success(f"Documentos en chat: {len(documents)}")
            for doc in documents:
                print_info(f"  - {doc.get('filename')} ({doc.get('num_chunks')} chunks)")
            return len(documents) > 0
        
        return False
    except Exception as e:
        print_error(f"Error al verificar vectorización: {e}")
        return False

# ============================================================
# PASO 4: Consultar con Documento Cargado
# ============================================================
def test_query_with_document(chat_id):
    print_step(4, "Consultar Información con Documento Cargado")
    
    try:
        response = requests.post(
            f"{API_BASE}/chats/{chat_id}/query",
            json={
                "question": "¿Qué información contiene este documento?",
                "stream": False
            }
        )
        
        if response.status_code != 200:
            print_error(f"Error: {response.status_code} - {response.text}")
            return False
        
        data = response.json()
        answer = data.get("answer", "")
        sources = data.get("sources", [])
        
        print_success("Respuesta recibida:")
        print(f"  {answer}\n")
        print_info(f"Fuentes utilizadas: {sources}")
        print_info(f"Documentos consultados: {data.get('doc_count')}")
        print_info(f"Tiempo de procesamiento: {data.get('processing_time'):.2f}s")
        
        return True
    except Exception as e:
        print_error(f"Error en consulta: {e}")
        return False

# ============================================================
# PASO 5: Eliminar PDF
# ============================================================
def test_delete_pdf(doc_id):
    print_step(5, "Eliminar PDF")
    
    try:
        response = requests.delete(
            f"{API_BASE}/documents/{doc_id}"
        )
        
        if response.status_code != 200:
            print_error(f"Error: {response.status_code} - {response.text}")
            return False
        
        data = response.json()
        print_success(f"Documento eliminado: {doc_id}")
        print_info(f"Mensaje: {data.get('message')}")
        
        return True
    except Exception as e:
        print_error(f"Error al eliminar PDF: {e}")
        return False

# ============================================================
# PASO 6: Subir Segundo PDF al Mismo Chat
# ============================================================
def test_upload_second_pdf(chat_id):
    print_step(6, "Subir Segundo PDF al Mismo Chat")
    
    try:
        # Create another test PDF
        pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>\nendobj\n4 0 obj\n<< >>\nstream\nBT\n/F1 12 Tf\n100 700 Td\n(Segundo documento de prueba) Tj\nET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\n0000000273 00000 n\ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n340\n%%EOF"
        
        files = {"file": ("second_test_document.pdf", pdf_content, "application/pdf")}
        
        response = requests.post(
            f"{API_BASE}/chats/{chat_id}/upload",
            files=files
        )
        
        print(f"DEBUG: Upload response status: {response.status_code}")
        print(f"DEBUG: Upload response text: {response.text}")
        
        if response.status_code != 200:
            print_error(f"Error: {response.status_code} - {response.text}")
            return None
        
        data = response.json()
        doc_id = data.get("doc_id")  # Changed from document_id
        print_success(f"Segundo PDF subido: {doc_id}")
        print_info(f"Nombre: {data.get('filename')}")
        print_info(f"Estado: {data.get('status')}")
        
        return doc_id
    except Exception as e:
        print_error(f"Error al subir segundo PDF: {e}")
        return None

# ============================================================
# PASO 7: Verificar Documentos del Chat
# ============================================================
def test_verify_chat_documents(chat_id):
    print_step(7, "Verificar Documentos Asociados al Chat")
    
    try:
        response = requests.get(
            f"{API_BASE}/chats/{chat_id}/documents"
        )
        
        if response.status_code != 200:
            print_error(f"Error: {response.status_code} - {response.text}")
            return False
        
        data = response.json()
        documents = data.get("documents", [])
        total = data.get("total_documents", 0)
        
        print_success(f"Total de documentos en chat: {total}")
        
        if total > 0:
            print_info("Documentos:")
            for doc in documents:
                print(f"  - {doc.get('filename')} (ID: {doc.get('doc_id')}, Chunks: {doc.get('num_chunks')})")
            return True
        else:
            print_info("No hay documentos asociados al chat")
            return False
    except Exception as e:
        print_error(f"Error al verificar documentos: {e}")
        return False

# ============================================================
# MAIN FLOW
# ============================================================
def main():
    print(f"\n{Colors.BLUE}")
    print("╔═══════════════════════════════════════════════════════════════╗")
    print("║     VERIFICACIÓN COMPLETA DEL FLUJO DE ASISTENTE DE DOCS      ║")
    print("╚═══════════════════════════════════════════════════════════════╝")
    print(f"{Colors.RESET}\n")
    
    results = {}
    
    # Step 1: Create chat
    chat_id = test_create_chat()
    if not chat_id:
        print_error("No se puede continuar sin un chat válido")
        return
    results["crear_chat"] = True
    
    # Step 2: Upload single PDF
    doc_id = test_upload_pdf(chat_id)
    if not doc_id:
        print_error("No se puede continuar sin un documento válido")
        return
    results["subir_pdf"] = True
    
    # Step 3: Verify vectorization
    results["vectorizar_pdf"] = test_verify_vectorization(chat_id, doc_id)
    
    # Step 4: Query with document
    results["consultar_documento"] = test_query_with_document(chat_id)
    
    # Step 5: Delete PDF
    results["eliminar_pdf"] = test_delete_pdf(doc_id)
    
    # Step 6: Upload another PDF to same chat
    print(f"DEBUG: Using chat_id = {chat_id}")
    doc_id2 = test_upload_second_pdf(chat_id)
    results["subir_segundo_pdf"] = doc_id2 is not None
    
    # Step 7: Verify documents associated to chat
    results["verificar_documentos"] = test_verify_chat_documents(chat_id)
    
    # ============================================================
    # RESUMEN DE RESULTADOS
    # ============================================================
    print_step("FINAL", "Resumen de Resultados")
    
    all_passed = True
    for test_name, result in results.items():
        status = "✅ PASÓ" if result else "❌ FALLÓ"
        print(f"{status}: {test_name}")
        if not result:
            all_passed = False
    
    print(f"\n{Colors.BLUE}{'='*60}{Colors.RESET}")
    if all_passed:
        print(f"{Colors.GREEN}✅ TODOS LOS TESTS PASARON{Colors.RESET}")
    else:
        print(f"{Colors.RED}❌ ALGUNOS TESTS FALLARON{Colors.RESET}")
    print(f"{Colors.BLUE}{'='*60}{Colors.RESET}\n")

if __name__ == "__main__":
    main()
