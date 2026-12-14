import pytest  # Проверяем отказ при некорректной загрузке.

import bug_detector as detector  # Используем тот же сканер, что и в приложении.


# Проверяем допустимый файл и основные причины отказа в загрузке.
def test_read_python_file():
    read = detector.read_python_file  # Выбираем функцию проверки входных данных.
    assert read("test.PY", b"\xef\xbb\xbfpass") == "pass"  # Убираем служебную метку UTF-8.
    invalid = [
        ("other.txt", b"pass"),  # Неправильное расширение.
        ("empty.py", b"  "),  # Пустой текст.
        ("binary.py", b"\x00"),  # Нулевой байт.
        ("encoding.py", b"\xff"),  # Ошибка кодировки.
        ("large.py", b"x" * (detector.MAX_BYTES + 1)),  # Превышение лимита на один байт.
    ]
    for name, data in invalid:  # Проверяем каждый случай отдельно.
        with pytest.raises(ValueError):  # Ожидаем понятный отказ.
            read(name, data)  # Передаём имя и байты, как при загрузке.


# Запускаем настоящий Ruff и проверяем описание, правило и номер строки.
def test_ruff_findings():
    messages = detector.run_ruff("import os\nprint(missing)")  # Готовим два известных замечания.
    issues = detector.parse_ruff(messages, "test.py")  # Преобразуем сообщения в отчёты.
    assert issues[0]["title"] == "F401"  # Лишний импорт.
    assert issues[0]["suggested_fix"]  # Для импорта есть рекомендация Ruff.
    assert issues[1]["title"] == "F821"  # Использование неизвестного имени.
    assert issues[1]["line_number"] == 2  # Ошибка находится на второй строке.
    assert issues[1]["file_name"] == "test.py"  # Привязка к файлу сохранилась.
    assert detector.run_ruff("if :")  # Ошибка синтаксиса тоже видна.


# Убеждаемся, что проверяемый код не выполняется даже при отсутствии замечаний.
def test_no_execution(tmp_path):
    target = tmp_path / "marker.txt"  # Выбираем несуществующий файл во временной папке.
    code = f"from pathlib import Path\nPath({str(target)!r}).touch()"  # Исполнение создало бы файл.
    assert detector.run_ruff(code) == []  # Проверяем случай без замечаний.
    assert not target.exists()  # Файл не создан, значит текст остался данными.
