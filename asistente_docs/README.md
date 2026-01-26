# 🚀 Local-First RAG Document Assistant (2026 Edition)

A production-ready application for intelligent PDF querying using **100% local AI** - following 2026 best practices for privacy-first RAG systems.

## 🎯 Características

- ✅ **100% Local & Private** - No cloud APIs, no data leakage
- 🚀 **Modern Stack** - LangChain + Ollama + FAISS + React
- 📚 **Multi-documento** - Query multiple PDFs simultaneously
- 🔒 **Offline-Capable** - Works without internet after setup
- 💰 **Completamente Gratuito** - Zero API costs
- 📱 **Full-Stack** - FastAPI backend + React frontend
- 💾 **Persistent** - FAISS indices saved to disk

## 🏗️ Tech Stack (2026 Pattern)

| Component | Technology | Purpose |
|-----------|------------|---------|
| **LLM** | Ollama (Llama 3, Gemma, DeepSeek-R1) | Local reasoning engine |
| **Embeddings** | HuggingFaceEmbeddings (all-MiniLM-L6-v2) | Local text-to-vector conversion |
| **Vector DB** | FAISS (CPU) | Local similarity search |
| **Orchestration** | LangChain | RAG pipeline management |
| **PDF Parser** | PyPDFLoader | Document extraction |
| **Backend** | FastAPI | REST API server |
| **Frontend** | React + Vite | User interface |

## 📁 Estructura del Proyecto

```
asistente_docs/
├── src/                          # Backend source code
│   ├── api/                      # FastAPI routes
│   │   ├── app.py               # App initialization
│   │   └── routes.py            # RetrievalQA endpoints
│   ├── core/                    # Core RAG logic
│   │   ├── document_processor.py # PyPDF + chunking
│   │   └── vector_store.py      # HuggingFace + FAISS
│   └── models/                  # LLM integration
│       └── llm.py              # Ollama via LangChain
├── frontend-react/              # React UI
│   └── src/
│       ├── pages/              # Home, Settings, Workspace
│       └── components/         # Chat, Upload, Documents
├── scripts/
│   └── demo_local_rag.py       # Standalone RAG demo
├── docs/
│   ├── LOCAL_RAG_ARCHITECTURE.md  # Architecture deep-dive
│   └── QUICKSTART_2026.md         # Quick start guide
├── data/                       # Generated data (gitignored)
│   ├── uploads/                # Original PDFs
│   └── vector_dbs/             # FAISS indices
├── main.py                     # Backend entry point
└── requirements.txt            # Python dependencies
```

## 🚀 Quick Start

### 1. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 2. Ejecutar la aplicación

**Opción A: Inicio automático (recomendado)**
```bash
python scripts/start_all.py
```

**Opción B: Solo API**
```bash
python main.py
```


### 3. Usar la interfaz web

- Automáticamente se abre en: http://localhost:3000/web_client.html
- O accede manualmente a la URL

### 4. Documentación de la API

- Documentación interactiva: http://localhost:8000/docs
- API REST: http://localhost:8000

## 📝 Uso de la API

### Cargar documento
```bash
curl -X POST "http://localhost:8000/upload" \\
  -F "file=@documento.pdf"
```

### Realizar consulta
```bash
curl -X POST "http://localhost:8000/query" \\
  -H "Content-Type: application/json" \\
  -d '{"question": "¿Cuál es el tema principal?"}'
```

### Listar documentos
```bash
curl "http://localhost:8000/documents"
```

## Configuración

La configuración se gestiona desde `src/core/config.py`:

- **Puertos**: API (8000), Web (3000)
- **Modelos**: LLM y embeddings
- **Directorios**: Datos y cache
- **Parámetros**: Chunks, temperatura, etc.

## Arquitectura

### Capas de la Aplicación

1. **API Layer** (`src/api/`): FastAPI routes y middleware
2. **Core Layer** (`src/core/`): Lógica de negocio y procesamiento
3. **Models Layer** (`src/models/`): Schemas y modelos de datos
4. **Frontend Layer** (`frontend/`): Interfaz web

### Flujo de Datos

1. **Upload**: PDF → DocumentProcessor → VectorStore → Cache
2. **Query**: Pregunta → VectorStore → LLM → Respuesta
3. **Storage**: Datos persistentes en `data/`

## Desarrollo

### Estructura Modular

- **Separación de responsabilidades**: Cada módulo tiene una función específica
- **Configuración centralizada**: Todo en `config.py`
- **Reutilización**: Componentes independientes y testeable
- **Escalabilidad**: Fácil agregar nuevas características

### Agregar Nuevas Funcionalidades

1. **Nuevo endpoint**: Agregar en `src/api/routes.py`
2. **Nueva lógica**: Crear en `src/core/`
3. **Nuevo modelo**: Definir en `src/models/schemas.py`
4. **Nueva configuración**: Añadir en `src/core/config.py`

## Scripts Disponibles

- `main.py`: Inicia solo la API REST
- `scripts/start_all.py`: Inicia API + interfaz web

## Dependencias Principales

- **FastAPI**: Framework web moderno
- **LangChain**: Framework para aplicaciones LLM
- **FAISS**: Base de datos vectorial
- **HuggingFace**: Embeddings gratuitos
- **sentence-transformers**: Modelos de embeddings

## Listo para usar

Tu asistente de documentos está completamente configurado y optimizado para consultas inteligentes súper rápidas y completamente gratuitas! 🚀

### Próximos pasos:

1. Sube tus documentos PDF
2. Realiza consultas inteligentes
3. Explora la API REST
4. Personaliza según tus necesidades