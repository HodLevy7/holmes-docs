<!--
Fill this in, then paste it into team-knowledge/system.md (the prompt reads that file, not this one).
- Replace everything in <angle brackets>. Delete rows you don't need.
- Add a field only if someone would search by it or could misunderstand it. Skip timestamp, level and message.
- Fields used by one service only go in team-knowledge/<service>.md.
- No passwords, tokens or customer data.
- Then run /initialize-holmes logs. It checks the field names against the index and writes the version for Holmes.
Delete this comment when you are done.
-->

## Log fields

All services use the same log format, except: <service names, or "none">
Elasticsearch index: <index name>

| Field | Use it to | Good to know |
|---|---|---|
| `ComponentName` | Find which part of the service failed | See the values below |
| `<service field>` | Show the logs of one service | Same as the deployment name? <yes / no, explain> |
| `<correlation ID field>` | Follow one request across services | Not passed on by: <service names, or "none"> |
| `<order, user or message ID field>` | Find one order, user or message | <which services log it> |

### Values of `ComponentName`

| Value | Meaning | Does the log also show the topic, key or target? |
|---|---|---|
| `KafkaDispatcher` | Sending a message to Kafka failed <confirm> | <field names, or "no"> |
| `KafkaListener` | Reading or processing a message from Kafka failed <confirm> | <field names, or "no"> |
| `<Redis component>` | <meaning> | <field names, or "no"> |
| `<database component>` | <meaning> | <field names, or "no"> |
| `<HTTP client component>` | <meaning> | <field names, or "no"> |

### Example searches

- Kafka reading errors of one service: `ComponentName` is `KafkaListener` and `<service field>` is `<service>`
- One request across all services: `<correlation ID field>` is `<id>`

### Easy to misread

- <An error that appears often but is harmless, and how to recognise it>
- <A message whose text is misleading, and what it really means>
