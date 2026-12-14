import streamlit as st  # Подключаем Streamlit для создания веб-интерфейса.

st.set_page_config(page_title="BugTracker")  # Задаём название вкладки браузера.
st.title("BugTracker")  # Показываем название приложения над всеми страницами.
st.write("Find bugs in your code, get suggested fixes or explain a bug you encountered.")  # Объясняем цель приложения.


# Показываем страницу для проверки исходного кода.
def code_analysis():
    st.header("Code analysis")  # Обозначаем выбранный раздел.
    st.write("Upload a Python file to check it for bugs.")  # Объясняем, какой файл нужен.


# Показываем страницу для разбора ошибки по её описанию.
def bug_analyzer():
    st.header("Bug analyzer")  # Выводим название страницы.
    st.write("Describe a bug to estimate its severity.")  # Объясняем, что ввести.


# Показываем страницу для работы с сохранёнными ошибками.
def bug_reports():
    st.header("Bug reports")  # Выводим название страницы.
    st.write("View saved bugs.")  # Объясняем назначение раздела.


pages = ["Code analysis", "Bug analyzer", "Bug reports"]  # Задаём пункты меню в нужном порядке.
page = st.sidebar.radio("Navigation", pages)  # Запоминаем выбор пользователя в боковом меню.

if page == "Code analysis":  # При первом запуске выбран первый пункт.
    code_analysis()  # Показываем анализ файла.
elif page == "Bug analyzer":  # Проверяем, выбран ли второй пункт.
    bug_analyzer()  # Показываем анализ описания.
else:  # Остаётся третий пункт меню.
    bug_reports()  # Открываем список отчётов.
