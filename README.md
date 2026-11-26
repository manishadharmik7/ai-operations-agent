## PROBLEM --
An employee raises a request that system is not working or how many leave days I have left or any other issue. agent understand the request , searches the compoany runbook and cheks or creates tickets in database and asks a human before doing anything else

Step 1: Talk to an LLM
Step 2: Make the LLM answer in a fixed format (JSON + Pydantic)
Step 3: Let the LLM choose tools, and our code runs them (agent)
Step 4: Tools use a real database instead of fake data
Step 5: (next) Tools search company documents (RAG)


