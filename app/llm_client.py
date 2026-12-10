import os
from dotenv import load_dotenv
from openai import OpenAI
from langchain_openai import ChatOpenAI

load_dotenv()

LLM_MODEL = os.getenv("LLM_MODEL", default="openai/gpt-oss-20b")

client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key=os.getenv("LLM_API_KEY"),
    max_retries=5,      # retry 429 / network errors with exponential backoff
)

chat_model  = ChatOpenAI(
    model=LLM_MODEL,
    base_url=os.getenv("LLM_BASE_URL"),
    api_key=os.getenv("LLM_API_KEY"),
    temperature=0,  
    max_retries=5
)