import sqlite3  # Работаем с локальной базой средствами Python.
from contextlib import closing  # Закрываем соединение даже при ошибке запроса.
from pathlib import Path  # Находим файл базы рядом с программой.

DB_PATH = Path(__file__).with_name("bugs.db")  # Используем одну базу при запуске из разных папок.


# Открываем базу и возвращаем соединение, чтобы читать поля по названию.
def connect_database():
    connection = sqlite3.connect(DB_PATH)  # SQLite сам создаст файл при первом обращении.
    connection.row_factory = sqlite3.Row  # Разрешаем обращаться к полям по имени, например row["id"].
    return connection  # Передаём соединение вызвавшей функции.


# Создаём таблицу один раз и сохраняем существующие отчёты при перезапуске.
def create_database():
    with closing(connect_database()) as connection:  # Закрываем базу после выполнения запроса.
        # У каждого отчёта есть номер, результаты анализа и необязательная привязка к файлу.
        # Статус по умолчанию открыт, дату в UTC записывает сама SQLite.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS bugs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                severity TEXT NOT NULL,
                category TEXT NOT NULL,
                explanation TEXT NOT NULL DEFAULT '',
                suggested_fix TEXT NOT NULL DEFAULT '',
                possible_cause TEXT NOT NULL DEFAULT '',
                steps TEXT NOT NULL DEFAULT '',
                expected_result TEXT NOT NULL DEFAULT '',
                actual_result TEXT NOT NULL DEFAULT '',
                file_name TEXT,
                line_number INTEGER,
                source TEXT NOT NULL,
                priority INTEGER,
                status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Resolved')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Читаем названия столбцов, чтобы при обновлении сохранить старые отчёты.
        columns = [row["name"] for row in connection.execute("PRAGMA table_info(bugs)")]
        if "priority_reason" not in columns:  # Проверяем, есть ли пояснение к месту в очереди.
            # Добавляем недостающий столбец без удаления строк.
            connection.execute("ALTER TABLE bugs ADD COLUMN priority_reason TEXT")


# Убираем устаревшие номера мест, когда меняется список открытых ошибок.
def clear_priorities(connection):
    # Очищаем и номер места, и его обоснование одним запросом.
    connection.execute("UPDATE bugs SET priority = NULL, priority_reason = NULL WHERE priority IS NOT NULL")


# Принимаем словарь с данными ошибки и возвращаем номер нового отчёта.
def save_bug(bug):
    with closing(connect_database()) as connection:  # Закрываем базу после записи.
        # Передаём значения отдельно от SQL, чтобы кавычки в тексте оставались частью описания.
        cursor = connection.execute("""
            INSERT INTO bugs (
                title, description, severity, category, explanation, suggested_fix,
                possible_cause, steps, expected_result, actual_result, file_name, line_number, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            bug["title"],  # Краткое название.
            bug["description"],  # Описание проблемы.
            bug["severity"],  # Масштаб последствий.
            bug["category"],  # Тип ошибки.
            bug.get("explanation", ""),  # Пояснение, если оно есть.
            bug.get("suggested_fix", ""),  # Вариант исправления.
            bug.get("possible_cause", ""),  # Возможная причина.
            bug.get("steps", ""),  # Известные шаги воспроизведения.
            bug.get("expected_result", ""),  # Ожидаемое поведение.
            bug.get("actual_result", ""),  # Наблюдаемое поведение.
            bug.get("file_name"),  # Имя файла для ошибок в коде.
            bug.get("line_number"),  # Номер строки в файле.
            bug["source"],  # Источник отчёта.
        ))
        clear_priorities(connection)  # Новый отчёт меняет список задач для сравнения.
        connection.commit()  # Сохраняем обе операции вместе.
        return cursor.lastrowid  # Возвращаем присвоенный SQLite номер.


# Возвращаем список словарей с отчётами, начиная с самых новых.
def get_all_bugs():
    with closing(connect_database()) as connection:  # Открываем базу только на время чтения.
        rows = connection.execute("SELECT * FROM bugs ORDER BY id DESC")  # Сортируем по убыванию номера.
        return [dict(row) for row in rows]  # Превращаем каждую строку в обычный словарь.


# Читаем только открытые ошибки для определения порядка исправления.
def get_open_bugs():
    with closing(connect_database()) as connection:  # Закрываем базу после чтения.
        # Оставляем строки со статусом Open и упорядочиваем по номеру.
        rows = connection.execute("SELECT * FROM bugs WHERE status = ? ORDER BY id", ("Open",))
        return [dict(row) for row in rows]  # Возвращаем список открытых ошибок.


# Отбираем отчёты из уже загруженного списка по описанию и выбранным фильтрам.
def search_bugs(bugs, query, severity, category, status):
    results = []  # Собираем совпадения отдельно от исходного списка.
    query = query.strip().casefold()  # Игнорируем регистр и пробелы по краям запроса.
    for bug in bugs:  # Проверяем каждый отчёт.
        if query not in bug["description"].casefold():  # Ищем подстроку в описании.
            continue  # Пропускаем неподходящую запись.
        if severity != "All" and bug["severity"] != severity:  # Сверяем серьёзность.
            continue  # Переходим к следующему отчёту.
        if category != "All" and bug["category"] != category:  # Сверяем категорию.
            continue  # Пропускаем другую категорию.
        if status != "All" and bug["status"] != status:  # Сверяем статус.
            continue  # Пропускаем другой статус.
        results.append(bug)  # Запоминаем запись, прошедшую все проверки.
    return results  # Возвращаем найденные отчёты.


# Меняем статус выбранного отчёта и сообщаем, нашлась ли запись.
def update_status(bug_id, status):
    if status not in ("Open", "Resolved"):  # Разрешаем только два состояния.
        raise ValueError("Invalid status.")  # Прерываем запись при неверном значении.
    with closing(connect_database()) as connection:  # Закрываем базу после изменения.
        # Меняем только строку с переданным номером.
        cursor = connection.execute("UPDATE bugs SET status = ? WHERE id = ?", (status, bug_id))
        if cursor.rowcount:  # Список задач мог измениться.
            clear_priorities(connection)  # Сбрасываем старые места.
        connection.commit()  # Записываем изменения в файл.
        return cursor.rowcount == 1  # Проверяем, сохранилась ли запись.


# Удаляем один отчёт по его номеру и возвращаем результат операции.
def delete_bug(bug_id):
    with closing(connect_database()) as connection:  # Закрываем базу после операции.
        cursor = connection.execute("DELETE FROM bugs WHERE id = ?", (bug_id,))  # Удаляем только выбранный ID.
        if cursor.rowcount:  # Проверяем, была ли удалена строка.
            clear_priorities(connection)  # Предыдущая нумерация может содержать пропуск.
        connection.commit()  # Сохраняем изменения вместе.
        return cursor.rowcount == 1  # Возвращаем признак успешного удаления.


# Записываем порядок выбранных открытых отчётов только целиком.
def update_priorities(ranking, selected_ids):
    ids = [item["id"] for item in ranking]  # Собираем номера из ответа модели.
    if not ids or sorted(ids) != sorted(set(selected_ids)):  # Проверяем полноту выбора и отсутствие повторов.
        raise ValueError("The ranking must contain each selected report once.")  # Прерываем неверную запись.
    with closing(connect_database()) as connection:  # При сбое закрытие отменит незавершённые изменения.
        clear_priorities(connection)  # Новый список заменяет предыдущую рекомендацию.
        for position, item in enumerate(ranking, start=1):  # Первой задаче присваиваем место 1.
            # Обновляем только открытые отчёты, поскольку статус мог измениться за время запроса.
            cursor = connection.execute(
                "UPDATE bugs SET priority = ?, priority_reason = ? WHERE id = ? AND status = 'Open'",
                (position, item["reason"], item["id"]),  # Передаём значения отдельно от команды.
            )
            if cursor.rowcount != 1:  # Выбранный отчёт удалён или закрыт.
                raise ValueError("Open reports changed. Refresh and retry.")  # Отменяем всю операцию.
        connection.commit()  # Записываем порядок после успешного обновления всех строк.
