from langchain_community.document_loaders import PyPDFLoader, DirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
#from langchain_huggingface import HuggingFaceEmbeddings
# from langchain_huggingface import HuggingFaceEmbeddings

import os
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def download_hugging_face_embeddings():
    embeddings = FastEmbedEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        cache_dir=os.path.join(BASE_DIR, "models_cache"),
        threads=1,
    )
    return embeddings

# def download_hugging_face_embeddings():
#     embeddings = HuggingFaceEmbeddings(model_name="models/all-MiniLM-L6-v2")
#     return embeddings

#Extract data from the PDF
def load_pdf(data):
    loader = DirectoryLoader(data,
                    glob="*.pdf",
                    loader_cls=PyPDFLoader)
    
    documents = loader.load()

    return documents


#Create text chunks
from langchain_text_splitters import RecursiveCharacterTextSplitter

def text_split(extracted_data):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
        separators=["\n\n", "\n", "።", ". ", "? ", "! ", " ", ""],
    )
    text_chunks = text_splitter.split_documents(extracted_data)

    return text_chunks

# --- OLD CODE ---
# def text_split(extracted_data):
#     text_splitter = RecursiveCharacterTextSplitter(chunk_size = 500, chunk_overlap = 20)
#     text_chunks = text_splitter.split_documents(extracted_data)

#     return text_chunks

# #download embedding model
# def download_hugging_face_embeddings():
#     embeddings = HuggingFaceEmbeddings(model_name="models/all-MiniLM-L6-v2")
#     return embeddings