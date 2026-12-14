MAX_BYTES = 100 * 1024  # Ограничиваем размер файла ста килобайтами, чтобы не перегружать проверку.


# Проверяем имя и байты файла, затем возвращаем текст без запуска программы.
def read_python_file(name, data):
    if not name.lower().endswith(".py"):  # Принимаем только исходные файлы Python.
        raise ValueError("Choose a .py file.")  # Объясняем, какое расширение нужно.
    if len(data) > MAX_BYTES:  # Проверяем размер до преобразования в строку.
        raise ValueError("The file must be 100 KiB or smaller.")  # Указываем предел.
    try:  # Пробуем прочитать текст в кодировке UTF-8.
        code = data.decode("utf-8-sig")  # Убираем служебную метку в начале файла, если она есть.
    except UnicodeDecodeError:  # Не все последовательности байтов являются текстом UTF-8.
        raise ValueError("Save the file as UTF-8.") from None  # Просим изменить кодировку.
    if not code.strip() or "\x00" in code:  # Исключаем пустой текст и нулевые байты.
        raise ValueError("Choose a non-empty Python text file.")  # Объясняем причину отказа.
    return code  # Возвращаем проверенный текст для анализа.
