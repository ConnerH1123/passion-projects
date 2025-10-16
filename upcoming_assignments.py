import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup

def get_login_info():
    username = input("What is your NetID?: ")
    password = input("What is your password?: ")
    return username, password

def get_learning_suite_info(username,password):
    """Returns a nested list with all the assignments (past and future)
    for every class on LearningSuite"""
    options = Options()
    # options.add_argument("--headless=new")
    driver = webdriver.Chrome(options=options)
    driver.maximize_window()
    print("Logging in to Learning Suite...")
    try:
        driver.get("https://learningsuite.byu.edu/")
    except Exception:
        raise RuntimeError("Unable to access Learning Suite. Check internet connectivity")
    usernameElement = driver.find_element(By.ID, "username")
    passwordElement = driver.find_element(By.ID, "password")
    usernameElement.send_keys(username)
    passwordElement.send_keys(password)
    driver.find_element(By.NAME, "submit").click()
    try:
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CLASS_NAME, "app"))
        )
    except Exception:
        raise RuntimeError("Invalid credentials")
    print("You should receive a DUO notification in a few moments...")
    try:
        WebDriverWait(driver, 40).until(
            EC.presence_of_element_located((By.ID, "dont-trust-browser-button"))
        ).click()
    except Exception:
        raise RuntimeError("Session timed out")
    print("Login successful")
    print("Retrieving assignment info...")
    try:
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.LINK_TEXT, "Prioritizer"))
        ).click()
    except Exception:
        raise RuntimeError("Page refused to load")
    if driver.title != "BYU Learning Suite":
        raise RuntimeError("Unable to access Learning Suite")
    page = driver.page_source
    soup = BeautifulSoup(page, "html.parser")
    content = soup.find_all("script")
    assignmentInfo = []
    for tab in content:
        if "assignments" in str(tab):
            assignmentInfo.append(tab)
        if "var courses" in str(tab):
            courses = str(tab).split("var courses =			[{")[1].split("}];")[0].split("},{")
            courseDict = {course[6:18]:course.split(",")[1].split(":")[1].strip('"') for course in courses}
            assignmentInfo.insert(0,courseDict)
    driver.quit()
    if assignmentInfo == []:
        print("No assignments found")
    return assignmentInfo

def clean_up_commas(lst):
    """If there is an assignment name that has a comma, that part of the name got
    separated into a separate list, so this function fixes that (specific to LS data)"""
    iterator = [x for x in range(len(lst))]
    for i in iterator:
        while not ":" in lst[i]:
            lst[i-1] += f',{lst.pop(i)}'
            iterator.insert(i+1,i)
            iterator.pop()

def isolate_LS_assignments(data):
    if not data:
        return {}
    courseDict = data.pop(0)
    assignments = str(data[0]).split("},{")
    assignments[0] = assignments[0].split("[{")[1]
    assignmentIndex = {}
    # Separate each assignment into a list of data
    # Also shorten assignments list to get rid of redundancies
    for i in range(len(assignments)):
        if '}];' in assignments[i]:
            assignments[i] = assignments[i].split("}];")[0]
        if '"title"' in assignments[i]:
            assignments[:] = assignments[:i]
            break
        assignments[i] = assignments[i].split(",")
        clean_up_commas(assignments[i])
        for info in assignments[i]:
            if '"name":' in info:
                name = info.replace('"name":',"")
                assignmentIndex[name] = {}
    for assignment in assignments:
        for key in assignmentIndex.keys():
            if f'"name":{key}' in assignment:
                for i in range(len(assignment)):
                    info = assignment[i]
                    data = info.split(":",1)
                    name = data[0]
                    specificData = data[1].strip('"')
                    assignmentIndex[key][name] = specificData
    for key in assignmentIndex.keys():
        assignmentIndex[key]['"dueDate"'] = time.asctime(time.strptime(assignmentIndex[key]['"dueDate"'],"%Y-%m-%d %H:%M:%S"))
        assignmentIndex[key]['"courseName"'] = courseDict[assignmentIndex[key]['"courseID"']]
    return assignmentIndex

def get_canvas_info(username,password):
    options = Options()
    options.add_argument("--headless=new")
    driver = webdriver.Chrome(options=options)
    driver.maximize_window()
    print("Logging in to Canvas...")
    try:
        driver.get("https://byu.instructure.com/grades")
    except Exception as e:
        raise RuntimeError("Unable to access Canvas. Check internet connectivity")
    usernameElement = driver.find_element(By.ID, "username")
    passwordElement = driver.find_element(By.ID, "password")
    usernameElement.send_keys(username)
    passwordElement.send_keys(password)
    driver.find_element(By.NAME, "submit").click()
    try:
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CLASS_NAME, "app"))
        )
    except Exception:
        raise RuntimeError("Invalid credentials")
    print("You should receive a DUO notification in a few moments...")
    try:
        WebDriverWait(driver, 40).until(
            EC.presence_of_element_located((By.ID, "dont-trust-browser-button"))
        ).click()
    except Exception:
        raise RuntimeError("Session timed out")
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.LINK_TEXT, "Account"))
        )
    except Exception:
        raise RuntimeError("Unable to access website")
    print("Login successful")
    url = driver.current_url.replace("/grades", "")
    page = BeautifulSoup(driver.page_source, "html.parser")
    info = page.find_all("td", {"class": "course"})
    links = []
    for course in info:
        qmarks = []
        for i in range(len(str(course))):
            if str(course)[i] == '"':
                qmarks.append(i)
        links.append(str(course)[qmarks[2] + 1:qmarks[3]])
    assignments = []
    print("Retrieving assignment info...")
    for link in links:
        driver.switch_to.new_window('tab')
        driver.get(f"{url}{link}")
        newPage = BeautifulSoup(driver.page_source, "html.parser")
        assignments.append(newPage.find_all("tr", {"class": "student_assignment editable"}))
        assignments[-1].append(newPage.find("title").text.split(": ", 1)[1])
    if assignments == [] or assignments[0] == []:
        print("No assignments found")
    driver.quit()
    return assignments

def isolate_canvas_assignments(data):
    assignmentIndex = {}
    for course in data:
        courseName = course.pop()
        for assignment in course:
            name = str(assignment.find_all("a")[0]).split(",")[0]
            name = name.split(">")[1].split('<')[0]
            dueDate = assignment.find_all("td", {"class":"due"})[0].text.strip()
            otherInfo = assignment.find_all("span")
            for tab in otherInfo:
                if "class=" in str(tab):
                    continue
                score = tab.text.strip("/").strip()
            if not dueDate == "":
                try:
                    assignmentIndex[f'"{name}"'] = {'"name"': name, '"dueDate"': time.asctime(time.strptime(f"{dueDate} 2025", "%b %d by %I:%M%p %Y")), '"score"': score, '"courseName"': courseName}
                except Exception:
                    assignmentIndex[f'"{name}"'] = {'"name"': name, '"dueDate"': time.asctime(time.strptime(f"{dueDate} 2025", "%b %d by %I%p %Y")), '"score"': score,'"courseName"': courseName}
    return assignmentIndex

def string_to_sec(date):
    return time.mktime(time.strptime(date))

def get_assignments(username, password):
    assignments = []
    try:
        LSdata = get_learning_suite_info(username, password)
        LSwork = isolate_LS_assignments(LSdata)
        for key in LSwork.keys():
            assignments.append([LSwork[key]['"dueDate"'], LSwork[key]['"name"'], LSwork[key]['"courseName"']])
    except RuntimeError as e:
        print(e)
        exit()
    try:
        CanvasInfo = get_canvas_info(username, password)
        CanvasWork = isolate_canvas_assignments(CanvasInfo)
        for key in CanvasWork.keys():
            assignments.append(
                [CanvasWork[key]['"dueDate"'], CanvasWork[key]['"name"'], CanvasWork[key]['"courseName"']])
    except RuntimeError as e:
        print(e)
        exit()
    return assignments

def assignment_sorter(assignmentList):
    def merger(list1,list2):
        mergedList = []
        while len(list1) + len(list2) > 0:
            if len(list1) == 0 or len(list2) == 0:
                mergedList.extend(list1 + list2)
                break
            elif string_to_sec(list1[0][0]) < string_to_sec(list2[0][0]):
                mergedList.append(list1.pop(0))
            else:
                mergedList.append(list2.pop(0))
        while len(mergedList) and string_to_sec(mergedList[0][0]) < time.time():
            mergedList.pop(0)
        return mergedList

    if len(assignmentList) <= 1:
        return assignmentList
    else:
        front = assignmentList[:len(assignmentList)//2]
        end = assignmentList[len(assignmentList)//2:]
        return merger(assignment_sorter(front),assignment_sorter(end))

def is_soon(date):
    tomorrow = time.ctime(time.time() + 86400)
    if tomorrow[:3] == 'Sun':
        tomorrow = time.ctime(time.mktime(time.strptime(tomorrow)) + 86400)
    soon = f"{tomorrow[:11]}12:00:00 {tomorrow[-4:]}"
    if string_to_sec(date) < string_to_sec(soon):
        return True
    else:
        return False

def fancy_print(assignmentList):
    print()
    print(f"{"DATE".center(25)}|{"ASSIGNMENT".center(30)}")
    print(f"{" DUE SOON ".center(52,"=")}")
    hasDivider = False
    for element in assignmentList:
        if not is_soon(element[0]) and not hasDivider:
            print("".center(52,"="))
            hasDivider = True
        print(f"{element[0]} | {element[1]} ({element[2]})")
    print(f"{"SCROLL UP TO SEE UPCOMING ASSIGNMENTS".center(52, "^")}")

if __name__ == '__main__':
    username, password = get_login_info()
    assignments = get_assignments(username, password)
    sortedAssignments = assignment_sorter(assignments)
    fancy_print(sortedAssignments)
