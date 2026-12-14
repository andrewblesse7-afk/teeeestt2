import pandas as pd  # Считаем записи по уровням и датам для графиков.
import streamlit as st  # Подключаем Streamlit для создания веб-интерфейса.

import ai_analysis as ai  # Подключаем анализ данных через Gemini.
import bug_detector  # Подключаем безопасное чтение загруженного файла.
import database as db  # Подключаем функции работы с отчётами.

st.set_page_config(page_title="BugTracker")  # Задаём название вкладки браузера.
db.create_database()  # Готовим таблицу перед первым обращением к отчётам.
st.title("BugTracker")  # Показываем название приложения над всеми страницами.
st.write("Find bugs in your code, get suggested fixes or explain a bug you encountered.")  # Объясняем цель приложения.


# Сохраняем выбранный результат один раз и показываем его номер.
def save_button(bug, label, key):
    if "saved_id" in bug:  # Проверяем, сохраняли ли уже именно этот результат.
        st.success(f"Saved report #{bug['saved_id']}.")  # Напоминаем номер записи.
        return  # Не предлагаем записать её повторно.
    if st.button(label, key=key):  # Различаем кнопки по уникальному ключу.
        bug["saved_id"] = db.save_bug(bug)  # Записываем отчёт и запоминаем выданный номер.
        st.rerun()  # Показываем подтверждение вместо кнопки.


# Показываем таблицу одной группы замечаний и даём сохранить выбранный отчёт.
def show_findings(issues, source):
    st.dataframe(issues, hide_index=True)  # Выводим проблемы в порядке обнаружения.
    number = st.selectbox(f"{source} finding number", range(1, len(issues) + 1))  # Нумеруем с единицы.
    issue = issues[number - 1]  # Получаем выбранную строку списка.
    st.text(f"Line {issue['line_number']} · {issue['description']}")  # Показываем проблему перед сохранением.
    if "explanation" in issue:  # Проверяем, есть ли оценка Gemini.
        show_analysis(issue)  # Показываем подробности и возможное исправление.
    save_button(issue, f"Save {source} finding", f"{source}_{number}")  # Сохраняем выбранный отчёт.


# Показываем страницу для проверки исходного кода.
def code_analysis():
    st.header("Code analysis")  # Обозначаем выбранный раздел.
    st.write("Upload a Python file to check it for bugs.")  # Объясняем, какой файл нужен.
    # Виджет принимает предел в целых мегабайтах, точный размер проверяем при чтении.
    upload = st.file_uploader("Python file (up to 100 KiB, UTF-8)", type=["py"], max_upload_size=1)
    if upload is None:  # Ждём, пока пользователь выберет файл.
        st.session_state.pop("scan", None)  # При удалении файла забываем и результаты.
        return  # До загрузки анализировать нечего.
    try:  # Проверяем файл до показа кнопок анализа.
        code = bug_detector.read_python_file(upload.name, upload.getvalue())  # Получаем текст программы.
    except ValueError as error:  # Получаем понятное сообщение о неверном файле.
        st.error(str(error))  # Объясняем, что исправить.
        return  # Останавливаем проверку этого файла.
    st.caption(f"Lines: {len(code.splitlines())} · Bytes: {upload.size}")  # Показываем размер программы.
    state = st.session_state  # Сохраняем результаты между нажатиями кнопок в этой вкладке.
    current_file = (upload.name, code)  # Сравниваем и имя, и содержимое файла.
    if state.get("scan", {}).get("file") != current_file:  # Проверяем, заменили ли файл.
        state.pop("scan", None)  # Убираем результаты предыдущего сканирования.
    if st.button("Scan Code"):  # Запускаем местную проверку только по кнопке.
        state.pop("scan", None)  # Убираем старый ответ перед повторной попыткой.
        try:  # Отдельно обрабатываем недоступность сканера.
            messages = bug_detector.run_ruff(code)  # Анализируем текст без его выполнения.
            issues = bug_detector.parse_ruff(messages, upload.name)  # Готовим данные таблицы.
            state.scan = {"file": current_file, "ruff": issues}  # Запоминаем, что именно проверяли.
        except RuntimeError as error:  # Получаем сообщение о сбое Ruff.
            st.error(str(error))  # Сообщаем, почему проверка прервалась.
    if "scan" not in state:  # Ждём успешного сканирования.
        return  # Пока не показываем результаты.
    scan = state.scan  # Работаем с результатом текущего файла.
    # Даём пользователю решить, можно ли передать данные внешнему сервису.
    st.warning("Analyze with Gemini sends the full source and up to 10 Ruff findings to Google. Remove secrets first.")
    if "findings" not in scan and st.button("Analyze with Gemini"):  # Отправляем код только по этой кнопке.
        try:  # При ошибке оставляем локальные результаты доступными.
            reviews, findings = ai.analyze_code(code, upload.name, scan["ruff"])  # Запрашиваем обе группы.
            for number, review in reviews.items():  # Связываем оценки с замечаниями Ruff.
                issue = scan["ruff"][number - 1]  # Находим нужную строку списка.
                issue.update(review)  # Добавляем оценку и объяснение модели.
                issue["source"] = "Ruff + Gemini"  # Указываем участие двух инструментов.
                issue.pop("saved_id", None)  # Разрешаем отдельно сохранить дополненную версию.
            scan["findings"] = findings  # Запоминаем новые предположения модели.
        except ValueError as error:  # Не подставляем результат при ошибке API.
            st.error(str(error))  # Сообщаем причину сбоя.
    st.subheader("Ruff findings")  # Отделяем локальную проверку от других результатов.
    if scan["ruff"]:  # Проверяем, нашёл ли сканер проблемы.
        show_findings(scan["ruff"], "Ruff")  # Показываем локальные результаты и доступные оценки.
    else:  # Сканер завершился без замечаний.
        st.success("Ruff found no issues.")  # Сообщаем только о результате Ruff.
    if "findings" in scan:  # Показываем этот раздел после успешного ответа модели.
        st.subheader("Potential issues suggested by Gemini")  # Подчёркиваем, что это гипотезы.
        st.caption("Review these suggestions before applying any fix.")  # Напоминаем о ручной проверке.
        if scan["findings"]:  # Отделяем гипотезы модели от замечаний Ruff.
            show_findings(scan["findings"], "Gemini")  # Даём сохранить выбранную гипотезу.
        else:  # Ответ мог не содержать новых замечаний.
            st.text("No additional issues suggested.")  # Сообщаем об этом пользователю.


# Выводим оценку и предложенное исправление как обычный текст без исполнения кода.
def show_analysis(report):
    st.text(f"Predicted Severity: {report['severity']}")  # Показываем оценку последствий.
    st.text(f"Bug Category: {report['category']}")  # Указываем категорию.
    st.write("**AI Explanation**")  # Отделяем объяснение от оценки.
    st.text(report["explanation"])  # Показываем ответ как текст без разметки.
    st.text(f"Possible cause: {report['possible_cause']}")  # Указываем гипотезу о причине.
    st.write("**Suggested Fix**")  # Обозначаем начало рекомендации.
    st.text(report["suggested_fix"])  # Оставляем исправление для ручной проверки.


# Показываем страницу для разбора ошибки по её описанию.
def bug_analyzer():
    st.header("Bug analyzer")  # Выводим название страницы.
    st.write("Describe a bug to estimate its severity.")  # Объясняем, что ввести.
    description = st.text_area("Bug description", max_chars=5000)  # Ограничиваем длину будущего запроса.
    state = st.session_state  # Храним результат между анализом и сохранением.
    if state.get("report", {}).get("description") != description.strip():  # Проверяем исходное описание.
        state.pop("report", None)  # Сбрасываем старый результат при изменении текста.
    # До нажатия кнопки объясняем, какие данные получит внешний сервис.
    st.warning("Show Result sends this description and up to 5 similar report excerpts to Google Gemini. Remove secrets first.")
    if st.button("Show Result"):  # Нажатие передаёт в Streamlit последний ввод из поля.
        if not description.strip():  # Пустую строку или пробелы нельзя анализировать.
            st.warning("Enter a bug description first.")  # Просим ввести описание.
            return  # Останавливаемся до чтения базы и вызова Gemini.
        state.pop("report", None)  # Убираем предыдущий ответ перед новой попыткой.
        try:  # Обрабатываем ошибки ввода, настроек и внешнего сервиса.
            state.report = ai.analyze_bug(description, db.get_all_bugs())  # Получаем единый отчёт.
        except ValueError as error:  # Получаем понятное сообщение для пользователя.
            st.error(str(error))  # Объясняем, почему нет результата.
    if "report" not in state:  # Проверяем, завершился ли анализ успешно.
        return  # Без результата ничего не показываем.
    report = state.report  # Берём анализ текущего описания.
    st.subheader("Generated Bug Report")  # Собираем все поля отчёта в одном месте.
    st.text(f"Title: {report['title']}")  # Показываем предложенный заголовок.
    st.text(f"Description: {report['description']}")  # Сохраняем исходную формулировку.
    show_analysis(report)  # Показываем оценку, причину и возможное исправление.
    st.text(f"Steps to reproduce: {report['steps']}")  # Показываем известные шаги.
    st.text(f"Expected result: {report['expected_result']}")  # Указываем ожидаемое поведение.
    st.text(f"Actual result: {report['actual_result']}")  # Показываем наблюдаемый результат.
    st.subheader("Similar Bugs")  # Отмечаем возможные дубликаты.
    if not report.get("similar"):  # Учитываем и пустой ответ, и отсутствие кандидатов.
        st.text("No potential duplicates identified.")  # Сообщаем об отсутствии совпадений.
    for item in report.get("similar", []):  # Перебираем подтверждённые форматом ссылки.
        st.text(f"#{item['id']}: {item['reason']}")  # Выводим номер и причину сходства.
    save_button(report, "Save Bug Report", "save_report")  # Записываем отчёт по запросу.


# Выбираем открытые задачи, запрашиваем порядок исправления и выводим сохранённую очередь.
def show_priorities():
    bugs = db.get_open_bugs()  # Получаем только открытые записи независимо от фильтров таблицы.
    if not bugs:  # Закрытые отчёты не нужно ранжировать.
        return  # Скрываем этот раздел, пока нет задач.
    st.subheader("Fix priority")  # Отделяем срочность от серьёзности последствий.
    ids = [bug["id"] for bug in bugs]  # Собираем доступные номера.
    selected = st.multiselect(  # Даём выбрать сразу несколько отчётов.
        "Open report IDs (up to 20)",  # Показываем ограничение на размер группы.
        ids,  # Разрешаем выбрать только открытые отчёты.
        default=ids[:20],  # Изначально выбираем первые двадцать.
        max_selections=20,  # Ограничиваем количество выбранных записей.
    )
    # Объясняем, какие записи будут отправлены и как изменится сохранённая очередь.
    st.warning("AI Prioritization sends selected report summaries to Google Gemini and replaces the previous ranking. Remove secrets first.")
    if st.button("AI Prioritization", disabled=not selected):  # Ждём выбора и подтверждения отправки.
        chosen = [bug for bug in bugs if bug["id"] in selected]  # Оставляем только выбранные отчёты.
        try:  # Сохраняем предыдущий порядок, если ответ не получен или неполон.
            ranking = ai.prioritize_bugs(chosen)  # Запрашиваем порядок и обоснования.
            db.update_priorities(ranking, selected)  # Записываем проверенный ответ в SQLite.
            st.rerun()  # Обновляем и таблицу, и очередь.
        except ValueError as error:  # Отображаем сообщение о проблеме.
            st.error(str(error))  # Объясняем, почему порядок не обновился.
    ranked = [bug for bug in bugs if bug["priority"] is not None]  # Пропускаем задачи вне последней оценки.
    ranked.sort(key=lambda bug: bug["priority"])  # Сортируем по сохранённому месту.
    for bug in ranked:  # Выводим задачи от самой срочной к менее срочным.
        st.text(f"{bug['priority']}. #{bug['id']} {bug['title']}")  # Показываем место, номер и заголовок.
        st.text(bug["priority_reason"])  # Объясняем рекомендацию модели.


# Выводим показатели по всем отчётам до применения фильтров таблицы.
def show_statistics(bugs):
    total = len(bugs)  # Считаем все сохранённые записи.
    opened = sum(bug["status"] == "Open" for bug in bugs)  # Каждая открытая ошибка прибавляет единицу.
    first, second, third = st.columns(3)  # Размещаем показатели на одной строке.
    first.metric("Total bugs", total)  # Показываем общее число отчётов.
    second.metric("Open", opened)  # Показываем число открытых ошибок.
    third.metric("Resolved", total - opened)  # Оставшиеся ошибки уже исправлены.
    if not bugs:  # Проверяем, есть ли данные для графиков.
        return  # Оставляем только нулевые показатели.
    with st.expander("Statistics"):  # Раскрываем графики по желанию пользователя.
        data = pd.DataFrame(bugs)  # Собираем записи в таблицу pandas.
        severity = data["severity"].value_counts()  # Считаем ошибки каждого уровня.
        dates = data["created_at"].str[:10]  # Оставляем дату UTC без времени.
        st.subheader("Bugs by Severity")  # Подписываем первый график.
        st.bar_chart(severity)  # Показываем количество по уровням.
        st.subheader("Bugs by Date")  # Подписываем второй график.
        st.bar_chart(dates.value_counts().sort_index())  # Сортируем столбцы по датам.


# Показываем страницу для работы с сохранёнными ошибками.
def bug_reports():
    st.header("Bug reports")  # Выводим название страницы.
    bugs = db.get_all_bugs()  # Получаем сохранённые отчёты из SQLite.
    show_statistics(bugs)  # Считаем показатели по всей базе.
    if not bugs:  # Сообщаем, почему таблицы пока нет.
        st.info("No saved bugs yet.")  # Подсказываем, что база пуста.
        return  # Завершаем вывод страницы.
    show_report_table(bugs)  # Даём сначала выбрать и проверить нужные отчёты.
    show_priorities()  # Показываем общий порядок независимо от условий поиска.


# Отбираем строки и показываем действия для выбранной записи.
def show_report_table(bugs):
    query = st.text_input("Search descriptions")  # Получаем часть описания для поиска.
    levels = sorted({bug["severity"] for bug in bugs})  # Собираем уровни без повторов.
    categories = sorted({bug["category"] for bug in bugs})  # Находим все сохранённые категории.
    left, middle, right = st.columns(3)  # Размещаем фильтры в один ряд.
    severity = left.selectbox("Severity", ["All"] + levels)  # Фильтруем по серьёзности.
    category = middle.selectbox("Category", ["All"] + categories)  # Выбираем категорию.
    status = right.selectbox("Status", ["All", "Open", "Resolved"])  # Выбираем состояние.
    matches = db.search_bugs(bugs, query, severity, category, status)  # Применяем все условия.
    if not matches:  # Проверяем, есть ли подходящие записи.
        st.info("No matching reports.")  # Объясняем, почему таблица пустая.
        return  # Останавливаем вывод списка.
    # Ставим важные для сравнения поля в начало таблицы.
    columns = ["id", "title", "status", "severity", "priority", "category", "description", "source", "created_at"]
    st.dataframe(matches, column_order=columns, hide_index=True)  # Оставляем подробности под таблицей.
    reports = {bug["id"]: bug for bug in matches}  # Связываем номер с полным отчётом.
    bug_id = st.selectbox("Report ID", list(reports))  # Выбираем номер из видимых строк.
    report = reports[bug_id]  # Получаем запись по её номеру.
    st.text(report["title"])  # Показываем название для проверки выбора.
    with st.expander("Report details"):  # Позволяем прочесть длинные поля без прокрутки таблицы.
        for field, value in report.items():  # Берём каждое поле выбранного отчёта.
            if value is not None and value != "":  # Пропускаем незаполненные поля.
                label = field.replace("_", " ").capitalize()  # Делаем название поля читаемым.
                st.text(f"{label}: {value}")  # Показываем текст отчёта без выполнения разметки.
    new_status = "Resolved" if report["status"] == "Open" else "Open"  # Определяем следующий статус.
    if st.button(f"Mark as {new_status}", key=f"status_{bug_id}"):  # Ждём нажатия кнопки.
        db.update_status(bug_id, new_status)  # Записываем новое состояние.
        st.rerun()  # Перерисовываем таблицу с актуальными данными.
    confirm = st.checkbox(f"Confirm deletion of report #{bug_id}")  # Просим подтвердить конкретный номер.
    if st.button("Delete report", disabled=not confirm) and confirm:  # Проверяем подтверждение ещё раз.
        db.delete_bug(bug_id)  # Удаляем выбранный отчёт из базы.
        st.rerun()  # Обновляем таблицу после удаления.


pages = ["Code analysis", "Bug analyzer", "Bug reports"]  # Задаём пункты меню в нужном порядке.
page = st.sidebar.radio("Navigation", pages)  # Запоминаем выбор пользователя в боковом меню.

if page == "Code analysis":  # При первом запуске выбран первый пункт.
    code_analysis()  # Показываем анализ файла.
elif page == "Bug analyzer":  # Проверяем, выбран ли второй пункт.
    bug_analyzer()  # Показываем анализ описания.
else:  # Остаётся третий пункт меню.
    bug_reports()  # Открываем список отчётов.
