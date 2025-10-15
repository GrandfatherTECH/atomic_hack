"""
Тестовый скрипт для проверки работы Viberouter API
"""
import os
import sys
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()

# Добавляем путь к модулям приложения
sys.path.insert(0, os.path.dirname(__file__))

from app.services.viberouter import call_viberouter_with_fallback
from app.core.logger import setup_logger

logger = setup_logger(__name__)

def test_api():
    """Тестируем API с простым запросом"""
    
    models_to_test = [
        'deepseek-r1t2-chimera',
        'llama-3.1-8b-instruct-fp8',
        'qwen2.5-72b-instruct-fp8'
    ]
    
    system_prompt = "Ты - helpful assistant. Отвечай кратко и по делу."
    user_prompt = "Напиши короткий JSON с полями: title (заголовок теста), content (список из 3 пунктов)."
    
    for model in models_to_test:
        print(f"\n{'='*60}")
        print(f"Тестируем модель: {model}")
        print(f"{'='*60}")
        
        try:
            response = call_viberouter_with_fallback(
                model=model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temp=0.5,
                max_tokens=500,
                use_fallback=False  # Тестируем каждую модель отдельно
            )
            
            print(f"✓ Модель {model} работает!")
            print(f"Ответ (первые 200 символов):")
            print(response[:200])
            print()
            
        except Exception as e:
            print(f"✗ Модель {model} НЕ работает!")
            print(f"Ошибка: {str(e)}")
            print()

if __name__ == "__main__":
    print("\n" + "="*60)
    print("ТЕСТИРОВАНИЕ VIBEROUTER API")
    print("="*60)
    
    test_api()
    
    print("\n" + "="*60)
    print("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    print("="*60)
