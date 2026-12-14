import json  # Читаем ответ Ruff в формате JSON.
import subprocess  # Запускаем установленную утилиту Ruff.
import sys  # Находим Python текущего виртуального окружения.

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


# Передаём текст в Ruff и возвращаем список диагностических сообщений.
def run_ruff(code):
    command = [  # Заранее задаём команду без пользовательского имени файла.
        sys.executable, "-I", "-m", "ruff", "check",  # Запускаем только модуль Ruff.
        "--isolated", "--no-cache",  # Не читаем настройки из проверяемого проекта.
        "--select", "E9,F,B",  # Ищем ошибки синтаксиса, имён и типичные опасные конструкции.
        "--output-format", "json", "-",  # Получаем JSON и читаем исходный текст со стандартного ввода.
    ]
    try:  # Обрабатываем сбой запуска и слишком долгую проверку.
        result = subprocess.run(  # Запускаем проверку с фиксированными настройками.
            command,  # Передаём список аргументов напрямую без командной оболочки.
            input=code,  # Отдаём текст сканеру без сохранения на диск.
            encoding="utf-8",  # Используем одну кодировку для ввода и вывода.
            capture_output=True,  # Получаем результат внутри функции.
            check=False,  # Разбираем коды завершения Ruff самостоятельно.
            timeout=15,  # Ограничиваем время ожидания в секундах.
        )
    except (OSError, subprocess.TimeoutExpired):  # Сканер недоступен или не успел завершиться.
        raise RuntimeError("Ruff could not start or timed out.") from None  # Показываем причину сбоя.
    if result.returncode not in (0, 1):  # Код 1 означает найденные замечания, код 0 — их отсутствие.
        raise RuntimeError("Ruff failed. Check the installation.")  # Отделяем сбой от чистого результата.
    try:  # Проверяем формат ответа.
        return json.loads(result.stdout)  # Превращаем JSON в список сообщений Ruff.
    except json.JSONDecodeError:  # Некорректный ответ нельзя считать успешной проверкой.
        raise RuntimeError("Ruff returned invalid JSON.") from None  # Сообщаем об ошибке чтения.


# Приводим сообщения Ruff к полям отчёта, чтобы их можно было показать и сохранить.
def parse_ruff(results, file_name):
    issues = []  # Собираем отдельный словарь для каждого замечания.
    for item in results:  # Перебираем сообщения в порядке их появления.
        location = item["location"]  # Получаем начало проблемного участка.
        issue = {  # Готовим данные одного отчёта.
            "source": "Ruff",  # Сохраняем источник замечания.
            "title": item["code"],  # Используем номер правила, например F821.
            "description": item["message"],  # Берём описание из ответа Ruff.
            "line_number": location["row"],  # Запоминаем строку исходного файла.
            "file_name": file_name,  # Сохраняем имя без содержимого файла.
            "severity": "Unrated",  # Ruff не оценивает влияние на пользователей.
            "category": "Other",  # Указываем общую категорию до классификации.
        }
        if item.get("fix"):  # У некоторых правил есть готовая рекомендация.
            issue["suggested_fix"] = item["fix"]["message"]  # Читаем совет без применения правки.
        issues.append(issue)  # Добавляем отчёт в список.
    return issues  # Возвращаем все замечания по этому файлу.
