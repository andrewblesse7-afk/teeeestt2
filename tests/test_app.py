from unittest.mock import Mock  # Заменяем только внешний анализ в тесте формы.

import pytest  # Создаём отдельное окружение для каждого запуска.
from streamlit.testing.v1 import AppTest  # Управляем виджетами без браузера.

import ai_analysis as ai  # Подготавливаем ответ анализа.
import database as db  # Читаем результат из временной базы.


# Запускаем приложение без реального ключа и с отдельным файлом базы.
@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")  # Изолируем тестовые записи.
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # Запрещаем использование рабочего ключа.
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)  # Убираем запасной ключ.
    return AppTest.from_file("../app.py", default_timeout=15).run()  # Открываем начальную страницу.


# Находим кнопку по надписи и возвращаем обновлённый интерфейс.
def click(app, label):
    for button in app.button:  # Перебираем доступные кнопки.
        if button.label == label:  # Ищем нужную надпись.
            return button.click().run()  # Имитируем щелчок и перезапуск Streamlit.
    pytest.fail(f"Missing button: {label}")  # Объясняем, какая кнопка отсутствует.


# Проверяем локальное сканирование и управление сохранённым отчётом.
def test_scan_and_manage(app):
    app.file_uploader[0].upload("test.py", b"print(missing)").run()  # Загружаем ошибочный код.
    click(app, "Scan Code")  # Запускаем настоящий Ruff.
    assert app.dataframe[0].value.iloc[0]["title"] == "F821"  # Находим неизвестное имя.
    click(app, "Analyze with Gemini")  # Имитируем запрос без ключа.
    assert "GEMINI_API_KEY" in app.error[0].value  # Проверяем понятную подсказку.
    click(app, "Save Ruff finding")  # Локальный результат всё равно можно сохранить.
    assert len(db.get_all_bugs()) == 1  # Сохранена одна запись.
    app.file_uploader[0].clear().upload("test.py", b"pass").run()  # Меняем содержимое под тем же именем.
    assert not app.dataframe  # Таблица от старого файла исчезла.
    app.sidebar.radio[0].set_value("Bug reports").run()  # Переходим к отчётам.
    click(app, "Mark as Resolved")  # Закрываем отчёт.
    assert [item.value for item in app.metric] == ["1", "0", "1"]  # Сверяем показатели.
    click(app, "Mark as Open")  # Повторно открываем задачу.
    assert db.get_open_bugs()  # Сверяем статус в базе.
    app.checkbox[0].check().run()  # Подтверждаем удаление.
    click(app, "Delete report")  # Удаляем тестовую запись.
    assert not db.get_all_bugs() and not app.exception  # Проверяем результат и отсутствие сбоев.


# Убеждаемся, что сохранение не повторяет запрос, а новый текст убирает старый ответ.
def test_description_changes(app, monkeypatch):
    report = {
        "title": "Login error",  # Подготавливаем заголовок.
        "description": "Login fails",  # Повторяем ввод пользователя.
        "severity": "High",  # Задаём тестовый уровень.
        "category": "Authentication",  # Указываем тему.
        "explanation": "Login is blocked.",  # Добавляем пояснение.
        "possible_cause": "Unknown",  # Не предполагаем причину.
        "suggested_fix": "Check the logs.",  # Добавляем рекомендацию.
        "steps": "Submit login form",  # Описываем действие.
        "expected_result": "Dashboard",  # Задаём ожидаемый экран.
        "actual_result": "Error",  # Задаём фактический результат.
        "source": "Gemini",  # Обозначаем имитируемый источник.
    }
    analyze = Mock(return_value=report)  # Считаем вызовы функции и возвращаем готовый ответ.
    monkeypatch.setattr(ai, "analyze_bug", analyze)  # Меняем обработчик на время теста.
    app.sidebar.radio[0].set_value("Bug analyzer").run()  # Переходим к текстовой форме.
    click(app, "Show Result")  # Проверяем нажатие с пустым вводом.
    analyze.assert_not_called()  # Пустое описание не должно уйти в Gemini.
    app.text_area[0].set_value("Login fails").run()  # Вводим описание.
    click(app, "Show Result")  # Запрашиваем тестовый отчёт.
    assert app.subheader[0].value == "Generated Bug Report"  # Убеждаемся, что результат виден.
    assert any("Submit login form" in field.value for field in app.text)  # Проверяем вывод шагов.
    click(app, "Save Bug Report")  # Сохраняем его в SQLite.
    analyze.assert_called_once()  # При сохранении повторного анализа нет.
    assert db.get_all_bugs()[0]["title"] == "Login error"  # Проверяем сохранённый заголовок.
    app.text_area[0].set_value("Different bug").run()  # Меняем исходный текст.
    assert not app.subheader and not app.exception  # Предыдущий результат скрыт.
