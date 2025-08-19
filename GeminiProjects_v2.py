#!/usr/bin/env python3
import os
import sys
import json
import requests
import argparse
from datetime import datetime

# --- Dependencies ---
# This script requires the python-dotenv library.
# Install it using: pip install python-dotenv
try:
    from dotenv import load_dotenv
except ImportError:
    print("Warning: python-dotenv library not found. .env file will not be loaded.")
    print("Install it using: pip install python-dotenv")
    def load_dotenv(): pass # No-op if not installed

# --- Configuration ---
CONFIG_DIR = os.path.expanduser("~/.gemini_projects")
PROJECTS_FILE = os.path.join(CONFIG_DIR, "projects.json")
ACTIVE_PROJECT_FILE = os.path.join(CONFIG_DIR, "active_project.txt")
API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-05-20:generateContent"
DEFAULT_IGNORE_DIRS = {".git", "__pycache__", "node_modules", "build", "dist", "venv"}
DEFAULT_IGNORE_EXTS = {".pyc", ".o", ".so", ".a", ".dll", ".exe", ".class", ".jar", ".war", ".ear", ".zip", ".tar", ".gz", ".rar", ".7z", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".ico", ".tif", ".tiff", ".mp3", ".wav", ".ogg", ".mp4", ".avi", ".mov", ".wmv", ".flv", ".mkv", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}

PROFESSIONAL_PROMPTS = {
    "explain": "Provide a high-level explanation of the entire project's architecture and purpose. Identify the main components and how they interact.",
    "test": "Based on the provided code, write a comprehensive suite of unit tests for the most critical functions. Use the appropriate testing framework for the detected language.",
    "refactor": "Analyze the codebase for areas that could be refactored to improve readability, performance, and maintainability. Provide specific code examples for your suggestions.",
    "improve": "Suggest 3-5 concrete improvements for this project. These could be new features, performance optimizations, or dependency updates. Justify each suggestion.",
    "docs": "Generate professional-quality documentation for the public-facing API or main functions in this project. Use a standard documentation format like JSDoc, reStructuredText, or Markdown.",
    "bugs": "Perform a thorough code review to find potential bugs, race conditions, or security vulnerabilities. For each issue found, explain the risk and suggest a fix.",
    "readme": "Create a complete README.md file for this project, including a project title, description, installation instructions, usage examples, and a license section (assume MIT License).",
}

class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

class GeminiCLI:
    """A CLI tool for interacting with the Gemini API with project-wide context."""

    def __init__(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.projects = self._load_projects_config()
        self.active_project = self._get_active_project()
        self.project_context = ""
        self.context_files = []
        self.history = []
        if self.active_project:
            self.load_project_context()
            self.history = self._load_history()

    def _load_projects_config(self):
        if not os.path.exists(PROJECTS_FILE):
            return {}
        try:
            with open(PROJECTS_FILE, 'r') as f:
                return json.load(f)
        except (IOError, json.JSONDecodeError):
            return {}

    def _save_projects_config(self):
        with open(PROJECTS_FILE, 'w') as f:
            json.dump(self.projects, f, indent=2)

    def _get_active_project(self):
        if not os.path.exists(ACTIVE_PROJECT_FILE):
            return None
        try:
            with open(ACTIVE_PROJECT_FILE, 'r') as f:
                project_name = f.read().strip()
                return project_name if project_name in self.projects else None
        except IOError:
            return None

    def _set_active_project(self, project_name):
        with open(ACTIVE_PROJECT_FILE, 'w') as f:
            f.write(project_name)
        self.active_project = project_name

    def _get_history_file_path(self):
        if not self.active_project:
            return None
        return os.path.join(CONFIG_DIR, f"{self.active_project}.history.json")

    def _load_history(self):
        history_file = self._get_history_file_path()
        if not history_file or not os.path.exists(history_file):
            return []
        try:
            with open(history_file, 'r') as f:
                return json.load(f)
        except (IOError, json.JSONDecodeError):
            return []

    def _save_history(self):
        history_file = self._get_history_file_path()
        if not history_file:
            return
        try:
            with open(history_file, 'w') as f:
                json.dump(self.history, f, indent=2)
        except IOError as e:
            self.print_color(f"Error saving history: {e}", Colors.FAIL)

    def print_color(self, text, color):
        print(f"{color}{text}{Colors.ENDC}")

    def load_project_context(self):
        """Loads the context for the currently active project."""
        if not self.active_project:
            self.print_color("No active project. Use /switch or /new.", Colors.WARNING)
            return
        
        project_dir = self.projects.get(self.active_project)
        if not project_dir or not os.path.isdir(project_dir):
            self.print_color(f"Error: Directory for project '{self.active_project}' not found: {project_dir}", Colors.FAIL)
            return

        self.print_color(f"Loading project '{self.active_project}' from: {project_dir}", Colors.OKCYAN)
        self.project_context = ""
        self.context_files = []
        
        for root, dirs, files in os.walk(project_dir):
            dirs[:] = [d for d in dirs if d not in DEFAULT_IGNORE_DIRS]
            for file in files:
                if os.path.splitext(file)[1].lower() in DEFAULT_IGNORE_EXTS:
                    continue
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    relative_path = os.path.relpath(file_path, project_dir)
                    self.project_context += f"--- FILE: {relative_path} ---\n\n{content}\n\n"
                    self.context_files.append(relative_path)
                except Exception:
                    pass
        
        self.print_color(f"Loaded {len(self.context_files)} files into context.", Colors.OKGREEN)

    def call_gemini_api(self, prompt):
        if not self.api_key:
            return (f"{Colors.FAIL}Error: GOOGLE_API_KEY not found.\n"
                    f"{Colors.WARNING}Please create a .env file with your key or set the environment variable.{Colors.ENDC}")

        # Get the current local time and format it nicely.
        current_time = datetime.now().strftime('%A, %B %d, %Y at %I:%M:%S %p %Z')
        
        context_instructions = (
            "If the project context is empty, assume you are starting a new project from scratch. "
            "Be proactive and offer to help create the first file, like a README.md or a .gitignore, or outline the project structure."
        ) if not self.project_context else ""

        full_prompt = (f"You are an expert software developer AI assistant.\n"
                       f"The user's current local time is: {current_time}.\n"
                       f"{context_instructions}\n\n"
                       f"Analyze the following project files and then answer the user's request.\n\n"
                       f"--- PROJECT CONTEXT START ---\n"
                       f"{self.project_context if self.project_context else 'No files loaded. This is a new project.'}\n"
                       f"--- PROJECT CONTEXT END ---\n\n"
                       f"USER REQUEST:\n{prompt}")
        
        payload = {"contents": [{"role": "user", "parts": [{"text": full_prompt}]}]}
        api_url_with_key = f"{API_BASE_URL}?key={self.api_key}"

        try:
            response = requests.post(api_url_with_key, json=payload, headers={'Content-Type': 'application/json'})
            response.raise_for_status()
            result = response.json()
            
            if 'candidates' in result and result.get('candidates'):
                return result['candidates'][0].get('content', {}).get('parts', [{}])[0].get('text', "Sorry, I couldn't generate a valid response.")
            if 'promptFeedback' in result:
                return f"Error: Request blocked. Reason: {result['promptFeedback'].get('blockReason', 'Unknown')}"
            return f"Error: Unexpected API response:\n{json.dumps(result, indent=2)}"
        except requests.exceptions.RequestException as e:
            return f"Error: API request failed: {e}"
        except Exception as e:
            return f"An unexpected error occurred: {e}"

    def handle_command(self, user_input):
        parts = user_input.strip().split()
        if not parts: return
        command, args = parts[0], parts[1:]

        if command == "/exit":
            self._save_history()
            self.print_color("Goodbye!", Colors.HEADER)
            sys.exit(0)
        elif command == "/help": self.show_help()
        elif command == "/new": self._command_new(args)
        elif command == "/switch": self._command_switch(args)
        elif command == "/list": self._command_list()
        elif command == "/current": self._command_current()
        elif command == "/reload": self.load_project_context()
        elif command == "/context": self._command_context()
        elif command == "/prompts": self.show_prompts()
        elif command == "/run": self._command_run(args)
        elif command == "/history": self.show_history()
        elif command == "/clear":
            os.system('cls' if os.name == 'nt' else 'clear')
            self.print_color("Screen cleared.", Colors.OKGREEN)
        elif command.startswith('/'):
            self.print_color(f"Unknown command: '{command}'. Type /help for a list of commands.", Colors.FAIL)
        else:
            self.process_prompt(user_input)

    def _command_new(self, args):
        if not args:
            self.print_color("Usage: /new <project_name> [directory_path]", Colors.WARNING)
            return
        
        name = args[0]
        if name in self.projects:
            self.print_color(f"Project '{name}' already exists.", Colors.FAIL)
            return

        if len(args) > 1:
            path_str = ' '.join(args[1:])
        else:
            path_str = input(f"Enter directory path for '{name}': ")
        
        path = os.path.abspath(os.path.expanduser(path_str))

        if not os.path.isdir(path):
            create = input(f"Directory does not exist: {path}\nCreate it? (y/n): ").lower().strip()
            if create == 'y':
                try:
                    os.makedirs(path)
                    self.print_color(f"Directory created.", Colors.OKGREEN)
                except OSError as e:
                    self.print_color(f"Failed to create directory: {e}", Colors.FAIL)
                    return
            else:
                self.print_color("Project creation cancelled.", Colors.WARNING)
                return

        self.projects[name] = path
        self._save_projects_config()
        self.print_color(f"Project '{name}' created for path '{path}'.", Colors.OKGREEN)
        self._command_switch([name])

    def _command_switch(self, args):
        if not args:
            self.print_color("Usage: /switch <project_name>", Colors.WARNING)
            return
        name = args[0]
        if name not in self.projects:
            self.print_color(f"Project '{name}' not found.", Colors.FAIL)
            return
        self._save_history() # Save history of the old project
        self._set_active_project(name)
        self.project_context = ""
        self.context_files = []
        self.load_project_context()
        self.history = self._load_history()
        self.print_color(f"Switched to project '{name}'.", Colors.OKGREEN)

    def _command_list(self):
        if not self.projects:
            self.print_color("No projects created yet. Use /new to create one.", Colors.OKBLUE)
            return
        self.print_color("--- Available Projects ---", Colors.HEADER)
        for name, path in sorted(self.projects.items()):
            prefix = " *" if name == self.active_project else "  "
            self.print_color(f"{prefix} {name:<20} -> {path}", Colors.OKCYAN)
    
    def _command_current(self):
        if not self.active_project:
            self.print_color("No active project.", Colors.OKBLUE)
            return
        path = self.projects[self.active_project]
        self.print_color(f"Current project: '{self.active_project}' ({path})", Colors.OKGREEN)

    def _command_context(self):
        if not self.context_files:
            self.print_color("No files loaded in context for the current project.", Colors.OKBLUE)
            return
        self.print_color("Files in context:", Colors.HEADER)
        for f in sorted(self.context_files): print(f"  - {f}")

    def _command_run(self, args):
        if not args or args[0] not in PROFESSIONAL_PROMPTS:
            self.print_color(f"Usage: /run <key>. Keys: {', '.join(PROFESSIONAL_PROMPTS.keys())}", Colors.WARNING)
            return
        self.process_prompt(PROFESSIONAL_PROMPTS[args[0]])

    def process_prompt(self, prompt):
        if not self.active_project:
            self.print_color("Please create or switch to a project first.", Colors.FAIL)
            return
        self.print_color("You:", Colors.OKGREEN); print(prompt)
        self.print_color("\nGemini is thinking...", Colors.OKCYAN)
        response = self.call_gemini_api(prompt)
        self.print_color("\nGemini:", Colors.OKBLUE); print(response)
        self.history.append({"user": prompt, "gemini": response, "timestamp": datetime.now().isoformat()})

    def show_help(self):
        self.print_color("--- Gemini Project Assistant Help ---", Colors.HEADER)
        print("""
    Project Commands:
    /new <name> [path]    - Create a new project. Path is optional.
    /switch <name>        - Switch to an existing project.
    /list                 - List all available projects.
    /current              - Show the currently active project.

    Interaction Commands:
    /reload               - Reload files from the current project directory.
    /context              - List all files currently in the project context.
    /prompts              - List all available pre-defined professional prompts.
    /run <prompt_key>     - Execute a pre-defined prompt (e.g., /run test).
    
    General Commands:
    /history              - Show the full conversation history for this project.
    /clear                - Clear the terminal screen.
    /help                 - Show this help message.
    /exit                 - Exit the application and save history.
        """)

    def show_prompts(self):
        self.print_color("--- Available Professional Prompts ---", Colors.HEADER)
        for key, value in PROFESSIONAL_PROMPTS.items():
            self.print_color(f"  {key}:", Colors.OKGREEN); print(f"    {value}")

    def show_history(self):
        if not self.history:
            self.print_color("No history for this project.", Colors.OKBLUE)
            return
        self.print_color(f"--- History for {self.active_project} ---", Colors.HEADER)
        for entry in self.history:
            ts = datetime.fromisoformat(entry['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
            self.print_color(f"\n[{ts}]", Colors.WARNING)
            self.print_color("You:", Colors.OKGREEN); print(entry['user'])
            self.print_color("Gemini:", Colors.OKBLUE); print(entry['gemini'])
            print("-" * 20)

    def start(self):
        self.print_color("Welcome to the Gemini Project Assistant!", Colors.HEADER)
        if not self.api_key:
            self.print_color("Warning: GOOGLE_API_KEY not found.", Colors.WARNING)
            self.print_color("Please create a .env file or set the environment variable.", Colors.WARNING)
        
        if self.active_project:
            self.print_color(f"Active project: '{self.active_project}'", Colors.OKCYAN)
        else:
            self.print_color("No active project. Use '/new <name> [path]' to get started.", Colors.OKCYAN)
        
        self.show_help()

        while True:
            try:
                prompt_text = f"({self.active_project or 'No Project'})> "
                user_input = input(prompt_text)
                if user_input.strip():
                    self.handle_command(user_input)
            except (KeyboardInterrupt, EOFError):
                self.handle_command("/exit")

if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser(description="A CLI for interacting with Gemini, using a whole project as context.")
    parser.add_argument("project_name", nargs='?', default=None, help="Switch to a project on startup.")
    args = parser.parse_args()

    cli = GeminiCLI()
    if args.project_name:
        cli.handle_command(f"/switch {args.project_name}")

    cli.start()
