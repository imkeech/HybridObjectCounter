# app.py - Main FastAPI application
import os
import tempfile
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from core.detector import ImageCounterAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="ImageCounterAI API",
    description="AI-powered object detection and counting API using YOLO + LLM",
    version="1.0.0"
)

# Initialize detector
detector = ImageCounterAI()

@app.get("/")
async def serve_index():
    """Serve the main web interface"""
    return FileResponse("web_interface.html")

@app.post("/detect")
async def detect_objects(file: UploadFile = File(...)):
    """Detect and count objects in uploaded image"""
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as temp_file:
        content = await file.read()
        temp_file.write(content)
        temp_path = temp_file.name
    
    try:
        # Run detection
        result = detector.detect(temp_path)
        
        # Clean response
        response = {
            "filename": file.filename,
            "objects_detected": result.get("objects", []),
            "total_count": result.get("count", 0),
            "detection_method": result.get("detection_method", "unknown"),
            "details": result.get("details", {}),
            "success": "error" not in result
        }
        
        if "description" in result:
            response["description"] = result["description"]
        if "confidence" in result:
            response["confidence"] = result["confidence"]
        if "error" in result:
            response["error"] = result["error"]
        
        return JSONResponse(content=response)
        
    finally:
        # Clean up temporary file
        try:
            os.unlink(temp_path)
        except:
            pass

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "yolo_available": detector.yolo_available,
        "llm_available": detector.llm_available
    }



if __name__ == "__main__":
    import uvicorn
    print("Starting ImageCounterAI server...")
    print(f"YOLO available: {detector.yolo_available}")
    print(f"LLM available: {detector.llm_available}")
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)