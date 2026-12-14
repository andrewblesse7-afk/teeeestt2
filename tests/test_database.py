import pytest  # Проверяем ожидаемые ошибки и используем временную папку.

import database as db  # Проверяем настоящие функции SQLite.


# Создаём отдельную базу для каждого теста, чтобы не менять рабочие отчёты.
@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")  # Подменяем путь только на время теста.
    db.create_database()  # Создаём таблицу с нуля.
    return db  # Передаём тесту модуль с временной базой.


# Готовим данные для сохранения, включая кавычку внутри описания.
def example_bug():
    return {
        "title": "Login error",  # Задаём тему отчёта.
        "description": "Can't log in",  # Проверяем безопасную запись апострофа.
        "severity": "High",  # Указываем серьёзность.
        "category": "Authentication",  # Выбираем категорию.
        "source": "Gemini",  # Имитируем источник готового отчёта.
    }


# Проверяем создание базы, запись полей и сохранность после повторного запуска.
def test_save_and_read(database):
    assert database.get_all_bugs() == []  # Новая таблица пуста.
    bug = example_bug()  # Подготавливаем первую запись.
    bug["steps"] = "Open login form"  # Добавляем поле структурированного отчёта.
    number = database.save_bug(bug)  # Запоминаем выданный номер.
    database.create_database()  # Имитируем перезапуск.
    saved = database.get_all_bugs()[0]  # Получаем сохранённую запись.
    assert saved["id"] == number  # Номер совпадает с результатом сохранения.
    assert saved["status"] == "Open"  # Новая задача открыта.
    for field, value in bug.items():  # Проверяем все переданные значения.
        assert saved[field] == value  # Ни одно поле не изменилось.


# Проверяем поиск, смену статуса, защиту от неверного статуса и удаление.
def test_manage_reports(database):
    number = database.save_bug(example_bug())  # Сохраняем тестовый отчёт.
    assert database.update_status(number, "Resolved")  # Отмечаем исправление.
    assert not database.get_open_bugs()  # Запись больше не входит в список открытых.
    bugs = database.get_all_bugs()  # Читаем все отчёты.
    assert database.search_bugs(bugs, "LOG", "High", "Authentication", "Resolved") == bugs  # Находим по тексту.
    assert not database.search_bugs(bugs, "", "Low", "All", "All")  # Проверяем несовпадающий уровень.
    with pytest.raises(ValueError):  # Неизвестный статус должен быть отклонён.
        database.update_status(number, "Invalid")  # Передаём неверное значение.
    assert database.update_status(number, "Open")  # Возвращаем ошибку в работу.
    assert database.delete_bug(number)  # Удаляем по номеру.
    assert not database.get_all_bugs()  # Проверяем отсутствие записи.


# Проверяем, что ошибка в середине обновления не портит предыдущую очередь.
def test_priorities_are_atomic(database):
    first = database.save_bug(example_bug())  # Создаём первую задачу.
    second = database.save_bug(example_bug())  # Создаём вторую задачу.
    ranking = [{"id": first, "reason": "Blocked"}, {"id": second, "reason": "Workaround"}]  # Задаём порядок.
    database.update_priorities(ranking, [first, second])  # Записываем исправный результат.
    before = database.get_open_bugs()  # Запоминаем состояние до ошибки.
    assert [bug["priority"] for bug in before] == [1, 2]  # Проверяем порядок.
    with pytest.raises(ValueError):  # Имитируем удаление записи во время ожидания модели.
        database.update_priorities([ranking[1], {"id": 99, "reason": "Missing"}], [second, 99])  # ID 99 нет.
    assert database.get_open_bugs() == before  # Убеждаемся в полном откате.
    database.update_status(first, "Resolved")  # Меняем состав открытых задач.
    assert database.get_open_bugs()[0]["priority"] is None  # Старый порядок очищен.
