import os
from dotenv import load_dotenv

from langchain_pinecone import PineconeVectorStore
from langchain_groq import ChatGroq
# from langchain_google_genai import ChatGoogleGenerativeAI
# from langchain_openai import ChatOpenAI
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate

from src.helper import download_hugging_face_embeddings
from src.prompt import system_prompt

from langchain_core.output_parsers import StrOutputParser
import re

load_dotenv()  # reads PINECONE_API_KEY, GROQ_API_KEY, GROQ_MODEL from .env

INDEX_NAME = "echis-bot"


embeddings = download_hugging_face_embeddings()

docsearch = PineconeVectorStore.from_existing_index(
    index_name=INDEX_NAME,
    embedding=embeddings,
)

retriever = docsearch.as_retriever(
    search_type="similarity_score_threshold",
    search_kwargs={"k": 10, "score_threshold": 0.35},
)

llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
    temperature=0.45,          
    max_retries=3,
)

prompt = ChatPromptTemplate.from_messages(
    [("system", system_prompt), ("human", "{input}")]
)
question_answer_chain = create_stuff_documents_chain(llm=llm, prompt=prompt)
rag_chain = create_retrieval_chain(retriever, question_answer_chain)

LANG_NAMES = {"en": "English", "am": "Amharic", "om": "Afaan Oromo"}

NO_INFO = {
    "en": "Sorry, I couldn't find this in the eCHIS knowledge base.",
    "am": "ይቅርታ፣ ይህንን በeCHIS የእውቀት ቋት ውስጥ ማግኘት አልቻልኩም።",
    "om": "Dhiifama, kana kuusaa beekumsa eCHIS keessatti argachuu hin dandeenye.",
}
rewrite_prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Rewrite the user's question as 3 short search queries for a knowledge base "
     "about the eCHIS health information system. Remove question words such as "
     "'how', 'what', 'steps to'. Keep key terms and abbreviations exactly as written "
     "(for example HC, Action Card). Make one query that expands the abbreviations. "
     "Keep the same language as the question. Output one query per line and nothing else."),
    ("human", "{question}"),
])
rewriter = rewrite_prompt | llm | StrOutputParser()
def multi_retrieve(question: str, max_docs: int = 8):
    queries = [question]
    try:
        lines = rewriter.invoke({"question": question}).splitlines()
        queries += [l.strip("-•* ").strip() for l in lines if l.strip()][:4]
    except Exception as e:
        print("Rewrite failed, using original question:", e)

    unique = {}
    for q in queries:
        for d in retriever.invoke(q):
            unique.setdefault(d.page_content, d)  
    return list(unique.values())[:max_docs]

def clean_markdown(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.DOTALL)    # **bold**
    text = re.sub(r"__(.+?)__", r"\1", text, flags=re.DOTALL)        # __bold__
    text = re.sub(r"(?<!\w)\*(\S[^*\n]*?)\*(?!\w)", r"\1", text)     # *italic*
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)       # # headings
    text = re.sub(r"^\s*[*\-]\s+", "• ", text, flags=re.MULTILINE)   # bullet lists
    text = text.replace("`", "")                                     # inline code
    return text.strip()

def ask(question: str, lang: str = "en") -> str:
    docs = multi_retrieve(question)
    answer =question_answer_chain.invoke({
        "input": question,
        "context": docs,
        "language": LANG_NAMES.get(lang, "English"),
    })
    return clean_markdown(str(answer))