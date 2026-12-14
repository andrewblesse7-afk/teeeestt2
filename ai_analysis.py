import os  # Читаем настройки из переменных окружения.
import re  # Ищем в тексте распространённые признаки секретных данных.
from pathlib import Path  # Находим файл настроек рядом с этим модулем.

from dotenv import load_dotenv  # Читаем настройки из .env.

load_dotenv(Path(__file__).with_name(".env"), interpolate=False)  # Сохраняем приоритет переменных окружения.


# Возвращаем ключ и выбранную модель Flash или объясняем, какая настройка нужна.
def get_settings():
    key = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()  # Читаем ключ.
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip()  # По умолчанию берём актуальную Flash.
    if not key:  # Проверяем ключ до обращения к внешнему сервису.
        raise ValueError("Set GEMINI_API_KEY in .env or your environment and restart the app.")  # Даём инструкцию.
    if not re.fullmatch(r"gemini-[a-z0-9.-]*flash[a-z0-9.-]*", model):  # Разрешаем только названия Flash.
        raise ValueError("Set GEMINI_MODEL to a Gemini Flash model name.")  # Просим уточнить модель.
    return key, model  # Возвращаем настройки только для создания запроса.


# Останавливаем отправку, если в исходном тексте или отчёте видны признаки секретов.
def check_secrets(text):
    patterns = [
        r"(?i)(?:api[_ -]?key|password|passwd|secret|token|authorization|access[_ -]?key)['\"]?\s*[:=]\s*\S",  # Поля с секретами.
        r"(?i)\b(?:bearer|basic)\s+[\w./+=-]{8,}",  # Заголовки авторизации.
        r"-----BEGIN [\w ]*PRIVATE KEY-----",  # Закрытые ключи.
        r"(?:AIza|gh[pousr]_|github_pat_|sk-|AKIA)[\w-]{12,}",  # Частые форматы ключей сервисов.
        r"\w+://[^/\s:]+:[^/\s@]+@",  # Пароль внутри адреса подключения.
        r"\beyJ[\w-]+\.[\w-]+\.[\w-]+",  # Токены из трёх частей.
    ]
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):  # Отдельно проверяем локальные ключи.
        key = os.getenv(name, "").strip()  # Берём значение только для сравнения.
        if key and key in text:  # Даже без подписи ключ нельзя включать в данные.
            raise ValueError("Remove credentials before sending data to Gemini.")  # Прерываем отправку.
    for pattern in patterns:  # Проверяем по очереди каждый шаблон.
        if re.search(pattern, text):  # Достаточно одного подозрительного фрагмента.
            raise ValueError("Possible secret detected. Remove it before using Gemini.")  # Не показываем сам секрет.
