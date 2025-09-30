import asyncio
import json
from typing import Dict, Any, Optional, List, AsyncGenerator
from datetime import datetime
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.logging import LoggerMixin


class CerebrasService(LoggerMixin):
    """Cerebras AI integration service with real API calls"""
    
    def __init__(self):
        super().__init__()
        self.api_key = settings.CEREBRAS_API_KEY
        self.base_url = settings.CEREBRAS_BASE_URL
        self.default_model = settings.CEREBRAS_DEFAULT_MODEL
        self._client: Optional[httpx.AsyncClient] = None
    
    async def initialize(self):
        """Initialize HTTP client"""
        self._client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "CrewNexus/1.0.0"
            },
            timeout=httpx.Timeout(60.0, connect=10.0)
        )
        self.log_operation("cerebras_service_initialized")
    
    async def cleanup(self):
        """Cleanup HTTP client"""
        if self._client:
            await self._client.aclose()
            self.log_operation("cerebras_service_cleanup")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def generate_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        response_format: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Generate completion using Cerebras AI"""
        
        model = model or self.default_model
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
            
        if response_format:
            payload["response_format"] = response_format
        
        try:
            self.log_operation("generating_completion", model=model, message_count=len(messages))
            
            response = await self._client.post(
                f"{self.base_url}/chat/completions",
                json=payload
            )
            
            response.raise_for_status()
            
            if stream:
                return {"stream": True, "response": response}
            
            result = response.json()
            
            # Log token usage
            if "usage" in result:
                usage = result["usage"]
                self.log_operation(
                    "completion_generated",
                    model=model,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    total_tokens=usage.get("total_tokens")
                )
            
            return result
            
        except httpx.HTTPError as e:
            self.log_error(e, "cerebras_api_error", status_code=getattr(e, 'status_code', None))
            raise
        except Exception as e:
            self.log_error(e, "completion_generation_error")
            raise
    
    async def stream_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> AsyncGenerator[str, None]:
        """Stream completion from Cerebras AI"""
        
        model = model or self.default_model
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": True
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        try:
            self.log_operation("streaming_completion", model=model)
            
            async with self._client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        
                        try:
                            chunk = json.loads(data)
                            if "choices" in chunk and chunk["choices"]:
                                delta = chunk["choices"][0].get("delta", {})
                                if "content" in delta:
                                    yield delta["content"]
                        except json.JSONDecodeError:
                            continue
                            
        except httpx.HTTPError as e:
            self.log_error(e, "cerebras_streaming_error")
            raise
        except Exception as e:
            self.log_error(e, "streaming_completion_error")
            raise
    
    async def list_models(self) -> List[Dict[str, Any]]:
        """List available Cerebras models"""
        
        try:
            self.log_operation("listing_models")
            
            response = await self._client.get(f"{self.base_url}/models")
            response.raise_for_status()
            
            result = response.json()
            models = result.get("data", [])
            
            self.log_operation("models_listed", model_count=len(models))
            return models
            
        except httpx.HTTPError as e:
            self.log_error(e, "cerebras_models_error")
            # Return fallback models if API fails
            return [
                {"id": "llama3.1-8b", "object": "model", "owned_by": "cerebras"},
                {"id": "llama3.1-70b", "object": "model", "owned_by": "cerebras"},
            ]
        except Exception as e:
            self.log_error(e, "models_listing_error")
            return []
    
    async def check_health(self) -> Dict[str, Any]:
        """Check Cerebras API health"""
        
        try:
            start_time = datetime.utcnow()
            
            # Try a simple completion
            response = await self.generate_completion(
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=1
            )
            
            end_time = datetime.utcnow()
            response_time = (end_time - start_time).total_seconds()
            
            return {
                "status": "healthy",
                "response_time_seconds": response_time,
                "models_available": len(await self.list_models())
            }
            
        except Exception as e:
            self.log_error(e, "health_check_error")
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    def format_messages_for_agent(
        self,
        system_prompt: str,
        user_message: str,
        context: Optional[str] = None,
        chat_history: Optional[List[Dict[str, str]]] = None
    ) -> List[Dict[str, str]]:
        """Format messages for agent interaction"""
        
        messages = []
        
        # System prompt
        messages.append({"role": "system", "content": system_prompt})
        
        # Chat history
        if chat_history:
            messages.extend(chat_history)
        
        # Context
        if context:
            messages.append({
                "role": "system",
                "content": f"Context: {context}"
            })
        
        # User message
        messages.append({"role": "user", "content": user_message})
        
        return messages
    
    async def structured_completion(
        self,
        messages: List[Dict[str, str]],
        response_schema: Dict[str, Any],
        model: Optional[str] = None,
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """Generate structured completion with JSON schema"""
        
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "structured_response",
                "schema": response_schema
            }
        }
        
        result = await self.generate_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            response_format=response_format
        )
        
        # Parse the structured response
        content = result["choices"][0]["message"]["content"]
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Fallback: try to extract JSON from the response
            import re
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except:
                    pass
            
            # If all else fails, return the raw content in a structured format
            return {"response": content}