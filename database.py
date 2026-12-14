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
