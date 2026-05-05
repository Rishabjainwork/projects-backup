#entry point
from agent import run_agent

while True:

    task = input("Task: ")

    result = run_agent(task)

    print("Result:", result)