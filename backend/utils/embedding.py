from loguru import logger

_model = None
_EMBEDDING_DIM = 768


def get_embedding_model():
    global _model
    if _model is None:
        from text2vec import SentenceModel
        _model = SentenceModel("shibing624/text2vec-base-chinese")
        logger.info("text2vec model loaded: shibing624/text2vec-base-chinese")
    return _model


def get_embeddings(text: str) -> list[float]:
    model = get_embedding_model()
    vec = model.encode(text)
    return vec.tolist()


def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    model = get_embedding_model()
    vecs = model.encode(texts)
    return [v.tolist() for v in vecs]


def get_embedding_dim() -> int:
    return _EMBEDDING_DIM
