import json  # Готовим данные в формате ответа API.

import httpx  # Подменяем сетевую передачу запроса внутри SDK.
import pytest  # Проверяем ожидаемые ошибки и временно меняем настройки.

import ai_analysis as ai  # Используем настоящие функции анализа.


# Создаём тестовую оценку, чтобы проверять обработку данных без платного запроса.
def assessment():
    return {
        "severity": "High",  # Выбираем допустимую оценку.
        "category": "Logic",  # Задаём категорию.
        "explanation": "The operation stops.",  # Объясняем последствие.
        "possible_cause": "Missing check",  # Добавляем возможную причину.
        "suggested_fix": "Validate input.",  # Добавляем предложение.
    }


# Перехватываем HTTP-запросы официального клиента и возвращаем управляемые ответы.
@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "offline-fixture")  # Исключаем использование настоящего ключа.
    monkeypatch.setenv("GEMINI_MODEL", "gemini-flash-latest")  # Фиксируем имя модели.
    original_client = ai.genai.Client  # Сохраняем исходную функцию создания клиента.
    fake = {"calls": [], "status": 200, "answer": {}}  # Храним запросы и заготовку ответа.

    # Получаем запрос клиента в памяти и возвращаем ответ в формате Gemini.
    def respond(request):
        fake["calls"].append(json.loads(request.content))  # Сохраняем тело для проверки.
        if fake["status"] != 200:  # Имитируем отказ сервиса.
            return httpx.Response(fake["status"], json={"error": {"message": "offline-fixture"}})  # Возвращаем ошибку.
        part = {"text": json.dumps(fake["answer"])}  # Вкладываем тестовый результат в текст ответа.
        candidate = {"finishReason": "STOP", "content": {"role": "model", "parts": [part]}}  # Завершаем ответ.
        return httpx.Response(200, json={"candidates": [candidate]})  # Возвращаем данные без сети.

    # Создаём клиент SDK с локальным обработчиком вместо сетевого транспорта.
    def make_client(api_key, http_options):
        http_options["httpx_client"] = httpx.Client(transport=httpx.MockTransport(respond))  # Перехватываем запросы.
        return original_client(api_key=api_key, http_options=http_options)  # Используем настоящий разбор ответа.

    monkeypatch.setattr(ai.genai, "Client", make_client)  # Включаем подмену только внутри теста.
    return fake  # Даём тесту настроить ответ и проверить запросы.


# Проверяем формат, разрешённые значения и защиту от пустых ответов.
def test_response_validation():
    schema = ai.object_schema(ai.ANALYSIS_FIELDS)  # Берём рабочую схему оценки.
    valid = assessment()  # Создаём правильный ответ.
    assert ai.parse_response(json.dumps(valid), schema) == valid  # Данные читаются без потерь.
    for text in [None, "", "{", "{}", "[]"]:  # Проверяем неполные и повреждённые ответы.
        with pytest.raises(ValueError):  # Ожидаем отказ.
            ai.parse_response(text, schema)  # Пытаемся прочитать неверный ответ.
    for field, value in [("severity", "Extreme"), ("category", "Fake"), ("explanation", " ")]:  # Подменяем поле.
        bad = assessment()  # Начинаем с верной оценки.
        bad[field] = value  # Портим только одно значение.
        with pytest.raises(ValueError):  # Проверяем отказ при любой из подмен.
            ai.parse_response(json.dumps(bad), schema)  # Проверяем полную схему.


# Проверяем отказ до передачи ключей, паролей и пустых описаний.
def test_reject_unsafe_data(offline, monkeypatch):
    for text in [" ", "x" * 5001, "pwd=example", "SECRET_KEY='test'", "offline-fixture"]:  # Неверный ввод.
        with pytest.raises(ValueError):  # Ожидаем остановку до отправки.
            ai.analyze_bug(text)  # Проверяем текстовую форму.
    with pytest.raises(ValueError):  # Секрет может быть в сохранённой записи.
        ai.analyze_bug("Login", [{"id": 1, "title": "Login", "description": "password: example"}])
    monkeypatch.delenv("GEMINI_API_KEY")  # Убираем тестовый ключ.
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)  # Убираем и запасной вариант.
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):  # Проверяем подсказку для пользователя.
        ai.analyze_bug("Login fails")  # Пытаемся отправить обычный текст без ключа.
    assert not offline["calls"]  # Никакие данные не дошли до транспорта.


# Проверяем, что ошибка доступа не раскрывает технический ответ сервиса.
def test_api_error(offline):
    offline["status"] = 403  # Имитируем запрет доступа к модели.
    with pytest.raises(ValueError, match="Gemini request failed") as error:  # Ловим сообщение приложения.
        ai.analyze_bug("Login fails")  # Запускаем обработку отказа.
    assert "offline-fixture" not in str(error.value)  # Текст ответа сервиса скрыт.


# Проверяем генерацию отчёта и сравнение с ограниченным числом кандидатов за один вызов.
def test_duplicate_candidates(offline):
    bugs = [{"id": i, "title": "Login", "description": "Fails"} for i in range(1, 10)]  # Девять совпадений.
    report = assessment()  # Берём общие поля.
    report.update(title="Login", steps="Unknown", actual_result="Error", expected_result="Unknown")  # Заполняем отчёт.
    report["similar"] = [{"id": 9, "reason": "Same failure"}]  # Указываем один похожий отчёт.
    offline["answer"] = report  # Настраиваем имитацию Gemini.
    result = ai.analyze_bug("Login fails", bugs)  # Используем обычную точку входа.
    assert result["similar"] == report["similar"]  # Проверяем номер и объяснение.
    assert len(offline["calls"]) == 1  # Проверяем объединение задач.
    payload = json.loads(offline["calls"][0]["contents"][0]["parts"][0]["text"])  # Читаем отправленные данные.
    assert len(payload["candidates"]) == 5  # Остальные записи остались локально.
    report["similar"][0]["id"] = 99  # Подставляем выдуманный номер.
    with pytest.raises(ValueError):  # Отклоняем неверную ссылку.
        ai.analyze_bug("Login fails", bugs)  # Повторяем тот же запрос.


# Проверяем номера строк и разделение результатов двух инструментов.
def test_code_analysis(offline):
    issue = {"description": "Unknown name", "line_number": 1}  # Готовим сообщение Ruff.
    review = dict(assessment(), number=1)  # Связываем оценку с первым сообщением.
    finding = dict(assessment(), title="Division", description="Zero", line_number=2)  # Задаём новую гипотезу.
    offline["answer"] = {"reviews": [review], "findings": [finding]}  # Готовим ответ с двумя группами.
    reviews, findings = ai.analyze_code("print(x)\nprint(1/0)", "test.py", [issue])  # Запускаем анализ.
    assert reviews[1] == assessment()  # Первая оценка связана с Ruff.
    assert findings[0]["source"] == "Gemini"  # Новая гипотеза имеет другой источник.
    with pytest.raises(ValueError):  # На этот раз второй строки нет.
        ai.analyze_code("print(x)", "test.py", [issue])  # Проверяем отклонение неверной привязки.


# Проверяем полноту порядка, который прислала модель.
def test_ranking(offline):
    # Используем общие поля двух открытых задач.
    bug = {"title": "Bug", "description": "Failed", "severity": "Low", "category": "Other", "status": "Open"}
    bugs = [dict(bug, id=1), dict(bug, id=2)]  # Готовим две независимые записи.
    first = {"id": 2, "reason": "More users affected"}  # Рекомендуем начать со второй.
    second = {"id": 1, "reason": "Limited impact"}  # Ставим первую на второе место.
    offline["answer"] = {"ranking": [first, second]}  # Готовим корректную очередь.
    assert ai.prioritize_bugs(bugs) == [first, second]  # Проверяем сохранение порядка.
    for invalid in [[first], [first, first]]:  # Проверяем пропуск и повтор.
        offline["answer"] = {"ranking": invalid}  # Подставляем ошибочную очередь.
        with pytest.raises(ValueError):  # Ожидаем отказ до записи в базу.
            ai.prioritize_bugs(bugs)  # Проверяем ответ модели.
