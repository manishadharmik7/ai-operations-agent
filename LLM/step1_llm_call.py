from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()

sys_msg = "Act as IT Helpdesk Assistant"
user_msg= "how many leaves i have left in this year?"

response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": user_msg}
    ],
    temperature=0
)

print(response.choices[0].message.content)
print(response.usage)

# import requests
# import os

# from dotenv import load_dotenv

# print(load_dotenv(override=True))

# api_key = os.environ.get("GROQ_API_KEY")
# url = "https://api.groq.com/openai/v1/models"

# headers = {
#     "Authorization": f"Bearer {api_key}",
#     "Content-Type": "application/json"
# }

# response = requests.get(url, headers=headers)

# print(response.json())