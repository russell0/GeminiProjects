# GeminiProjects ♊

**A command-line interface for interacting with Google's Gemini API, using entire software projects as context.**

GeminiProjects is a powerful CLI tool designed for professional developers who want to leverage the power of generative AI on their local codebases. It allows you to create, manage, and switch between different "projects," where each project is a local directory. All conversations with the Gemini model are context-aware of the entire file scope of your active project, enabling deep analysis, refactoring, documentation generation, and more.

---

## Features

-   **Project-Based Context**: Create and switch between different projects, each linked to a directory on your filesystem.
-   **Full Codebase Awareness**: The AI has access to the content of all files within your active project for truly context-aware responses.
-   **Persistent History**: Each project has its own separate, persistent conversation history.
-   **Professional Prompts**: Comes with built-in, curated prompts for common software development tasks like writing tests, refactoring code, and finding bugs.
-   **Interactive & Intuitive**: A simple, command-driven interface that's easy to learn and fast to use.
-   **Secure**: Your API key and project configurations are stored locally and are not tracked or uploaded.

---

## Installation

GeminiProjects is a Python script and requires Python 3.6+ to run.

1.  **Clone the Repository:**
    ```bash
    git clone [https://github.com/your-username/GeminiProjects.git](https://github.com/your-username/GeminiProjects.git)
    cd GeminiProjects
    ```

2.  **Install Dependencies:**
    The script relies on a few Python packages. You can install them using `pip`:
    ```bash
    pip install -r requirements.txt
    ```
    *(If a `requirements.txt` file is not available, install them manually)*:
    ```bash
    pip install requests python-dotenv
    ```

---

## Configuration

Before you can use the tool, you need to provide your Google API key.

1.  **Get your API Key**:
    Obtain your API key from [Google AI Studio](https://aistudio.google.com/app/apikey).

2.  **Create a `.env` file**:
    In the root of the `GeminiProjects` directory, create a file named `.env`.

3.  **Add Your Key to the `.env` file**:
    Open the `.env` file and add the following line, replacing `YOUR_API_KEY_HERE` with your actual key:
    ```
    GOOGLE_API_KEY='YOUR_API_KEY_HERE'
    ```
    The script will automatically load this key when it starts.

---

## Usage

Run the script from your terminal:

```bash
python gemini-cli.py
```

You can also start the tool and switch directly to a project:

```bash
python gemini-cli.py my-project-name
```

### Commands

The interface is controlled by simple slash commands.

#### Project Management

-   `/new <name> [path]`
    Creates a new project. If `path` is not provided, the script will prompt you for it. If the directory doesn't exist, it will ask for permission to create it.
    *Example:* `/new my-api ./src/my-awesome-api`

-   `/switch <name>`
    Switches to an existing project, loading its context and history.
    *Example:* `/switch my-api`

-   `/list`
    Lists all available projects, with the currently active one marked with an asterisk (*).

-   `/current`
    Displays the name and directory path of the currently active project.

#### Interaction & Context

-   `/reload`
    Reloads all files from the current project's directory into the context. Use this if you've made changes to the files outside the tool.

-   `/context`
    Lists all the file paths that are currently loaded into the AI's context.

-   `/run <prompt_key>`
    Executes one of the pre-defined professional prompts.
    *Example:* `/run test`

-   `/prompts`
    Shows the list of all available professional prompt keys and what they do.

#### General Commands

-   `/history`
    Displays the full conversation history for the active project.

-   `/clear`
    Clears the terminal screen.

-   `/help`
    Shows the help message with all available commands.

-   `/exit`
    Exits the application and saves the current project's history.

---

## Example Workflow

1.  **Start the tool:**
    ```bash
    python gemini-cli.py
    ```

2.  **Create a new project:**
    ```
    (No Project)> /new web-app ../my-react-project
    ```
    The tool will create the project, load all relevant files, and switch to it.

3.  **Ask a question about the code:**
    ```
    (web-app)> Can you explain what the `useAuth` hook does in this project?
    ```
    Gemini will analyze the files and provide a detailed explanation based on your actual code.

4.  **Use a professional prompt to generate tests:**
    ```
    (web-app)> /run test
    ```
    Gemini will generate a suite of unit tests for the most critical functions it finds in your project.

5.  **Switch to another project:**
    ```
    (web-app)> /switch my-api
    ```

---

## Contributing

Contributions are welcome! If you have ideas for new features, bug fixes, or improvements to the prompts, please feel free to open an issue or submit a pull request.

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.
