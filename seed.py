"""
Demo course seeding - "Introduction to Python".

This runs once (only if the courses table is empty) so first-time reviewers
of the project have something real to click through even with zero AI keys
configured. Everything here is genuine stored content, deterministically
markable - it is clearly labelled as a Demo Course (is_demo=True) and the
frontend badges it accordingly. Nothing here is randomly generated.
"""
from sqlalchemy.orm import Session
import models


def seed_demo_course(db: Session):
    if db.query(models.Course).count() > 0:
        return

    course = models.Course(
        name="Introduction to Python",
        subject="Computer Science",
        description="A beginner-friendly introduction to core Python programming concepts: "
                     "variables, data types, conditionals, loops and functions.",
        difficulty="Beginner",
        learning_goal="Be able to read and write simple Python programs using core language features.",
        status="Not Started",
        is_demo=True,
    )
    db.add(course)
    db.commit()
    db.refresh(course)

    topics_data = [
        {
            "name": "Variables",
            "description": "How to store and name data in Python using variables.",
            "order": 0,
            "lesson": {
                "title": "Understanding Variables in Python",
                "objectives": [
                    "define what a variable is",
                    "create and assign variables in Python",
                    "explain Python's naming rules for variables",
                    "understand that variables can be reassigned",
                ],
                "introduction": "A variable is a named location used to store data in a program. In Python, "
                                 "you create a variable simply by assigning it a value with the '=' operator.",
                "key_concepts": ["Assignment (=)", "Dynamic typing", "Variable naming rules", "Reassignment"],
                "detailed_explanation": "In Python, you don't need to declare a variable's type in advance. "
                    "Writing `age = 25` creates a variable called `age` and stores the integer 25 in it. "
                    "Python figures out the type automatically - this is called dynamic typing. Variable names "
                    "must start with a letter or underscore, can contain letters, digits and underscores, and "
                    "are case-sensitive (`age` and `Age` are different variables). You can reassign a variable "
                    "at any time: `age = 26` simply replaces the old value.",
                "examples": [
                    "name = \"Ada\"  # a string variable",
                    "age = 30       # an integer variable",
                    "price = 9.99   # a float variable",
                    "age = age + 1  # reassigning based on the current value",
                ],
                "important_terms": [
                    {"term": "Variable", "definition": "A named reference to a value stored in memory."},
                    {"term": "Dynamic typing", "definition": "A variable's type is determined automatically from its value, not declared in advance."},
                    {"term": "Assignment operator", "definition": "The '=' symbol, used to give a variable a value."},
                ],
                "common_mistakes": [
                    "Using a variable before it has been assigned a value.",
                    "Starting a variable name with a digit (not allowed in Python).",
                    "Confusing '=' (assignment) with '==' (equality comparison).",
                ],
                "knowledge_check": [
                    {"question": "What does `x = 5` do in Python?", "type": "multiple_choice",
                     "options": ["Compares x to 5", "Creates a variable x and stores 5 in it", "Deletes x", "Prints 5"],
                     "correct_answer": "Creates a variable x and stores 5 in it"},
                ],
                "summary": "Variables let you store and reuse data by giving it a name. Python assigns types "
                            "automatically based on the value you provide.",
                "next_steps": "Now that you can store data, learn about the different data types Python supports.",
            },
        },
        {
            "name": "Data Types",
            "description": "Python's core built-in data types: strings, integers, floats, booleans, lists.",
            "order": 1,
            "lesson": {
                "title": "Core Python Data Types",
                "objectives": [
                    "identify Python's core built-in data types",
                    "distinguish int, float, str and bool",
                    "use the type() function to inspect a value's type",
                    "create and index a simple list",
                ],
                "introduction": "Every value in Python has a type, which determines what you can do with it. "
                                 "This lesson covers the most common built-in types you'll use every day.",
                "key_concepts": ["int", "float", "str", "bool", "list", "type()"],
                "detailed_explanation": "Python has several built-in data types. `int` represents whole numbers "
                    "(e.g. 7, -3). `float` represents decimal numbers (e.g. 3.14). `str` represents text, written "
                    "inside quotes (e.g. \"hello\"). `bool` represents True or False. `list` is an ordered, "
                    "changeable collection written with square brackets, e.g. `[1, 2, 3]`. You can check any "
                    "value's type with the built-in `type()` function, e.g. `type(3.14)` returns `<class 'float'>`.",
                "examples": [
                    "type(42)          # <class 'int'>",
                    "type(3.14)        # <class 'float'>",
                    "type(\"hello\")     # <class 'str'>",
                    "fruits = [\"apple\", \"banana\", \"cherry\"]\nfruits[0]  # \"apple\"",
                ],
                "important_terms": [
                    {"term": "int", "definition": "A whole number data type, e.g. 5 or -12."},
                    {"term": "float", "definition": "A decimal number data type, e.g. 3.14."},
                    {"term": "list", "definition": "An ordered, changeable collection of values."},
                ],
                "common_mistakes": [
                    "Assuming '5' (a string) and 5 (an integer) are the same thing.",
                    "Forgetting that list indexing starts at 0, not 1.",
                    "Mixing types in arithmetic without converting first (e.g. \"5\" + 5 raises an error).",
                ],
                "knowledge_check": [
                    {"question": "Which type would `3.14` be in Python?", "type": "multiple_choice",
                     "options": ["int", "float", "str", "bool"], "correct_answer": "float"},
                ],
                "summary": "Python's core types are int, float, str, bool and list. type() tells you what "
                            "type a value has.",
                "next_steps": "Next, learn how to make decisions in your programs using conditionals.",
            },
        },
        {
            "name": "Conditions",
            "description": "Making decisions in code with if / elif / else statements.",
            "order": 2,
            "lesson": {
                "title": "Conditional Logic: if, elif, else",
                "objectives": [
                    "write an if statement in Python",
                    "use elif and else to handle multiple branches",
                    "use comparison operators (==, !=, <, >, <=, >=)",
                    "combine conditions with and / or / not",
                ],
                "introduction": "Conditionals let your program make decisions and run different code depending "
                                 "on whether something is True or False.",
                "key_concepts": ["if", "elif", "else", "Comparison operators", "Boolean logic (and/or/not)"],
                "detailed_explanation": "An `if` statement runs a block of code only when its condition is True. "
                    "`elif` (\"else if\") lets you check additional conditions if the first was False, and `else` "
                    "runs when none of the previous conditions were True. Conditions are usually built with "
                    "comparison operators like `==` (equal), `!=` (not equal), `<`, `>`, `<=`, `>=`. You can "
                    "combine multiple conditions using `and`, `or` and `not`.",
                "examples": [
                    "age = 20\nif age >= 18:\n    print(\"Adult\")\nelse:\n    print(\"Minor\")",
                    "score = 72\nif score >= 90:\n    grade = \"A\"\nelif score >= 70:\n    grade = \"B\"\nelse:\n    grade = \"C\"",
                ],
                "important_terms": [
                    {"term": "Boolean", "definition": "A value that is either True or False."},
                    {"term": "Branch", "definition": "One possible path of execution chosen by a conditional."},
                ],
                "common_mistakes": [
                    "Using '=' instead of '==' inside a condition.",
                    "Forgetting the colon ':' at the end of an if/elif/else line.",
                    "Incorrect indentation of the code block under if/elif/else.",
                ],
                "knowledge_check": [
                    {"question": "Which operator checks equality in Python?", "type": "multiple_choice",
                     "options": ["=", "==", "!=", "eq"], "correct_answer": "=="},
                ],
                "summary": "if/elif/else statements let your program branch based on conditions built from "
                            "comparison and boolean operators.",
                "next_steps": "Next, learn how to repeat actions using loops.",
            },
        },
        {
            "name": "Loops",
            "description": "Repeating actions with for and while loops.",
            "order": 3,
            "lesson": {
                "title": "Repeating Actions with Loops",
                "objectives": [
                    "write a for loop to iterate over a sequence",
                    "write a while loop that repeats until a condition is False",
                    "use range() to loop a fixed number of times",
                    "use break and continue to control loop execution",
                ],
                "introduction": "Loops let you repeat a block of code multiple times without writing it out "
                                 "again and again.",
                "key_concepts": ["for loop", "while loop", "range()", "break", "continue"],
                "detailed_explanation": "A `for` loop iterates over each item in a sequence (like a list or the "
                    "output of `range()`). `for i in range(5):` runs the loop body with i = 0, 1, 2, 3, 4. A "
                    "`while` loop repeats as long as a condition remains True - you are responsible for making "
                    "sure the condition eventually becomes False, or the loop will run forever. `break` exits a "
                    "loop immediately; `continue` skips to the next iteration.",
                "examples": [
                    "for i in range(3):\n    print(i)  # prints 0, 1, 2",
                    "count = 0\nwhile count < 3:\n    print(count)\n    count += 1",
                    "for n in [1, 2, 3, 4]:\n    if n == 3:\n        break\n    print(n)",
                ],
                "important_terms": [
                    {"term": "Iteration", "definition": "One pass through the body of a loop."},
                    {"term": "Infinite loop", "definition": "A loop whose condition never becomes False, so it never stops."},
                ],
                "common_mistakes": [
                    "Forgetting to update the loop variable in a while loop, causing an infinite loop.",
                    "Off-by-one errors with range() (range(5) gives 0-4, not 1-5).",
                    "Using break when continue was intended, or vice versa.",
                ],
                "knowledge_check": [
                    {"question": "What does range(3) produce when looped over?", "type": "multiple_choice",
                     "options": ["1, 2, 3", "0, 1, 2", "0, 1, 2, 3", "1, 2"], "correct_answer": "0, 1, 2"},
                ],
                "summary": "for loops iterate over sequences; while loops repeat until a condition is False. "
                            "break and continue give you fine-grained control.",
                "next_steps": "Finally, learn how to package reusable logic into functions.",
            },
        },
        {
            "name": "Functions",
            "description": "Defining and calling reusable blocks of code with def.",
            "order": 4,
            "lesson": {
                "title": "Writing Reusable Functions",
                "objectives": [
                    "define a function using def",
                    "pass arguments into a function",
                    "return a value from a function",
                    "explain why functions help avoid repeated code",
                ],
                "introduction": "Functions let you package a block of code under a name so you can reuse it "
                                 "without copying and pasting.",
                "key_concepts": ["def", "parameters vs arguments", "return", "function call"],
                "detailed_explanation": "You define a function with the `def` keyword, followed by a name and "
                    "parentheses containing any parameters: `def greet(name):`. Inside the function body, you "
                    "can use those parameters like variables. The `return` statement sends a value back to "
                    "wherever the function was called. If a function has no return statement, it returns `None` "
                    "by default. You call a function by writing its name followed by parentheses with any "
                    "arguments: `greet(\"Ada\")`.",
                "examples": [
                    "def greet(name):\n    return f\"Hello, {name}!\"\n\ngreet(\"Ada\")  # \"Hello, Ada!\"",
                    "def add(a, b):\n    return a + b\n\nresult = add(2, 3)  # 5",
                ],
                "important_terms": [
                    {"term": "Parameter", "definition": "A named input a function expects, defined in its signature."},
                    {"term": "Argument", "definition": "The actual value passed into a function when it is called."},
                    {"term": "Return value", "definition": "The value a function sends back to its caller."},
                ],
                "common_mistakes": [
                    "Forgetting the colon after the function signature.",
                    "Forgetting to actually call the function (writing `greet` instead of `greet()`).",
                    "Expecting `print()` inside a function to give you a usable return value - print and return are different.",
                ],
                "knowledge_check": [
                    {"question": "Which keyword defines a function in Python?", "type": "multiple_choice",
                     "options": ["func", "def", "function", "lambda"], "correct_answer": "def"},
                ],
                "summary": "Functions, defined with def, let you name and reuse blocks of logic, optionally "
                            "taking parameters and returning a value.",
                "next_steps": "You now know the fundamentals - try building small programs that combine "
                               "variables, data types, conditionals, loops and functions.",
            },
        },
    ]

    for t in topics_data:
        topic = models.Topic(
            course_id=course.id, name=t["name"], description=t["description"],
            difficulty="Beginner", order=t["order"], estimated_study_time=25, status="Not Started",
        )
        db.add(topic)
        db.commit()
        db.refresh(topic)

        lesson_data = t["lesson"]
        lesson = models.Lesson(
            topic_id=topic.id, title=lesson_data["title"], difficulty="Beginner", estimated_duration=20,
            objectives=lesson_data["objectives"], introduction=lesson_data["introduction"],
            key_concepts=lesson_data["key_concepts"], detailed_explanation=lesson_data["detailed_explanation"],
            examples=lesson_data["examples"], important_terms=lesson_data["important_terms"],
            common_mistakes=lesson_data["common_mistakes"], knowledge_check=lesson_data["knowledge_check"],
            summary=lesson_data["summary"], next_steps=lesson_data["next_steps"],
            generated_by_ai=False,
        )
        db.add(lesson)
        db.commit()

        _seed_demo_questions(db, topic)

    db.commit()


def _seed_demo_questions(db: Session, topic: models.Topic):
    """A small set of hand-written, deterministic-markable demo questions per topic."""
    bank = {
        "Variables": [
            {"type": "mcq", "text": "What does `x = 5` do in Python?",
             "options": [{"key": "A", "text": "Compares x to 5"}, {"key": "B", "text": "Creates a variable x and stores 5 in it"},
                         {"key": "C", "text": "Deletes the variable x"}, {"key": "D", "text": "Prints the number 5"}],
             "correct_option": "B", "marks_available": 1,
             "explanation": "'=' is the assignment operator - it stores the value on the right into the variable on the left.",
             "learning_objective": "create and assign variables in Python"},
            {"type": "true_false", "text": "In Python, you must declare a variable's type before assigning it a value.",
             "correct_answer": False, "marks_available": 1,
             "explanation": "Python uses dynamic typing - the type is inferred automatically from the assigned value.",
             "learning_objective": "explain Python's naming rules for variables"},
            {"type": "short_answer", "text": "What operator is used to assign a value to a variable in Python?",
             "accepted_answers": ["=", "assignment operator", "equals sign"], "marks_available": 1,
             "explanation": "The single '=' sign is Python's assignment operator.",
             "learning_objective": "create and assign variables in Python"},
        ],
        "Data Types": [
            {"type": "mcq", "text": "Which built-in function tells you the type of a value in Python?",
             "options": [{"key": "A", "text": "typeof()"}, {"key": "B", "text": "type()"},
                         {"key": "C", "text": "kind()"}, {"key": "D", "text": "class()"}],
             "correct_option": "B", "marks_available": 1, "explanation": "type() returns a value's type.",
             "learning_objective": "use the type() function to inspect a value's type"},
            {"type": "true_false", "text": "A Python list is written using square brackets, e.g. [1, 2, 3].",
             "correct_answer": True, "marks_available": 1, "explanation": "Square brackets define a list literal.",
             "learning_objective": "create and index a simple list"},
            {"type": "short_answer", "text": "What data type would `3.14` be in Python?",
             "accepted_answers": ["float", "a float"], "marks_available": 1,
             "explanation": "Decimal numbers are represented by the float type.",
             "learning_objective": "distinguish int, float, str and bool"},
        ],
        "Conditions": [
            {"type": "mcq", "text": "Which operator checks for equality in a Python condition?",
             "options": [{"key": "A", "text": "="}, {"key": "B", "text": "=="},
                         {"key": "C", "text": "!="}, {"key": "D", "text": "eq"}],
             "correct_option": "B", "marks_available": 1, "explanation": "'==' compares two values for equality.",
             "learning_objective": "use comparison operators (==, !=, <, >, <=, >=)"},
            {"type": "true_false", "text": "An `elif` block runs even if an earlier `if` condition was True.",
             "correct_answer": False, "marks_available": 1,
             "explanation": "Only the first True branch in an if/elif/else chain runs.",
             "learning_objective": "use elif and else to handle multiple branches"},
            {"type": "open_response", "text": "Explain, with an example, the difference between using `and` versus `or` to combine two conditions in Python.",
             "rubric": [{"criterion": "Correctly explains 'and' requires both conditions True", "marks": 2},
                        {"criterion": "Correctly explains 'or' requires at least one condition True", "marks": 2},
                        {"criterion": "Provides a relevant example", "marks": 1}],
             "expected_concepts": ["and", "or", "boolean logic"], "marks_available": 5,
             "explanation": "'and' requires both sides True; 'or' requires at least one side True.",
             "learning_objective": "combine conditions with and / or / not"},
        ],
        "Loops": [
            {"type": "mcq", "text": "What values does `range(3)` produce when looped over?",
             "options": [{"key": "A", "text": "1, 2, 3"}, {"key": "B", "text": "0, 1, 2"},
                         {"key": "C", "text": "0, 1, 2, 3"}, {"key": "D", "text": "1, 2"}],
             "correct_option": "B", "marks_available": 1, "explanation": "range(3) yields 0, 1, 2 - it stops before 3.",
             "learning_objective": "use range() to loop a fixed number of times"},
            {"type": "true_false", "text": "A `while` loop is guaranteed to stop after a fixed number of iterations.",
             "correct_answer": False, "marks_available": 1,
             "explanation": "A while loop repeats until its condition is False - you must ensure that happens.",
             "learning_objective": "write a while loop that repeats until a condition is False"},
            {"type": "short_answer", "text": "Which keyword immediately exits a loop in Python?",
             "accepted_answers": ["break"], "marks_available": 1,
             "explanation": "'break' exits the nearest enclosing loop immediately.",
             "learning_objective": "use break and continue to control loop execution"},
        ],
        "Functions": [
            {"type": "mcq", "text": "Which keyword is used to define a function in Python?",
             "options": [{"key": "A", "text": "func"}, {"key": "B", "text": "def"},
                         {"key": "C", "text": "function"}, {"key": "D", "text": "lambda"}],
             "correct_option": "B", "marks_available": 1, "explanation": "'def' begins a function definition.",
             "learning_objective": "define a function using def"},
            {"type": "true_false", "text": "A function with no `return` statement returns `None` by default.",
             "correct_answer": True, "marks_available": 1, "explanation": "Python functions implicitly return None.",
             "learning_objective": "return a value from a function"},
            {"type": "open_response", "text": "Explain why using functions helps avoid repeated code, with a short example.",
             "rubric": [{"criterion": "Explains reuse of logic without copy-pasting", "marks": 2},
                        {"criterion": "Mentions parameters allowing different inputs", "marks": 2},
                        {"criterion": "Gives a relevant example", "marks": 1}],
             "expected_concepts": ["reuse", "parameters", "DRY"], "marks_available": 5,
             "explanation": "Functions let the same logic run with different inputs without duplicating code.",
             "learning_objective": "explain why functions help avoid repeated code"},
        ],
    }

    from assessments.validation import normalize_text
    for q in bank.get(topic.name, []):
        question = models.Question(
            topic_id=topic.id, type=q["type"], text=q["text"], difficulty="Beginner",
            marks_available=float(q.get("marks_available", 1)), options=q.get("options", []),
            correct_option=q.get("correct_option"), correct_answer_bool=q.get("correct_answer"),
            accepted_answers=q.get("accepted_answers", []), rubric=q.get("rubric", []),
            expected_concepts=q.get("expected_concepts", []), explanation=q.get("explanation", ""),
            learning_objective=q.get("learning_objective", ""), source="manual",
            normalized_text=normalize_text(q["text"]),
        )
        db.add(question)
    db.commit()

    questions = topic.questions
    if questions:
        assessment = models.Assessment(
            course_id=topic.course_id, topic_id=topic.id, title=f"{topic.name} Quiz (Demo)",
            description="Demo assessment with a mix of question types.", difficulty="Beginner",
            question_count=len(questions), pass_threshold_percent=60, source="manual",
        )
        db.add(assessment)
        db.commit()
        db.refresh(assessment)
        for i, q in enumerate(questions):
            shuffled = None
            if q.type == "mcq" and q.options:
                shuffled = [{"display_key": o["key"], "text": o["text"], "original_key": o["key"]} for o in q.options]
            db.add(models.AssessmentQuestion(assessment_id=assessment.id, question_id=q.id, order=i, shuffled_options=shuffled))
        db.commit()
