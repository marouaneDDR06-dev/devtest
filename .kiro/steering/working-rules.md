# Working Rules — Resurrect

These rules apply to every step of this project.

## How we work

1. **Small steps.** Each task is small enough to test before moving to the next.
2. **Test each step.** Every task has a clear way to verify it worked.
3. **Explain simply.** The developer is a Python student and a web beginner.
   Every new concept (FastAPI route, Supabase RLS, etc.) gets a plain explanation.
4. **Never invent facts.** If an endpoint name, a limit, a price, or a rule is
   not known for certain, write "NOT SURE, I must verify on the official page".
5. **Never commit secrets.** The `.env` file is never committed. API keys and
   secret values are never printed, logged, or shown anywhere.
6. **Stop and ask.** Before any hard-to-reverse action (deleting data, changing
   the schema, deploying), confirm with the user first.
7. **No scope creep.** Only build what is asked. No unrequested refactors.
8. **Wait for approval.** After delivering a spec or a plan, wait for the user
   to write "approved" before implementing anything.

## Key safety (repeated here because it is critical)

- Never print a key value. Only print "found" or "missing".
- Never log a key in a file or terminal output.
- Never put a key in a template, a JS file, or any file that could be committed.
- The service role key is server-side only. It never touches the browser.

## If something is not sure

Write exactly: "NOT SURE, I must verify on the official page."
Then give the URL of the official page to check.
Never guess and present the guess as a fact.

## Hackathon requirements

- The `.kiro/` folder must be committed in the public repo.
- The repo must have an open-source license (MIT chosen).
- The project must use Kiro (specs, steering docs, hooks).
