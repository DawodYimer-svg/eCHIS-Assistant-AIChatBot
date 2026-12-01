import os
from pathlib import Path
import logging 

logging.basicConfig(level=logging.INFO, format='[%(asctime)s]: %(message)s:')


list_of_files = [
    "src/__init__.py",
    "src/helper.py",
    "src/prompt.py",
    "src/rag.py",
    "src/auth.py",
    ".env",
    "setup.py",
    # "Notebooks/template.ipynb",
    "app.py",
    "store_index.py",
    "telegram_webhook.py",
    "set_commands.py",
    "template.py",
    "telegram_bot.py",
    "static/.gitkeep",
    "templates/chatBot.html",
    "templates/login.html",
    "templates/register.html",
    "templates/forgot_password.html",
    "templates/reset_password.html",
    "templates/resend.html",
    "static/images/logo-v01.png",
    "static/images/supervisory-app.wenp",
    "static/style.css",
    "Data/knowledge_base.pdf"

]


for filepath in list_of_files:
   filepath = Path(filepath)
   filedir, filename = os.path.split(filepath)

   if filedir !="":
      os.makedirs(filedir, exist_ok=True)
      logging.info(f"Creating directory; {filedir} for the file {filename}")

   if (not os.path.exists(filepath)) or (os.path.getsize(filepath) == 0):
      with open(filepath, 'w') as f:
         pass
         logging.info(f"Creating empty file: {filepath}")

   else:
      logging.info(f"{filename} is already created")
      