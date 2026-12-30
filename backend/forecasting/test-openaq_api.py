import requests
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("AIRGUARD_OPENAQ_API_KEY")

url = "https://api.openaq.org/v3/locations/8118"

headers = {
    "X-API-Key": API_KEY
}

response = requests.get(url, headers=headers)

print("Status Code:", response.status_code)

if response.status_code == 200:
    print("SUCCESS! OpenAQ API is connected.")
    print(response.json())
else:
    print("API connection failed.")
    print(response.text)