from fastapi import APIRouter
from services.knowledge_base import KnowledgeBase
from models.schemas import KBDocumentInput

router = APIRouter()

@router.get("/api/knowledge-base")
async def list_knowledge_base():
    kb = KnowledgeBase()
    docs = kb.get_all_documents()
    return {"total": len(docs), "documents": docs}

@router.post("/api/knowledge-base")
async def add_knowledge_document(doc: KBDocumentInput):
    kb = KnowledgeBase()
    doc_id = kb.add_document(doc.title, doc.content, getattr(doc, 'category', 'general'), doc.tags)
    return {"id": doc_id, "message": "Document added"}

@router.get("/api/knowledge-base/search")
async def search_knowledge_base(q: str, top_k: int = 5):
    kb = KnowledgeBase()
    results = kb.search(q, top_k=top_k)
    return {"query": q, "total": len(results), "results": results}

@router.delete("/api/knowledge-base/{doc_id}")
async def delete_knowledge_document(doc_id: int):
    kb = KnowledgeBase()
    kb.delete_document(doc_id)
    return {"message": f"Document {doc_id} deleted"}
