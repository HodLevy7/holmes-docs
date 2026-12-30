# Questions for the team: what Holmes needs to know

Holmes investigates production problems for us. An AI assistant will document what it can from the code. These questions cover what the code **can't** tell it.

**How to answer**
- Short answers are fine. "Don't know" is useful too: it shows us a gap.
- Real examples beat general statements. "On Sundays the import job doubles the lag" is better than "lag varies".
- Use exact names (service, topic, index, dashboard), so Holmes can search for them.
- **No passwords, tokens or keys.** Holmes sends this text to an AI model.
- ⭐ = answer these first.

**Where answers go:** Part 1 → `team-knowledge/system.md`. Part 2 → one copy per service, `team-knowledge/<service>.md`.

---

# Part 1: The whole system

*Answer once, with the team lead, an architect and someone who is on call.*

### Big picture
1. ⭐ What are the main business flows, and which services does each pass through, in order?
2. ⭐ Which services are critical, and which can be down for an hour without real harm?
3. Which external systems or other teams' systems do we depend on? Who do we contact when each one fails?
4. What is not visible in our repos? (Manual jobs, legacy components, things another team runs.)

### Environments and access
5. ⭐ Which clusters and namespaces are production, and which are test or staging? How do you tell them apart by name?
6. What differs between production and the other environments, beyond size?
7. Which systems, namespaces or data must Holmes never access or show?

### Logs, metrics and alerts
8. ⭐ Which Elasticsearch index holds which services' logs? Which field identifies the service?
9. ⭐ How do you follow one request across services? Is there a correlation ID, what is the field called, and which services don't pass it on?
10. How long are logs and metrics kept?
11. Which dashboards do you open first in an incident? (Names)
12. Which alerts are real, and which are noise that everyone ignores?
13. Where are we blind: what can break without any alert?

### Shared infrastructure
14. ⭐ Which Kafka clusters are shared by the services? Give each a short name, with its brokers in every environment.
15. ⭐ What else is shared between services (Kafka, Redis, databases, gateway), and what breaks together when each one fails?
16. What are normal values for the shared parts? (Typical Kafka lag, Redis memory, database connections)
17. Who owns each shared part, and what are we allowed to change ourselves?
18. Which quotas, network policies or certificates have caused trouble before? When do certificates expire, and who renews them?

### Changes and deployments
19. ⭐ How does a change reach production, and how do you see what was deployed in the last 24 hours?
20. What can change in production **without** a deployment? (Feature flags, config, database scripts, manual edits)
21. How do you roll back? When is a rollback dangerous?

### Incidents
22. ⭐ What were the last 5-10 serious incidents?

| When | What users saw | Real cause | What misled you | How it was fixed |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |

23. ⭐ When something is wrong and you don't know where, what are the first 3-5 things you check?
24. Which problems keep coming back?
25. What does the most experienced person know that isn't written anywhere?

### Rhythm and escalation
26. When is load highest, and which scheduled jobs or maintenance windows affect the system?
27. ⭐ Who is contacted for what, in what order, and when is it urgent enough to wake someone?
28. Which actions need approval before anyone does them in production?

### Existing documentation
29. Which Confluence pages are still correct, and which are outdated and should be ignored?

---

# Part 2: Per microservice

*Copy this part once per service. Ask whoever changes or fixes it most often. Start with the services that break most.*

**Service:** ____________  **Answered by:** ____________  **Date:** ____________

### Role
1. ⭐ In one or two sentences, what does it do, and what does a user notice when it is down?
2. ⭐ Which team or person owns it? Who is the backup?
3. How urgent is a failure: minutes, hours or next day?

### What normal looks like
4. ⭐ What are normal values for traffic, response time, memory, CPU and (if it uses Kafka) consumer lag?
5. ⭐ What looks alarming but is normal? (Expected restarts, errors that always appear in the log, a slow start)
6. When does its load peak, and why?

### How it fails
7. ⭐ What are its most common problems?

| Symptom | Usual cause | How you confirm it | Fix |
|---|---|---|---|
| | | | |
| | | | |
| | | | |

8. ⭐ When it has a problem, what do you check first, second and third?
9. Which symptom usually means the problem is in **another** service? Which one?
10. When each dependency is slow or down, what really happens? (It waits, crashes, returns errors, loses data)
11. Which log messages matter most, and what do they really mean?
12. What misleads people who don't know this service?

### Fixing it safely
13. ⭐ Is a restart safe? What can be lost or processed twice?
14. Can it be scaled up? What limits it? (Kafka partitions, database connections, a lock)
15. If it uses Kafka: what do you do with a message that keeps failing? Is it safe to reprocess messages?
16. If it uses Redis: what happens if the cache is cleared?
17. What must never be done to this service in production?

### History and hidden knowledge
18. Which settings were changed because of an incident, and what happened?
19. Why is anything unusual in it built that way?
20. What are the known bugs or workarounds we live with?
21. What manual work does it need? (Cleanup, re-running jobs, fixing data)
22. Which recent or upcoming changes could affect how it behaves?

### Questions from the AI assistant
*Paste the "Open questions" from this service's generated report here.*

23.
24.
25.
