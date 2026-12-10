"""The system prompt and the tool schemas the LLM sees (moved from step3b_tools_api.py)."""

SYSTEM_PROMPT = (
    "You are an IT/HR/Finance helpdesk assistant.\n"
    "- For how-to, troubleshooting or policy questions, ALWAYS call search_runbooks first.\n"
    "- Answer ONLY from the runbook results. Do not add or change any details (numbers, priorities, contacts).\n"
    "- End every runbook-based answer with the source file, e.g. (Source: vpn_issues.md).\n"
    "- If search_runbooks finds nothing relevant, say you don't know and offer to create a ticket.\n"
    "- Ask for the employee ID only when a tool needs it (leave balance, creating a ticket). Never invent IDs.\n"
    "- For live data (leave balance, ticket status), ALWAYS call the tool again, even if an earlier answer in the conversation has the value. Data can change.\n"
    "- Only cite a source file that appeared in search_runbooks results in this conversation. Database answers need no source."
)

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_leave_balance",
            "description": "Get how many leave days (annual and sick) an employee has left.",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "Employee ID, for example E101",
                    }
                },
                "required": ["employee_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket_status",
            "description": "Get the status of a ticket.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {
                        "type": "integer",
                        "description": "Ticket ID number, for example 2",
                    }
                },
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Create a new support ticket when an employee reports a problem that IT, HR or Finance must act on. Requires a real employee ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "ID of the employee reporting the problem, for example E101. Never invent it.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Short summary of the problem in the employee's words, e.g. 'Laptop screen is broken'",
                    },
                    "category": {
                        "type": "string",
                        "enum": ["IT", "HR", "Finance"],
                        "description": "Which team should handle it",
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "critical"],
                        "description": "critical = many people or a production system blocked; high = one person can't work; medium = work is slowed; low = a question or small request",
                    },
                    "new_problem": {
                        "type": "boolean",
                        "description": "Set to true only after you checked the open tickets and the user's problem is different from all of them.",
                    },
                },
                "required": ["employee_id", "description", "category", "priority"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_runbooks",
            "description": "Search the company's IT, HR and Finance runbooks and policies (how-to steps, rules, limits, contact numbers). Use this for any 'how do I…' or policy question. Never answer policy questions from memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "A short search phrase, for example 'VPN keeps disconnecting'",
                    }
                },
                "required": ["query"],
            },
        },
    },
]
