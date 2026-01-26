import sys
sys.path.append('src')
try:
    from pymongo import MongoClient
    client = MongoClient('mongodb://localhost:27017/')
    db = client['asistente_docs']
    chats = db['chats']
    print('Connected to MongoDB')
    print('Total chats:', chats.count_documents({}))
    for chat in chats.find().limit(3):
        print(f'Chat: {chat.get("id")}, docs: {len(chat.get("documents", []))}')
        if chat.get('documents'):
            for doc in chat['documents']:
                print(f'  - {doc.get("filename")}, id: {doc.get("id")}')
except ImportError as e:
    print('Import error:', e)
except Exception as e:
    print('Error:', e)