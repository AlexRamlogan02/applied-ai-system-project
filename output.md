DocuBot Tinker Activity
=======================

Choose a mode:
  1) Naive LLM over full docs (no retrieval)
  2) Retrieval only (no LLM)
  3) RAG (retrieval + LLM)
  4) Quiz Me! (retrieval + LLM)
  q) Quit
Enter choice: 4

Generating a quiz from the documentation...

Question 1/5: What is the requirement for accessing protected endpoints in the sample application?
  A) Valid access token
  B) Administrator privileges
  C) An active shell session
  D) A configured database connection
Your answer (A-D, or q to cancel): a

Question 2/5: Who is permitted to access the GET /api/users endpoint?
  A) Any authenticated user
  B) Only administrators
  C) Registered users with a valid token
  D) Public users
Your answer (A-D, or q to cancel): a

Question 3/5: Which function is responsible for creating tokens in the authentication workflow?
  A) validate_request
  B) generate_access_token
  C) require_auth
  D) setup_auth
Your answer (A-D, or q to cancel): b

Question 4/5: Which environment variable determines the database connection?
  A) APP_CONFIG
  B) DB_PATH
  C) DATABASE_URL
  D) CONNECTION_STRING
Your answer (A-D, or q to cancel): c

Question 5/5: In the users database table, what data type is assigned to the user_id column?
  A) TEXT
  B) INTEGER
  C) BOOLEAN
  D) TIMESTAMP
Your answer (A-D, or q to cancel): b

Score: 4/5

Question 2: Who is permitted to access the GET /api/users endpoint?
Your answer: A) Any authenticated user
Correct answer: B) Only administrators
Source: API_REFERENCE.md
