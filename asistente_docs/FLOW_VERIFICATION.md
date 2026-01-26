# Verificación Completa del Flujo del Asistente de Documentos

## Descripción
Este documento describe el proceso completo de verificación del asistente de documentos, incluyendo limpieza de datos, creación de chats, carga de PDFs, vectorización, consultas y eliminación.

## Requisitos Previos
- Python 3.9+
- FastAPI running en `http://localhost:8000`
- Ollama running (opcional, para LLM)
- Todas las dependencias instaladas: `pip install -r requirements.txt`

## Proceso de Verificación

### 1. LIMPIAR BASE DE DATOS VECTORIAL

**Propósito**: Eliminar todos los datos previos para comenzar con un estado limpio.

```bash
python clean_database.py
```

**Qué hace**:
- Elimina directorio `/data/vector_dbs` (vectores FAISS por documento)
- Elimina directorio `/data/faiss` (índices FAISS por chat)
- Elimina directorio `/data/uploads` (PDFs almacenados)
- Elimina directorio `/data/cache` (datos en caché)
- Elimina archivo `/data/chats.json` (historial de chats)
- Recrea los directorios vacíos

**Salida esperada**:
```
🧹 Limpiando base de datos y almacenamiento vectorial...
✅ Eliminado: /path/to/data/vector_dbs
✅ Recreado: /path/to/data/vector_dbs
✅ Eliminado: /path/to/data/uploads
✅ Recreado: /path/to/data/uploads
...
✅ Base de datos limpiada exitosamente
```

---

### 2. EJECUTAR VERIFICACIÓN DE FLUJO COMPLETO

**Propósito**: Verificar cada paso del flujo de la aplicación.

```bash
python verify_flow.py
```

---

## Flujo de Verificación Detallado

### PASO 1: Crear Chat (Sesión)
**Endpoint**: `POST /chats`  
**Body**: `{"title": "Chat de Prueba"}`

**Qué verifica**:
- ✅ Se crea un chat correctamente
- ✅ Se retorna un `chat_id`
- ✅ El chat se persiste en JSON

**Archivo**: `/data/chats.json`

---

### PASO 2: Subir PDF Individual
**Endpoint**: `POST /chats/{chat_id}/upload`  
**Body**: FormData con archivo PDF

**Qué verifica**:
- ✅ El PDF se sube correctamente
- ✅ Se genera un `doc_id`
- ✅ El archivo se guarda en `/data/uploads`

**Archivo guardado**: `/data/uploads/{doc_id}.pdf` (o similar)

---

### PASO 3: Vectorizar PDF Asociado a Chat
**Proceso**:
1. `DocumentProcessor` extrae texto del PDF
2. `VectorStoreManager` crea embeddings usando `sentence-transformers`
3. Se construye índice FAISS para búsqueda vectorial
4. El documento se asocia al chat

**Archivos creados**:
- `/data/vector_dbs/{doc_id}/index.faiss` (índice vectorial)
- `/data/vector_dbs/{doc_id}/metadata.json` (metadatos)

**Qué verifica**:
- ✅ El documento se vectoriza sin errores
- ✅ El documento se asocia al chat
- ✅ Se puede recuperar el `doc_id` desde el chat

---

### PASO 4: Consultar Información con Documento Cargado
**Endpoint**: `POST /chats/{chat_id}/query`  
**Body**: `{"question": "¿Qué información contiene este documento?", "stream": false}`

**Flujo**:
1. **Retrieval**: Se buscan fragmentos similares en FAISS
2. **RAG**: Se construye prompt con contexto
3. **LLM**: Ollama genera respuesta basada en contexto
4. **Response**: Se retorna respuesta con fuentes

**Qué verifica**:
- ✅ La búsqueda vectorial funciona
- ✅ El LLM genera respuesta
- ✅ Se identifican las fuentes correctamente

**Respuesta esperada**:
```json
{
  "answer": "El documento contiene...",
  "sources": ["document.pdf"],
  "doc_count": 1,
  "processing_time": 2.34
}
```

---

### PASO 5: Eliminar PDF
**Endpoint**: `DELETE /documents/{doc_id}`

**Qué verifica**:
- ✅ El documento se elimina de la base de datos
- ✅ Los archivos vectoriales se eliminan
- ✅ El documento se desasocia del chat

**Cambios**:
- Elimina `/data/vector_dbs/{doc_id}/`
- Actualiza `/data/chats.json` (remueve doc_id)

---

### PASO 6: Subir Carpeta con Múltiples PDFs
**Endpoint**: `POST /chats/{chat_id}/connect-folder`  
**Body**: FormData con múltiples PDFs (webkitdirectory o selección manual)

**Qué verifica**:
- ✅ Se aceptan múltiples archivos
- ✅ Se procesan en secuencia
- ✅ Cada PDF genera un `doc_id` único
- ✅ Todos se asocian al mismo chat
- ✅ Se mostrar progreso en tiempo real (SSE)

**Salida esperada**:
```json
{
  "status": "ok",
  "chat_id": "chat-uuid",
  "folder_id": "folder-uuid",
  "files_processed": 3,
  "total": 3,
  "doc_ids": ["doc-1", "doc-2", "doc-3"]
}
```

---

### PASO 7: Verificar Documentos Asociados al Chat
**Endpoint**: `GET /chats/{chat_id}/documents`

**Qué verifica**:
- ✅ Se retornan todos los documentos del chat
- ✅ Se incluye metadata (filename, chunks, etc.)
- ✅ El conteo es correcto

**Respuesta esperada**:
```json
{
  "chat_id": "chat-uuid",
  "total_documents": 3,
  "documents": [
    {"doc_id": "doc-1", "filename": "doc1.pdf", "num_chunks": 12},
    {"doc_id": "doc-2", "filename": "doc2.pdf", "num_chunks": 8},
    {"doc_id": "doc-3", "filename": "doc3.pdf", "num_chunks": 15}
  ],
  "folder_id": "folder-uuid"
}
```

---

### PASO 8: Consultar con Información de Carpeta
**Endpoint**: `POST /chats/{chat_id}/query`  
**Body**: `{"question": "Tu pregunta", "stream": true}`

**Flujo Mejorado**:
1. **Retrieval**: FAISS busca en TODOS los documentos del chat
2. **Context**: Se construye contexto con fragmentos más relevantes
3. **LLM**: Ollama genera respuesta informada
4. **Streaming**: Respuesta se envía en tiempo real (SSE)

**Qué verifica**:
- ✅ El streaming funciona correctamente
- ✅ Se utilizan todos los documentos para búsqueda
- ✅ La respuesta es coherente y completa
- ✅ Las fuentes identifican PDFs relevantes

---

## Estructura de Directorios Esperada Después de la Verificación

```
asistente_docs/
├── data/
│   ├── uploads/
│   │   ├── {doc_id_1}.pdf
│   │   ├── {doc_id_2}.pdf
│   │   └── {doc_id_3}.pdf
│   ├── vector_dbs/
│   │   ├── {doc_id_1}/
│   │   │   ├── index.faiss
│   │   │   └── metadata.json
│   │   ├── {doc_id_2}/
│   │   │   ├── index.faiss
│   │   │   └── metadata.json
│   │   └── {doc_id_3}/
│   │       ├── index.faiss
│   │       └── metadata.json
│   └── chats.json  # Base de datos de chats y documentos
├── clean_database.py
├── verify_flow.py
└── ...
```

---

## Flujo de Datos Simplificado

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. CREAR CHAT (Sesión)                                          │
│    POST /chats → chat_id                                        │
└──────────────────────┬──────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│ 2. SUBIR PDF O CARPETA CON PDFS                                 │
│    POST /chats/{chat_id}/upload (individual)                    │
│    POST /chats/{chat_id}/connect-folder (múltiple)              │
│    → doc_ids                                                    │
└──────────────────────┬──────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│ 3. PROCESAR Y VECTORIZAR DOCUMENTOS                             │
│    - DocumentProcessor: Extrae texto                            │
│    - SentenceTransformers: Crea embeddings                      │
│    - FAISS: Construye índice vectorial                          │
│    → Almacena en /data/vector_dbs/                              │
└──────────────────────┬──────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│ 4. ASOCIAR DOCUMENTOS AL CHAT                                   │
│    - Guarda referencia en chat.documents                        │
│    → Persiste en /data/chats.json                               │
└──────────────────────┬──────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│ 5. USUARIO HACE CONSULTA                                        │
│    POST /chats/{chat_id}/query                                  │
└──────────────────────┬──────────────────────────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        │                             │
    ┌───▼──────────────┐    ┌────────▼────────┐
    │ RETRIEVAL        │    │ LLM STREAMING   │
    ├──────────────────┤    ├─────────────────┤
    │ 1. Busca en FAISS│    │ 1. Formato RAG  │
    │ 2. Gets chunks   │    │ 2. Llama Ollama │
    │ 3. Scores docs   │    │ 3. Stream SSE   │
    └──────────────────┘    └─────────────────┘
        │                        │
        └────────────┬───────────┘
                     │
            ┌────────▼─────────┐
            │ RESPUESTA FINAL  │
            ├──────────────────┤
            │ - Respuesta      │
            │ - Fuentes        │
            │ - Tiempo         │
            └──────────────────┘
```

---

## Troubleshooting

### Los documentos no se asocian al chat
**Síntomas**: `total_documents: 0` en `/chats/{chat_id}/documents`

**Solución**:
1. Verifica logs: `python -c "import logging; logging.basicConfig(level=logging.DEBUG)"`
2. Revisa que `/data/chats.json` tenga la estructura correcta
3. Limpia y reinicia: `python clean_database.py`

### FAISS no encuentra documentos
**Síntomas**: Error en búsqueda vectorial

**Solución**:
1. Verifica que `/data/vector_dbs/{doc_id}/` existe
2. Verifica que `index.faiss` existe y tiene tamaño > 0
3. Reinicia el servicio

### LLM no responde
**Síntomas**: Error al consultar o respuesta vacía

**Solución**:
1. Verifica que Ollama está corriendo: `curl http://localhost:11434/api/tags`
2. Verifica `settings.LLM_ENABLED = True`
3. Revisa logs de Ollama

---

## Checklist de Verificación

- [ ] Base de datos limpiada correctamente
- [ ] Chat creado exitosamente
- [ ] PDF individual subido y vectorizado
- [ ] Consulta con documento retorna respuesta
- [ ] PDF eliminado correctamente
- [ ] Carpeta con múltiples PDFs subida
- [ ] Todos los PDFs de carpeta vectorizados
- [ ] Documentos visibles en `/chats/{chat_id}/documents`
- [ ] Consulta con múltiples documentos funciona
- [ ] Streaming de respuesta funciona
- [ ] Fuentes identificadas correctamente

---

## Comandos Útiles

```bash
# Limpiar todo
python clean_database.py

# Ejecutar verificación completa
python verify_flow.py

# Ver logs en detalle
python -c "import logging; logging.basicConfig(level=logging.DEBUG); exec(open('verify_flow.py').read())"

# Verificar estructura de datos
find data/ -type f | head -20

# Ver contenido de chats
cat data/chats.json | python -m json.tool
```

---

**Última actualización**: Enero 25, 2026
**Versión**: 1.0.0
