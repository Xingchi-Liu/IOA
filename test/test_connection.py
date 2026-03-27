import requests

response = requests.post(
    "http://192.168.2.105:8888/v1/chat/completions",
    headers={"Authorization": "Bearer nothing", "Content-Type": "application/json"},
    json={"model": "Qwen2-7B-Instruct", "messages": [{"role": "user", "content": "Hello, how are you?"}]}
)
print(response.status_code, response.json())
