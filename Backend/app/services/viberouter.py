import os
import re
import requests
from app.core.logger import setup_logger
from app.core.config import Config

logger = setup_logger(__name__)


def extract_from_code_blocks(text: str) -> str:
    """
    Извлекает контент из кодовых блоков (```json, ```html, ``` и т.д.).
    Если блоки не найдены, возвращает исходный текст.
    
    Args:
        text: Текст с потенциальными кодовыми блоками
        
    Returns:
        Извлеченный контент или исходный текст
    """
    if not text:
        return text
    
    # Ищем все кодовые блоки с языком (```json, ```html и т.д.)
    # Паттерн: ```язык\n...контент...\n```
    pattern_with_lang = r'```(?:json|html|xml|css|javascript|python|[a-z]+)?\s*\n(.*?)\n```'
    matches = re.findall(pattern_with_lang, text, re.DOTALL | re.IGNORECASE)
    
    if matches:
        # Если нашли несколько блоков, берем самый длинный
        # (обычно это основной контент, а не примеры)
        longest_match = max(matches, key=len)
        logger.info(f"Extracted content from code block (length: {len(longest_match)})")
        return longest_match.strip()
    
    # Если не нашли, возвращаем оригинал
    logger.debug("No code blocks found, returning original text")
    return text.strip()


def call_viberouter(model: str, system_prompt: str, user_prompt: str, temp=0.5, max_tokens=1024):
    """
    Call the Viberouter API for chat completions.
    
    Args:
        model: The model to use for generation
        system_prompt: System prompt to guide the model's behavior
        user_prompt: User prompt containing the actual request
        temp: Temperature for generation (default 0.5)
        max_tokens: Maximum number of tokens to generate (default 1024)
    
    Returns:
        Generated content from the API response
    """
    headers = {
        "Authorization": f"Bearer {os.getenv('VIBEROUTER_KEY')}", 
        "Content-Type": "application/json"
    }
    
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": temp,
        "max_tokens": max_tokens
    }
    
    try:
        logger.info(f"Calling Viberouter API with model: {model}, temp: {temp}, max_tokens: {max_tokens}")
        logger.debug(f"System prompt length: {len(system_prompt)}, User prompt length: {len(user_prompt)}")
        
        response = requests.post(
            "https://api.viberouter.dev/v1/chat/completions", 
            json=body, 
            headers=headers,
            timeout=60  # Add timeout
        )
        
        # Log response status
        logger.info(f"Viberouter API response status: {response.status_code}")
        
        # Log raw response for debugging
        raw_response = response.text
        logger.debug(f"Raw response (first 500 chars): {raw_response[:500]}")
        
        # Check if request was successful
        response.raise_for_status()
        
        # Parse response
        response_data = response.json()
        logger.debug(f"Parsed response keys: {response_data.keys() if response_data else 'None'}")
        
        # Validate response structure
        if not response_data:
            logger.error("Empty response from Viberouter API")
            raise ValueError("Empty response from Viberouter API")
        
        if "choices" not in response_data:
            logger.error(f"Missing 'choices' in response. Full response: {response_data}")
            raise ValueError(f"Invalid response format: missing 'choices'. Response: {response_data}")
        
        if not response_data["choices"]:
            # Provide more context about why choices might be empty
            error_msg = "Empty choices array in response. "
            if "error" in response_data:
                error_msg += f"API Error: {response_data['error']}"
                logger.error(f"API returned error: {response_data['error']}")
            else:
                error_msg += "The model might have encountered an issue processing the request."
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        if "message" not in response_data["choices"][0]:
            logger.error(f"Missing 'message' in choices[0]. Choice: {response_data['choices'][0]}")
            raise ValueError(f"Invalid response format: missing 'message' in choices[0]. Response: {response_data}")
        
        message = response_data["choices"][0]["message"]
        logger.debug(f"Message keys: {message.keys() if isinstance(message, dict) else 'Not a dict'}")
        
        # Handle reasoning models (like deepseek-r1t2-chimera) that output in 'reasoning' field
        # and regular models that output in 'content' field
        raw_content = None
        if "content" in message and message["content"]:
            raw_content = message["content"]
            logger.info("Using 'content' field from response")
        elif "reasoning" in message and message["reasoning"]:
            raw_content = message["reasoning"]
            logger.info("Using 'reasoning' field from response")
        else:
            logger.error(f"No valid content found. Message: {message}")
            raise ValueError(f"Invalid response format: missing both 'content' and 'reasoning' in message, or both are empty. Message: {message}")
        
        # Extract content from code blocks if present
        content = extract_from_code_blocks(raw_content)
        
        logger.info(f"Successfully extracted content (length: {len(content)})")
        logger.debug(f"Content preview (first 200 chars): {content[:200]}")
        
        return content
        
    except requests.exceptions.Timeout:
        logger.error("Viberouter API request timed out after 60 seconds")
        raise Exception("Viberouter API request timed out after 60 seconds")
    except requests.exceptions.RequestException as e:
        logger.error(f"Viberouter API request failed: {str(e)}")
        raise Exception(f"Viberouter API request failed: {str(e)}")
    except (KeyError, IndexError, TypeError) as e:
        logger.error(f"Failed to parse Viberouter API response: {str(e)}")
        raise Exception(f"Failed to parse Viberouter API response: {str(e)}")
    except ValueError as e:
        # Re-raise ValueError with context
        raise Exception(f"Viberouter API response validation failed: {str(e)}")


def call_viberouter_with_fallback(
    model: str, 
    system_prompt: str, 
    user_prompt: str, 
    temp=0.5, 
    max_tokens=1024,
    use_fallback=True
):
    """
    Call Viberouter API with automatic fallback to alternative model on failure.
    
    Args:
        model: Primary model to use
        system_prompt: System prompt
        user_prompt: User prompt
        temp: Temperature
        max_tokens: Max tokens
        use_fallback: Whether to try fallback model on failure
    
    Returns:
        Generated content from API
    """
    try:
        return call_viberouter(model, system_prompt, user_prompt, temp, max_tokens)
    except Exception as e:
        logger.error(f"Primary model {model} failed: {str(e)}")
        
        if use_fallback and model != Config.FALLBACK_MODEL:
            logger.warning(f"Trying fallback model: {Config.FALLBACK_MODEL}")
            try:
                return call_viberouter(
                    Config.FALLBACK_MODEL, 
                    system_prompt, 
                    user_prompt, 
                    temp, 
                    max_tokens
                )
            except Exception as fallback_error:
                logger.error(f"Fallback model also failed: {str(fallback_error)}")
                raise Exception(f"Both primary ({model}) and fallback ({Config.FALLBACK_MODEL}) models failed")
        else:
            raise