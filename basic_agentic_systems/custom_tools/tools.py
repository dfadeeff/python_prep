LIST_DOCUMENTS = {
    "name": "list_documents",
    "description": (
        "Lists files in the user's Downloads folder, newest first. "
        "Returns each file's name, size in KB and last-modified date; the name is "
        "what other tools expect as the file identifier. "
        "Use it when the user mentions a document without its exact file name, "
        "or asks which documents they have. "
        "It only lists files: it does not open or read them, and it cannot look "
        "outside the Downloads folder."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "file_type": {
                "type": "string",
                "enum": ["pdf", "csv", "xlsx", "docx", "any"],
                "description": "Only return files of this type. Use 'any' or omit it for all types.",
            },
            "name_contains": {
                "type": "string",
                "description": "Only return files whose name contains this text, case-insensitive, "
                               "e.g. 'Karlstrasse' or '2025'.",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 50,
                "description": "Maximum number of files to return. Defaults to 20.",
            },
        },
        "required": [],
    },
}

TOOLS = [LIST_DOCUMENTS]
