Matteo Piraino
991677520

DATABASE SET FUNCTIONS
- Access events can never be changed or deleted once saved. Test on a copy
  of the database, not the real one.
- All times in the database are stored in UTC, Reports use the computer's local time.
- File paths are stored in full form (e.g. C:\...\shared\notes.txt), so
  different ways of writing the same path match the same file.
- An event with no agent_id is saved with attribution 'unknown'.
- Each thread must open its own connection with connect(); a connection
  cannot be shared between threads.
