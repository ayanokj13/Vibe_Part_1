from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq
import os
import json

# --- CONFIGURATION ---
# Your Groq API Key (Keep this safe!)
GROQ_API_KEY = "KEY"
MODEL_ID = "llama-3.1-8b-instant"

# Initialize App & Client
app = FastAPI()
client = Groq(api_key=GROQ_API_KEY)

# --- SECURITY (CORS) ---
# This allows your Angular app (localhost:4200) to talk to this Python script
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- DATA MODEL ---
class AdRequest(BaseModel):
    platform: str
    objective: str
    brand: str
    product: str
    category: str
    price: str
    audience: str
    vibe: str
    highlights: str
    ingredients: str

# --- API ENDPOINT ---
@app.post("/generate-ads")
async def generate_ads(request: AdRequest):
    print(f"🔔 Generating Text for: {request.brand} - {request.product}")

    system_role = "You are a beauty marketing expert API. You output valid JSON only."
    
    user_prompt = f"""
    Generate 3 DISTINCT social media ad variations.
    
    PRODUCT DETAILS:
    - Product: {request.product} ({request.brand})
    - Objective: {request.objective}
    - Platform: {request.platform}
    - Vibe: {request.vibe}
    - Highlights: {request.highlights}
    - Audience: {request.audience}

    INSTRUCTIONS:
    - Return a JSON object with a key "variations" containing a list of 3 objects.
    - Keep body text under 250 characters.
    - Use emojis.
    
    JSON Schema:
    {{
        "variations": [
            {{
                "headline": "Headline 1",
                "body": "Body text...",
                "cta": "Call to action",
                "hashtags": ["#tag1", "#tag2"]
            }},
            {{
                "headline": "Headline 2",
                "body": "Body text...",
                "cta": "Call to action",
                "hashtags": ["#tag1", "#tag2"]
            }},
            {{
                "headline": "Headline 3",
                "body": "Body text...",
                "cta": "Call to action",
                "hashtags": ["#tag1", "#tag2"]
            }}
        ]
    }}
    """

    try:
        completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_role},
                {"role": "user", "content": user_prompt}
            ],
            model=MODEL_ID,
            temperature=0.7,
            max_tokens=1024,
            response_format={"type": "json_object"}
        )
        
        # Parse and return the JSON
        return json.loads(completion.choices[0].message.content)

    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # This runs the server on Port 8000
    uvicorn.run(app, host="127.0.0.1", port=8000)