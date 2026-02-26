from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from fastapi.responses import Response
import json
from typing import Any

class ResponseWrapperMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        # Skip wrapper for docs and openapi
        if request.url.path in ["/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
            
        response = await call_next(request)

        # Only wrap JSON responses (and successful ones for now, or all?)
        # User asked for specific format. Let's wrap 200-299.
        # But wait, streaming responses shouldn't be wrapped.
        
        if 200 <= response.status_code < 300:
            # Check content type
            content_type = response.headers.get("content-type", "")
            if "application/json" in content_type:
                # Efficiently handle body
                if hasattr(response, "body") and response.body:
                    body_content = response.body
                else:
                    body = [section async for section in response.body_iterator]
                    body_content = b"".join(body)

                try:
                    data = json.loads(body_content)
                except json.JSONDecodeError:
                    data = body_content.decode()

                formatted_response = {
                    "statusCode": response.status_code,
                    "data": data,
                    "message": "Success" 
                }
                
                new_headers = dict(response.headers)
                if "content-length" in new_headers:
                    del new_headers["content-length"]
                
                return JSONResponse(
                    content=formatted_response,
                    status_code=response.status_code,
                    headers=new_headers
                )
        
        return response
