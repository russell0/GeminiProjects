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
from dotenv import load_dotenv

# --- Configuration ---
# The base API URL for the Gemini model. The API key will be appended.
API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-05-20:generateContent"
# File to store conversation history.
HISTORY_FILE = os.path.expanduser("~/.gemini_project_assistant_history.json")
# Default ignored directories and file extensions.
DEFAULT_IGNORE_DIRS = {".git", "__pycache__", "node_modules", "build", "dist", "venv"}
DEFAULT_IGNORE_EXTS = {".pyc", ".o", ".so", ".a", ".dll", ".exe", ".class", ".jar", ".war", ".ear", ".zip", ".tar", ".gz", ".rar", ".7z", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".ico", ".tif", ".tiff", ".mp3", ".wav", ".ogg", ".mp4", ".avi", ".mov", ".wmv", ".flv", ".mkv", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}

# Pre-defined prompts for professional software development.
PROFESSIONAL_PROMPTS = {
    "explain": "Provide a high-level explanation of the entire project's architecture and purpose. Identify the main components and how they interact.",
    "test": "Based on the provided code, write a comprehensive suite of unit tests for the most critical functions. Use the appropriate testing framework for the detected language.",
    "refactor": "Analyze the codebase for areas that could be refactored to improve readability, performance, and maintainability. Provide specific code examples for your suggestions.",
    "improve": "Suggest 3-5 concrete improvements for this project. These could be new features, performance optimizations, or dependency updates. Justify each suggestion.",
    "docs": "Generate professional-quality documentation for the public-facing API or main functions in this project. Use a standard documentation format like JSDoc, reStructuredText, or Markdown.",
    "bugs": "Perform a thorough code review to find potential bugs, race conditions, or security vulnerabilities. For each issue found, explain the risk and suggest a fix.",
    "readme": "Create a complete README.md file for this project, including a project title, description, installation instructions, usage examples, and a license section (assume MIT License).",
}

# --- ANSI Color Codes for Terminal Output ---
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

# --- Core Application Logic ---

class GeminiCLI:
    """A CLI tool for interacting with the Gemini API with project-wide context."""

    def __init__(self, project_dir=None):
        self.project_dir = os.path.abspath(project_dir) if project_dir else None
        self.project_context = ""
        self.context_files = []
        self.history = self.load_history()
        self.session_messages = []
        # Load API key from environment (which .env file populates)
        # self.api_key = os.getenv("GEMINI_API_KEY")
        self.api_key = os.getenv("GOOGLE_API_KEY")

    def print_color(self, text, color):
        """Prints text in a specified color."""
        print(f"{color}{text}{Colors.ENDC}")

    def load_project_context(self):
        """Walks the project directory and loads all valid files into context."""
        if not self.project_dir or not os.path.isdir(self.project_dir):
            self.print_color(f"Error: Directory '{self.project_dir}' not found or is not a directory.", Colors.FAIL)
            return

        self.print_color(f"Loading project context from: {self.project_dir}", Colors.OKCYAN)
        self.project_context = ""
        self.context_files = []
        
        for root, dirs, files in os.walk(self.project_dir):
            # Exclude ignored directories
            dirs[:] = [d for d in dirs if d not in DEFAULT_IGNORE_DIRS]
            
            for file in files:
                file_path = os.path.join(root, file)
                file_ext = os.path.splitext(file)[1].lower()

                if file_ext in DEFAULT_IGNORE_EXTS:
                    continue

                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    relative_path = os.path.relpath(file_path, self.project_dir)
                    self.project_context += f"--- FILE: {relative_path} ---\n\n{content}\n\n"
                    self.context_files.append(relative_path)
                except Exception as e:
                    # Ignore files that can't be read
                    pass
        
        if not self.context_files:
            self.print_color("Warning: No readable files found in the project directory.", Colors.WARNING)
        else:
            self.print_color(f"Successfully loaded {len(self.context_files)} files into context.", Colors.OKGREEN)

    def call_gemini_api(self, prompt):
        """Sends a prompt to the Gemini API, handling authentication and errors."""
        if not self.api_key:
            return (f"{Colors.FAIL}Error: GEMINI_API_KEY not found.\n"
                    f"{Colors.WARNING}Please create a .env file with your key or set the environment variable.{Colors.ENDC}")

        if not self.project_context:
            self.print_color("Warning: No project context is loaded. The model's response will be limited.", Colors.WARNING)
            self.print_color("Use the '/load <directory>' command to load a project.", Colors.WARNING)

        full_prompt = f"""
You are an expert software developer AI assistant.
Analyze the following project files and then answer the user's request.

--- PROJECT CONTEXT START ---
{self.project_context if self.project_context else "No files loaded."}
--- PROJECT CONTEXT END ---

USER REQUEST:
{prompt}
"""
        payload = {
            "contents": [{"role": "user", "parts": [{"text": full_prompt}]}]
        }
        
        api_url_with_key = f"{API_BASE_URL}?key={self.api_key}"

        try:
            response = requests.post(api_url_with_key, json=payload, headers={'Content-Type': 'application/json'})
            response.raise_for_status()
            result = response.json()
            
            if 'candidates' in result and result['candidates']:
                content = result['candidates'][0].get('content', {})
                if 'parts' in content and content['parts']:
                    return content['parts'][0].get('text', "Sorry, I couldn't generate a valid response.")
            
            if 'promptFeedback' in result and 'blockReason' in result['promptFeedback']:
                return f"Error: Request was blocked. Reason: {result['promptFeedback']['blockReason']}"
                
            return f"Error: Received an unexpected response structure from the API:\n{json.dumps(result, indent=2)}"

        except requests.exceptions.RequestException as e:
            return f"Error: API request failed: {e}"
        except Exception as e:
            return f"An unexpected error occurred: {e}"

    def handle_command(self, user_input):
        """Processes user input, distinguishing commands from prompts."""
        parts = user_input.strip().split()
        if not parts:
            return
        command = parts[0]
        args = parts[1:]

        if command == "/exit":
            self.save_history()
            self.print_color("Goodbye!", Colors.HEADER)
            sys.exit(0)
        elif command == "/help":
            self.show_help()
        elif command == "/load":
            if not args:
                self.print_color("Usage: /load <directory_path>", Colors.WARNING)
            else:
                self.project_dir = ' '.join(args)
                self.load_project_context()
        elif command == "/reload":
            if not self.project_dir:
                 self.print_color("No project directory loaded. Use /load <directory_path> first.", Colors.WARNING)
            else:
                self.load_project_context()
        elif command == "/context":
            if not self.context_files:
                self.print_color("No files are loaded in the current context.", Colors.OKBLUE)
            else:
                self.print_color("Files in context:", Colors.HEADER)
                for f in sorted(self.context_files):
                    print(f"  - {f}")
        elif command == "/prompts":
            self.show_prompts()
        elif command == "/run":
            if not args or args[0] not in PROFESSIONAL_PROMPTS:
                self.print_color(f"Usage: /run <prompt_key>. Available keys: {', '.join(PROFESSIONAL_PROMPTS.keys())}", Colors.WARNING)
            else:
                prompt_key = args[0]
                self.process_prompt(PROFESSIONAL_PROMPTS[prompt_key])
        elif command == "/history":
            self.show_history()
        elif command == "/clear":
            self.session_messages = []
            os.system('cls' if os.name == 'nt' else 'clear')
            self.print_color("Current session chat cleared.", Colors.OKGREEN)
        elif command.startswith('/'):
            self.print_color(f"Unknown command: '{command}'. Type /help for a list of commands.", Colors.FAIL)
        else:
            self.process_prompt(user_input)

    def process_prompt(self, prompt):
        """Processes a user prompt, calls the API, and prints the response."""
        self.print_color("You:", Colors.OKGREEN)
        print(prompt)
        
        self.print_color("\nGemini is thinking...", Colors.OKCYAN)
        response = self.call_gemini_api(prompt)
        
        self.print_color("\nGemini:", Colors.OKBLUE)
        print(response)

        # Add to session and overall history
        message = {"user": prompt, "gemini": response, "timestamp": datetime.now().isoformat()}
        self.session_messages.append(message)
        self.history.append(message)

    def show_help(self):
        """Displays the help message with all available commands."""
        self.print_color("--- Gemini Project Assistant Help ---", Colors.HEADER)
        print("""
    /help                 - Show this help message.
    /load <dir>           - Load a new project directory into context.
    /reload               - Reload files from the current project directory.
    /context              - List all files currently in the project context.
    /prompts              - List all available pre-defined professional prompts.
    /run <prompt_key>     - Execute a pre-defined prompt (e.g., /run test).
    /history              - Show the full conversation history from all sessions.
    /clear                - Clear the current session's chat from the screen.
    /exit                 - Exit the application and save history.
        """)

    def show_prompts(self):
        """Displays the list of available professional prompts."""
        self.print_color("--- Available Professional Prompts ---", Colors.HEADER)
        for key, value in PROFESSIONAL_PROMPTS.items():
            self.print_color(f"  {key}:", Colors.OKGREEN)
            print(f"    {value}")

    def load_history(self):
        """Loads conversation history from the JSON file."""
        try:
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, 'r') as f:
                    return json.load(f)
        except (IOError, json.JSONDecodeError):
            return []
        return []

    def save_history(self):
        """Saves the current session's history to the JSON file."""
        try:
            with open(HISTORY_FILE, 'w') as f:
                json.dump(self.history, f, indent=2)
        except IOError as e:
            self.print_color(f"Error saving history: {e}", Colors.FAIL)

    def show_history(self):
        """Displays the full conversation history."""
        if not self.history:
            self.print_color("No history found.", Colors.OKBLUE)
            return
        
        self.print_color("--- Conversation History ---", Colors.HEADER)
        for entry in self.history:
            timestamp = datetime.fromisoformat(entry['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
            self.print_color(f"\n[{timestamp}]", Colors.WARNING)
            self.print_color("You:", Colors.OKGREEN)
            print(entry['user'])
            self.print_color("Gemini:", Colors.OKBLUE)
            print(entry['gemini'])
            print("-" * 20)

    def start(self):
        """Starts the main interactive loop of the CLI."""
        self.print_color("Welcome to the Gemini Project Assistant!", Colors.HEADER)
        if not self.api_key:
            self.print_color("Warning: GEMINI_API_KEY not found.", Colors.WARNING)
            self.print_color("Please create a .env file (e.g., GEMINI_API_KEY='...') or set the environment variable.", Colors.WARNING)
        
        if self.project_dir:
            self.load_project_context()
        else:
            self.print_color("No project loaded. Use '/load <directory_path>' to get started.", Colors.OKCYAN)
        
        self.show_help()

        while True:
            try:
                self.print_color("\nEnter a prompt or command:", Colors.BOLD)
                user_input = input("> ")
                if user_input.strip():
                    self.handle_command(user_input)
            except (KeyboardInterrupt, EOFError):
                # Handle Ctrl+C and Ctrl+D gracefully
                self.handle_command("/exit")


if __name__ == "__main__":
    # Load environment variables from a .env file if it exists
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="A CLI for interacting with Gemini, using a whole project as context.")
    parser.add_argument("directory", nargs='?', default=None, help="The path to the software project directory to load.")
    args = parser.parse_args()

    cli = GeminiCLI(project_dir=args.directory)
    cli.start()

