import requests

response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "llama3:8b",
        "prompt": "how many tokens do i have if i am using improt request module of python to get response form local ollama",
        "stream": False
    }
)

print(response.json()["response"])