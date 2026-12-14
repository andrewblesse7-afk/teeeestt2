import streamlit as st  # Подключаем Streamlit для создания веб-интерфейса.

import database as db  # Подключаем функции работы с отчётами.

st.set_page_config(page_title="BugTracker")  # Задаём название вкладки браузера.
db.create_database()  # Готовим таблицу перед первым обращением к отчётам.
st.title("BugTracker")  # Показываем название приложения над всеми страницами.
st.write("Find bugs in your code, get suggested fixes or explain a bug you encountered.")  # Объясняем цель приложения.


# Показываем страницу для проверки исходного кода.
def code_analysis():
    st.header("Code analysis")  # Обозначаем выбранный раздел.
    st.write("Upload a Python file to check it for bugs.")  # Объясняем, какой файл нужен.
    upload = st.file_uploader("Python file", type=["py"])  # Принимаем один файл с расширением .py.
    if upload is not None:  # До выбора файла у нас нет его имени и размера.
        st.text(f"{upload.name} · {upload.size} bytes")  # Даём проверить, какой файл выбран.


# Показываем страницу для разбора ошибки по её описанию.
def bug_analyzer():
    st.header("Bug analyzer")  # Выводим название страницы.
    st.write("Describe a bug to estimate its severity.")  # Объясняем, что ввести.
    description = st.text_area("Bug description", max_chars=5000)  # Ограничиваем длину будущего запроса.
    if description and not description.strip():  # Одни пробелы не описывают ошибку.
        st.warning("Enter a description with more than just spaces.")  # Просим ввести текст.


# Показываем страницу для работы с сохранёнными ошибками.
def bug_reports():
    st.header("Bug reports")  # Выводим название страницы.
    bugs = db.get_all_bugs()  # Получаем сохранённые отчёты из SQLite.
    if not bugs:  # Сообщаем, почему таблицы пока нет.
        st.info("No saved bugs yet.")  # Подсказываем, что база пуста.
        return  # Завершаем вывод страницы.
    st.dataframe(bugs, hide_index=True)  # Показываем записи с их настоящими номерами.


pages = ["Code analysis", "Bug analyzer", "Bug reports"]  # Задаём пункты меню в нужном порядке.
page = st.sidebar.radio("Navigation", pages)  # Запоминаем выбор пользователя в боковом меню.

if page == "Code analysis":  # При первом запуске выбран первый пункт.
    code_analysis()  # Показываем анализ файла.
elif page == "Bug analyzer":  # Проверяем, выбран ли второй пункт.
    bug_analyzer()  # Показываем анализ описания.
else:  # Остаётся третий пункт меню.
    bug_reports()  # Открываем список отчётов.
