import os
import requests

url = os.getenv("API_URL", "http://127.0.0.1:5002/api")
payload = {"lots": ["L001"], "corners": [1, 10, 5, 7]}
response = requests.post(url, json=payload, timeout=(5, 60))
print(response.text)
response.raise_for_status()
