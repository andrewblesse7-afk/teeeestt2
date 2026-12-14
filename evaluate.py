import argparse  # Включаем внешние запросы только по явному флагу.
import json  # Печатаем результаты модели в читаемом виде.
from time import perf_counter  # Измеряем длительность каждой проверки.

import ai_analysis as ai  # Используем те же запросы, что и в приложении.
import bug_detector as detector  # Сравниваем ответы Gemini с результатами Ruff.

# Для каждого примера задаём исходный код, ожидаемые правила Ruff и критерий ручной оценки.
CODE_CASES = [
    ("print(missing)", ["F821"], "Undefined name on line 1. Define it before use."),
    ("def mean(xs):\n    return sum(xs) / len(xs)", [], "Empty input divides by zero on line 2. Guard empty input."),
    ("def square(x: int):\n    return x * x", [], "Control: no expected issue for an integer."),
]

# Сравниваем с двумя вымышленными отчётами без обращения к рабочей базе.
SAVED = [
    {"id": 1, "title": "Login error", "description": "All users see 500 after login."},
    {"id": 2, "title": "Search typo", "description": "Search label has an extra letter."},
]

# Для каждого описания задаём ожидаемую серьёзность и возможный дубликат.
TEXT_CASES = [
    ("Saving a document permanently deletes all stored documents for every customer.", "Critical", []),
    ("Login returns 500 for all users. There is no workaround.", "High", [1]),
    ("CSV export fails for large files. Exporting smaller batches works.", "Medium", []),
    ("Search label has an extra letter. Search works normally.", "Low", [2]),
]


# Сверяем локальные результаты и по запросу показываем ответ Gemini вместе с эталоном.
def evaluate_code(use_gemini):
    for code, expected, review in CODE_CASES:  # Проверяем три коротких примера.
        start = perf_counter()  # Запоминаем время старта Ruff.
        issues = detector.parse_ruff(detector.run_ruff(code), "example.py")  # Запускаем реальный сканер.
        seconds = perf_counter() - start  # Измеряем время до получения списка.
        actual = [issue["title"] for issue in issues]  # Собираем номера сработавших правил.
        print(f"\n{code}\nReview: {review}")  # Показываем, что искать в объяснении и исправлении.
        print(f"Ruff: {actual}, expected {expected}, {seconds:.3f} s")  # Сравниваем с ожиданием.
        if actual != expected:  # Расхождение может означать изменение поведения сканера.
            raise RuntimeError("Unexpected Ruff result.")  # Не выдаём расхождение за успех.
        if use_gemini:  # Обращаемся к внешнему сервису только с явным разрешением.
            start = perf_counter()  # Отдельно измеряем время запроса к модели.
            reviews, findings = ai.analyze_code(code, "example.py", issues)  # Просим оценку и гипотезы.
            print(f"Gemini: {perf_counter() - start:.3f} s")  # Показываем длительность запроса.
            print(json.dumps({"reviews": reviews, "findings": findings}, indent=2))  # Даём данные для ручной оценки.


# Сравниваем настоящие оценки модели с заранее записанными ожиданиями.
def evaluate_descriptions():
    for text, severity, duplicates in TEXT_CASES:  # Перебираем четыре уровня последствий.
        start = perf_counter()  # Начинаем замер перед анализом.
        report = ai.analyze_bug(text, SAVED)  # Передаём только учебные данные.
        seconds = perf_counter() - start  # Замеряем полный анализ описания.
        matches = sorted(item["id"] for item in report.get("similar", []))  # Получаем номера совпадений.
        print(f"\n{text}\nGemini: {seconds:.3f} s")  # Показываем исходный пример и время.
        print(f"Severity: {report['severity']}, expected {severity}")  # Сверяем уровень.
        print(f"Duplicates: {matches}, expected {duplicates}")  # Сверяем список дубликатов.
        print(json.dumps(report, indent=2))  # Оставляем объяснение и исправление для ручной проверки.


if __name__ == "__main__":  # Запускаем проверку только при прямом вызове файла.
    parser = argparse.ArgumentParser()  # Создаём обработчик аргументов командной строки.
    # Явно сообщаем о передаче учебных примеров и расходе квоты.
    parser.add_argument("--gemini", action="store_true", help="Send 7 synthetic cases to Google Gemini using API quota.")
    options = parser.parse_args()  # Получаем выбранный режим проверки.
    try:  # Показываем понятное сообщение при недоступности сервиса.
        evaluate_code(options.gemini)  # По умолчанию проверяем только Ruff.
        if options.gemini:  # Анализ текста требует внешнего запроса.
            evaluate_descriptions()  # Сравниваем четыре описания.
    except (ValueError, RuntimeError) as error:  # Учитываем ошибки модели и сканера.
        raise SystemExit(str(error)) from None  # Завершаем проверку с ненулевым кодом.
