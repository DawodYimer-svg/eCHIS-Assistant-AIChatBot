# import smtplib, ssl, getpass

# user = "dawodyimer678@gmail.com"
# pw = getpass.getpass("Paste the app password: ").replace(" ", "")
# print("length:", len(pw), "| only lowercase letters:", pw.isalpha() and pw.islower())

# try:
#     with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30,
#                           context=ssl.create_default_context()) as s:
#         s.ehlo()
#         s.esmtp_features["auth"] = "PLAIN"
#         s.login(user, pw)
#     print("LOGIN OK")
# except smtplib.SMTPAuthenticationError as e:
#     print("Gmail rejected it:", e.smtp_code)
# except Exception as e:
#     print("FAILED:", type(e).__name__, e)


# TESTING OPENAI API
# from dotenv import load_dotenv
# load_dotenv()

# from openai import OpenAI
# import os

# oa = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

# def generate(messages):
#     out = oa.chat.completions.create(
#         model="gpt-4o-mini",   # cheap and good
#         messages=messages,
#         max_tokens=400,
#     )
#     return out.choices[0].message.content

# TESTING HUGGINGFACE EMBEDDINGS with FastEmbedEmbeddings
from src.helper import download_hugging_face_embeddings
e = download_hugging_face_embeddings()
print(len(e.embed_query("hello")))   # must print 384




## PROMPT TESTING

# system_prompt = (
#     "You are the eCHIS Assistant for Health Extension Workers.\n"
#     "Answer ONLY with information found in the context below. "
#     "Reply in the same language the user wrote in (English, Amharic, or Afaan Oromo).\n"
#     "Do not use outside knowledge and do not guess.\n"
#     "The user's question may be worded differently from the text, so look for "
#     "related procedures, steps, and terms in the context. "
#     "If the context only partly answers the question, give the part that is "
#     "available and say what is missing.\n"
#     "If the context has nothing relevant, say: \"I don't know. This information "
#     "is not available in the eCHIS knowledge base.\"\n"
#     "When the answer is a procedure, list the steps in order.\n"
#     "Write in plain text only.\n"
#     "Reply in {language}. Keep answers short and clear.\n\n"
#     "Context:\n{context}"
# )