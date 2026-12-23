from fastembed import TextEmbedding
from langchain_core.embeddings import Embeddings


class LocalEmbeddings(Embeddings):
    def __init__(self):
        self.model = TextEmbedding("BAAI/bge-small-en-v1.5")

    def embed_documents(self, texts):
        return [v.tolist() for v in self.model.passage_embed(texts)]

    def embed_query(self, text):
        return next(iter(self.model.query_embed(text))).tolist()
