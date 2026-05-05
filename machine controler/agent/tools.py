# actions my comoputer can perform
import os
import subprocess

def create_folder(name):
    os.makedirs(name, exist_ok=True)
    return f"Folder '{name}' created."

def open_app(app):
    subprocess.run(["open", "-a", app])
    return f"{app} opened."

def run_python(file):
    subprocess.run(["python3", file])
    return f"Executed {file}"