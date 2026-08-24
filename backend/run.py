import os
import sys
import uvicorn

# Ensure the backend directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    print("Starting Secure City FastAPI Backend Server...")
    print("API Documentation: http://127.0.0.1:8000/docs")
    print("Health Endpoint:   http://127.0.0.1:8000/api/health")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
