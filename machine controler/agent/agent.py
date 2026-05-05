# ai reasoning agent that can use tools to automate tasks on the computer
import ollama
import json
from tools import create_folder, open_app, run_python

TOOLS = {
    "create_folder": create_folder,
    "open_app": open_app,
    "run_python": run_python
}

MODEL = "gemma:2b"

def run_agent(prompt):

    system_prompt = """
You are a computer automation agent.

Return JSON only.

Example:
{
 "tool": "create_folder",
 "arguments": {"name": "project"}
}
"""

    response = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ]
    )

    command = json.loads(response["message"]["content"])

    tool = command["tool"]
    args = command["arguments"]

    result = TOOLS[tool](**args)

    return result